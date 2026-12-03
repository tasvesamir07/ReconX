"""Authorization letter submission, Moderator review, and domain revocation service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    Authorization,
    AuthStatus,
    FileObject,
    Scan,
    ScanStatus,
    User,
)
from app.schemas.authorizations import DomainRevokeResponse, ModeratorReviewRequest
from app.services.audit_service import append_audit_event
from app.services.extraction_service import extract_letter_details
from app.services.storage_service import (
    encrypt_and_store_object,
    scan_for_malware,
    sniff_content_type,
)


def _normalize_domains(domains: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in domains:
        d = raw.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        if d and d not in cleaned:
            cleaned.append(d)
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one valid domain is required.",
        )
    return cleaned


async def submit_authorization_request(
    db: AsyncSession,
    *,
    client_user: User,
    file_bytes: bytes,
    submitted_company: str,
    submitted_signer: str,
    submitted_domains: list[str],
    submitted_paths: list[str],
) -> Authorization:
    """Validate upload, encrypt at rest, extract AI fields, and create Authorization."""
    domains = _normalize_domains(submitted_domains)
    paths = [p.strip() or "/" for p in submitted_paths] or ["/"]

    mime_type = sniff_content_type(file_bytes)
    av_status = scan_for_malware(file_bytes)
    if av_status != "clean":
        await append_audit_event(
            db,
            actor_id=client_user.id,
            actor_role=client_user.role,
            action="authorization.upload_blocked_av",
            target_type="user",
            target_id=str(client_user.id),
            metadata={"av_status": av_status},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file failed malware inspection and was rejected.",
        )

    storage_key = f"letters/{client_user.id}/{uuid.uuid4().hex}.enc"
    sha256_digest = encrypt_and_store_object(storage_key, file_bytes)

    file_obj = FileObject(
        owner_id=client_user.id,
        purpose="authorization_letter",
        storage_key=storage_key,
        content_type=mime_type,
        size_bytes=len(file_bytes),
        sha256_digest=sha256_digest,
        av_scan_status=av_status,
    )
    db.add(file_obj)
    await db.flush()

    ai_extracted = extract_letter_details(
        raw_bytes=file_bytes,
        content_type=mime_type,
        submitted_company=submitted_company,
        submitted_signer=submitted_signer,
        submitted_domains=domains,
    )

    auth_obj = Authorization(
        client_id=client_user.id,
        letter_file_id=file_obj.id,
        submitted_company=submitted_company.strip(),
        submitted_signer=submitted_signer.strip(),
        submitted_domains=domains,
        submitted_paths=paths,
        ai_extracted=ai_extracted,
        status=AuthStatus.PENDING,
    )
    db.add(auth_obj)
    await db.flush()

    await append_audit_event(
        db,
        actor_id=client_user.id,
        actor_role=client_user.role,
        action="authorization.submitted",
        target_type="authorization",
        target_id=str(auth_obj.id),
        metadata={"domains": domains, "has_flags": ai_extracted["has_flags"]},
    )
    await db.commit()
    await db.refresh(auth_obj)
    return auth_obj


async def moderator_review_authorization(
    db: AsyncSession,
    *,
    moderator: User,
    auth_id: uuid.UUID,
    payload: ModeratorReviewRequest,
) -> Authorization:
    """Moderator-only decision: approve (creates ApprovedDomains), request_info, or reject."""
    auth_obj = (
        await db.execute(select(Authorization).where(Authorization.id == auth_id))
    ).scalar_one_or_none()
    if auth_obj is None:
        raise HTTPException(status_code=404, detail="Authorization request not found.")

    now = datetime.now(UTC)
    auth_obj.reviewed_by = moderator.id
    auth_obj.reviewer_note = payload.reviewer_note.strip()
    auth_obj.reviewed_at = now

    if payload.decision == "approve":
        final_domains = _normalize_domains(payload.approved_domains or auth_obj.submitted_domains)
        expires_at = now + timedelta(days=payload.expires_in_days)
        auth_obj.status = AuthStatus.APPROVED
        auth_obj.expires_at = expires_at

        for domain in final_domains:
            existing = (
                await db.execute(
                    select(ApprovedDomain).where(
                        ApprovedDomain.authorization_id == auth_obj.id,
                        ApprovedDomain.domain == domain,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    ApprovedDomain(
                        authorization_id=auth_obj.id,
                        client_id=auth_obj.client_id,
                        domain=domain,
                        allowed_paths=payload.allowed_paths or ["/",],
                        allowed_ports=payload.allowed_ports or [80, 443],
                        expires_at=expires_at,
                    )
                )
            else:
                existing.allowed_paths = payload.allowed_paths or ["/"]
                existing.allowed_ports = payload.allowed_ports or [80, 443]
                existing.expires_at = expires_at
                existing.revoked_at = None
                existing.revoked_by = None

        action = "authorization.approved"
    elif payload.decision == "request_info":
        auth_obj.status = AuthStatus.NEEDS_INFO
        action = "authorization.needs_info"
    else:
        auth_obj.status = AuthStatus.REJECTED
        action = "authorization.rejected"

    await append_audit_event(
        db,
        actor_id=moderator.id,
        actor_role=moderator.role,
        action=action,
        target_type="authorization",
        target_id=str(auth_obj.id),
        metadata={"decision": payload.decision, "note": auth_obj.reviewer_note},
    )
    await db.commit()
    await db.refresh(auth_obj)
    return auth_obj


async def revoke_approved_domain(
    db: AsyncSession,
    *,
    moderator: User,
    domain_id: uuid.UUID,
    reason: str,
) -> DomainRevokeResponse:
    """Revoke an approved domain and cancel any queued or running scans on it."""
    domain_obj = (
        await db.execute(select(ApprovedDomain).where(ApprovedDomain.id == domain_id))
    ).scalar_one_or_none()
    if domain_obj is None:
        raise HTTPException(status_code=404, detail="Approved domain not found.")

    now = datetime.now(UTC)
    domain_obj.revoked_at = now
    domain_obj.revoked_by = moderator.id

    active_scans = (
        await db.execute(
            select(Scan).where(
                Scan.approved_domain_id == domain_obj.id,
                Scan.status.in_([ScanStatus.QUEUED, ScanStatus.RUNNING]),
            )
        )
    ).scalars().all()

    for scan in active_scans:
        scan.cancel_requested = True
        scan.status = ScanStatus.CANCELLED
        scan.finished_at = now

    await append_audit_event(
        db,
        actor_id=moderator.id,
        actor_role=moderator.role,
        action="domain.revoked",
        target_type="approved_domain",
        target_id=str(domain_obj.id),
        metadata={
            "domain": domain_obj.domain,
            "reason": reason.strip(),
            "cancelled_scans": len(active_scans),
        },
    )
    await db.commit()
    return DomainRevokeResponse(
        domain_id=domain_obj.id,
        domain=domain_obj.domain,
        revoked_at=now,
        cancelled_scans=len(active_scans),
    )
