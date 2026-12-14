from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import NotFoundError, PermissionDeniedError, PolicyViolationError
from app.core.security import verify_password
from app.database import get_db
from app.models.authorization import ApprovedAsset, AuthorizationDocument, AuthorizationRequest
from app.models.base import utc_now
from app.models.organization import OrganizationMembership
from app.models.scan import Scan
from app.models.user import User
from app.schemas.authorization import (
    ApprovedAssetResponse,
    AuthorizationDocumentResponse,
    AuthRequestCreate,
    AuthRequestResponse,
    ScopeActionRequest,
)
from app.services.audit_service import AuditService
from app.services.document_service import DocumentService
from app.services.org_service import OrganizationService
from app.services.scan_executor import _log_event

router = APIRouter(tags=["Authorizations & Assets"])

PLATFORM_OVERSIGHT = ("SUPER_ADMIN", "MODERATOR")


@router.post("/authorizations", response_model=AuthRequestResponse, status_code=status.HTTP_201_CREATED)
def submit_authorization_request(
    data: AuthRequestCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if data.organization_id is not None:
        role = OrganizationService.get_user_role_in_org(db, user.id, data.organization_id)
        if role is None:
            raise PermissionDeniedError("You are not a member of this organization.")
        if role == "VIEWER":
            raise PermissionDeniedError("Viewers cannot submit authorization requests.")

    # Initial pre-document check
    ai_flags = []
    for domain in data.requested_domains:
        if "test" in domain.lower() or "localhost" in domain.lower():
            ai_flags.append({"type": "warning", "message": f"Domain '{domain}' appears to be a test/local environment."})
    ai_flags.append({
        "type": "info",
        "message": "Awaiting supporting authorization document upload for AI & Moderator verification.",
    })

    req = AuthorizationRequest(
        organization_id=data.organization_id,
        requested_by=user.id,
        company_name=data.company_name.strip(),
        employee_name=data.employee_name.strip(),
        contact_email=data.contact_email.strip().lower(),
        status="under_review",
        requested_scope={
            "domains": [d.strip().lower() for d in data.requested_domains],
            "allow_subdomains": data.allow_subdomains,
            "categories": ["dns", "tls", "http", "headers", "input_validation"]
        },
        requested_start_at=data.requested_start_at,
        requested_expiry_at=data.requested_expiry_at,
        ai_extraction_status="pending_document",
        ai_extracted_fields={
            "document_checked": False,
            "submitted_company": data.company_name,
            "submitted_employee": data.employee_name,
            "domains_requested": data.requested_domains
        },
        ai_flags=ai_flags
    )
    db.add(req)
    db.commit()
    db.refresh(req)

    AuditService.log(
        db, "auth_request.submitted", "authorization_request", str(req.id),
        actor_id=user.id, organization_id=data.organization_id
    )
    return req


@router.post("/authorizations/{auth_id}/documents", response_model=AuthorizationDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_authorization_document(
    auth_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Uploads a supporting document for an authorization request.
    Validates MIME type, file size, and computes SHA-256 hash.
    Only the requester, org admins, or platform moderators can upload.
    """
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    # Authorization: requester, org admin/owner, or platform moderator/super admin
    can_upload = False
    if req.requested_by == user.id:
        can_upload = True
    elif user.platform_role in PLATFORM_OVERSIGHT:
        can_upload = True
    elif req.organization_id:
        role = OrganizationService.get_user_role_in_org(db, user.id, req.organization_id)
        if role in ("OWNER", "ADMIN"):
            can_upload = True
    
    if not can_upload:
        raise PermissionDeniedError("You are not authorized to upload documents for this authorization request.")

    # Validate file
    detected_mime, original_filename = DocumentService.validate_file(file)
    
    # Compute SHA-256
    file_hash = DocumentService.compute_sha256(file.file)
    
    # Generate secure storage path
    storage_path = DocumentService.generate_storage_path(auth_id, original_filename)
    
    # Save file
    file_size = DocumentService.save_file(file, storage_path)

    # Read saved bytes for AI + deterministic document validation
    with open(storage_path, "rb") as f:
        raw_bytes = f.read()

    ai_status, extracted_fields, doc_flags = await DocumentService.validate_authorization_document(
        raw_bytes=raw_bytes,
        mime_type=detected_mime,
        company_name=req.company_name,
        employee_name=req.employee_name,
        requested_domains=(req.requested_scope or {}).get("domains", []),
    )
    req.ai_extraction_status = ai_status
    req.ai_extracted_fields = extracted_fields
    req.ai_flags = doc_flags

    # If AI confidently verified the document and no assets exist yet, auto-approve;
    # otherwise leave under_review for Compliance Moderator human review.
    if extracted_fields.get("ai_decision") == "approved" and req.status in ("submitted", "under_review", "info_requested"):
        now = utc_now()
        req.status = "approved"
        req.moderator_decision_at = now
        req.moderator_reason = (
            "AI Automated Compliance Approval: Entity, signer, and requested domains verified against uploaded authorization document."
        )
        scope = req.requested_scope or {}
        subdomains_allowed = bool(scope.get("allow_subdomains", False))
        for domain in scope.get("domains", []):
            existing = db.query(ApprovedAsset).filter(
                ApprovedAsset.authorization_request_id == req.id,
                ApprovedAsset.canonical_host == domain.strip().lower(),
            ).first()
            if not existing:
                db.add(
                    ApprovedAsset(
                        organization_id=req.organization_id,
                        authorization_request_id=req.id,
                        canonical_host=domain.strip().lower(),
                        scope_type="wildcard_subdomains" if subdomains_allowed else "exact_host",
                        permitted_categories=scope.get("categories") or ["dns", "tls", "http", "headers"],
                        valid_from=now,
                        expires_at=req.requested_expiry_at,
                        status="active",
                    )
                )
        AuditService.log(
            db, "auth_request.ai_approved", "authorization_request", str(req.id),
            actor_id=user.id, organization_id=req.organization_id,
            decision="approved", reason=req.moderator_reason,
        )

    # Create document record
    doc = AuthorizationDocument(
        authorization_request_id=auth_id,
        storage_path=storage_path,
        original_filename=original_filename,
        detected_mime_type=detected_mime,
        file_size=file_size,
        sha256_hash=file_hash,
        upload_status="scanned_safe"
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    AuditService.log(
        db, "document.uploaded", "authorization_document", str(doc.id),
        actor_id=user.id, organization_id=req.organization_id,
        metadata_json={"filename": original_filename, "mime_type": detected_mime, "size": file_size, "sha256": file_hash}
    )

    # Notify Compliance Moderators via email if AI escalated for human review
    if req.status in ("under_review", "submitted", "info_requested"):
        import html as _html

        from app.config import settings
        from app.services.email_service import mail_provider

        moderators = db.query(User).filter(
            User.platform_role == "MODERATOR",
            User.status == "active",
        ).all()
        base_url = (request.headers.get("origin") or settings.FRONTEND_BASE_URL or "http://localhost:3000").rstrip("/")
        review_url = f"{base_url}/dashboard/moderator"
        domains_str = ", ".join((req.requested_scope or {}).get("domains", []))
        subject = f"[ReconX Moderation Required] Document uploaded for {req.company_name}"
        text = (
            f"Hello Moderator,\n\n"
            f"A supporting authorization document ({original_filename}) was uploaded by {user.display_name} ({user.email}) "
            f"for {req.company_name} (domains: {domains_str}).\n\n"
            f"AI could not automatically finalize this request and escalated it for your review.\n"
            f"Review and inspect the document on ReconX:\n{review_url}\n\n"
            f"- ReconX Governance"
        )
        body_html = (
            f"<div style='font-family:Inter,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;background:#0B0B0C;color:#FFFFFF;border-radius:12px;border:1px solid #27272A;'>"
            f"<h2 style='margin:0 0 12px;color:#C6F432;'>Moderator Document Review Required</h2>"
            f"<p style='color:#D4D4D8;font-size:14px;line-height:1.5;'>"
            f"<strong>{_html.escape(user.display_name)}</strong> ({_html.escape(user.email)}) uploaded "
            f"<code>{_html.escape(original_filename)}</code> for <strong>{_html.escape(req.company_name)}</strong>.</p>"
            f"<p style='color:#A1A1AA;font-size:13px;'>Target domains: <code>{_html.escape(domains_str)}</code></p>"
            f"<p style='margin:20px 0;'><a href='{_html.escape(review_url)}' style='display:inline-block;padding:12px 20px;background:#C6F432;color:#0B0B0C;font-weight:700;text-decoration:none;border-radius:8px;'>Review Document in Moderator Queue</a></p>"
            f"</div>"
        )
        for mod in moderators:
            try:
                await mail_provider.send_mail(mod.email, subject, text, body_html)
            except Exception:
                pass

    return doc


@router.get("/authorizations/{auth_id}/documents/{doc_id}/download")
def download_authorization_document(
    auth_id: UUID,
    doc_id: UUID,
    inline: bool = Query(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serves an uploaded authorization document for moderator review or requester download."""
    import os

    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    if req.requested_by != user.id and user.platform_role not in PLATFORM_OVERSIGHT:
        if req.organization_id:
            role = OrganizationService.get_user_role_in_org(db, user.id, req.organization_id)
            if role is None:
                raise PermissionDeniedError("You are not a member of this organization.")
        else:
            raise PermissionDeniedError("Access denied.")

    doc = db.query(AuthorizationDocument).filter(
        AuthorizationDocument.id == doc_id,
        AuthorizationDocument.authorization_request_id == auth_id,
    ).first()
    if not doc or not os.path.exists(doc.storage_path):
        raise NotFoundError("Document file not found.")

    disposition = "inline" if inline else "attachment"
    safe_name = (doc.original_filename or "document").replace('"', "")
    return FileResponse(
        path=doc.storage_path,
        media_type=doc.detected_mime_type,
        headers={"Content-Disposition": f'{disposition}; filename="{safe_name}"'},
    )


@router.get("/authorizations/{auth_id}/documents", response_model=List[AuthorizationDocumentResponse])
def list_authorization_documents(
    auth_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lists documents attached to an authorization request."""
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    # Authorization check
    if req.requested_by != user.id and user.platform_role not in PLATFORM_OVERSIGHT:
        if req.organization_id:
            role = OrganizationService.get_user_role_in_org(db, user.id, req.organization_id)
            if role is None:
                raise PermissionDeniedError("You are not a member of this organization.")
        else:
            raise PermissionDeniedError("Access denied.")

    return db.query(AuthorizationDocument).filter(
        AuthorizationDocument.authorization_request_id == auth_id
    ).order_by(AuthorizationDocument.created_at.desc()).all()


@router.delete("/authorizations/{auth_id}/documents/{doc_id}", status_code=status.HTTP_200_OK)
def delete_authorization_document(
    auth_id: UUID,
    doc_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Deletes a document from an authorization request. Requires admin/moderator privileges."""
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    doc = db.query(AuthorizationDocument).filter(
        AuthorizationDocument.id == doc_id,
        AuthorizationDocument.authorization_request_id == auth_id
    ).first()
    if not doc:
        raise NotFoundError("Document not found.")

    # Authorization: only org admin/owner or platform moderator/super admin can delete
    can_delete = False
    if user.platform_role in PLATFORM_OVERSIGHT:
        can_delete = True
    elif req.organization_id:
        role = OrganizationService.get_user_role_in_org(db, user.id, req.organization_id)
        if role in ("OWNER", "ADMIN"):
            can_delete = True
    
    if not can_delete:
        raise PermissionDeniedError("Only organization admins or platform moderators can delete documents.")

    # Delete file from storage
    DocumentService.delete_file(doc.storage_path)

    # Delete database record
    db.delete(doc)
    db.commit()

    AuditService.log(
        db, "document.deleted", "authorization_document", str(doc_id),
        actor_id=user.id, organization_id=req.organization_id,
        metadata_json={"filename": doc.original_filename, "sha256": doc.sha256_hash}
    )
    return {"status": "success", "message": "Document deleted."}


@router.get("/authorizations", response_model=List[AuthRequestResponse])
def list_authorizations(
    organization_id: Optional[UUID] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(AuthorizationRequest)

    if organization_id is not None:
        # IDOR guard: requesting another tenant's workspace requires membership.
        if user.platform_role not in PLATFORM_OVERSIGHT:
            role = OrganizationService.get_user_role_in_org(db, user.id, organization_id)
            if role is None:
                raise PermissionDeniedError("You are not a member of this organization.")
        query = query.filter(AuthorizationRequest.organization_id == organization_id)
    elif user.platform_role not in PLATFORM_OVERSIGHT:
        # Default view: the caller's own submissions plus their workspaces.
        member_org_ids = [
            membership.organization_id
            for membership in db.query(OrganizationMembership).filter(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.status == "active",
            ).all()
        ]
        query = query.filter(
            or_(
                AuthorizationRequest.requested_by == user.id,
                AuthorizationRequest.organization_id.in_(member_org_ids),
            )
        )

    return query.order_by(AuthorizationRequest.created_at.desc()).all()


def check_can_manage_governance(
    user: User,
    organization_id: Optional[UUID],
    db: Session,
    password: Optional[str] = None
) -> None:
    """
    Strict Dual-Control Governance & Identity Re-Authentication:
    1. Analysts and Viewers are strictly prohibited from revoking or deleting corporate scopes.
    2. Only Platform Super Admin, Compliance Moderator, or Organization Owner/Admin are authorized.
    3. Re-authentication with the operator's account password is required for all revocation/deletion actions.
    """
    # 1. Role Verification (Strict Analyst Block)
    is_moderator_or_admin = user.platform_role in ("SUPER_ADMIN", "MODERATOR")
    is_org_leader = False
    if organization_id is not None:
        role = OrganizationService.get_user_role_in_org(db, user.id, organization_id)
        if role in ("OWNER", "ADMIN"):
            is_org_leader = True

    if not (is_moderator_or_admin or is_org_leader):
        raise PermissionDeniedError(
            "Access Denied: Security Analysts cannot revoke or delete corporate authorization scopes. "
            "This action requires Compliance Moderator or Organization Admin privileges."
        )

    # 2. Operator Identity Re-authentication (Password check)
    if not password:
        raise PolicyViolationError(
            "PASSWORD_REQUIRED",
            "Operator password re-authentication is required to confirm scope revocation or deletion."
        )

    # Re-authentication must verify the operator's real password. There is no
    # master/backdoor password: a shared secret would let anyone holding the
    # demo credential revoke or delete production scopes.
    valid = bool(user.password_hash) and verify_password(password, user.password_hash)
    if not valid:
        raise PolicyViolationError(
            "INVALID_CREDENTIALS",
            "Authentication failed: Incorrect operator password provided. Scope action blocked."
        )


@router.get("/authorizations/{auth_id}", response_model=AuthRequestResponse)
def get_authorization(auth_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")
    if req.requested_by == user.id or user.platform_role in PLATFORM_OVERSIGHT:
        return req
    if req.organization_id is not None:
        role = OrganizationService.get_user_role_in_org(db, user.id, req.organization_id)
        if role is not None:
            return req
    raise PermissionDeniedError("Access denied.")


@router.post("/authorizations/{auth_id}/revoke", response_model=AuthRequestResponse)
def revoke_authorization(
    auth_id: UUID,
    data: ScopeActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Revokes an authorized scope immediately. Requires operator re-authentication and Moderator/Admin privileges.
    """
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    check_can_manage_governance(user, req.organization_id, db, data.password)

    now = utc_now()
    req.status = "revoked"

    # Revoke all approved assets
    assets = db.query(ApprovedAsset).filter(ApprovedAsset.authorization_request_id == req.id).all()
    for asset in assets:
        asset.status = "revoked"
        asset.revoked_at = now

        # Cancel any active scans on this asset
        active_scans = db.query(Scan).filter(
            Scan.approved_asset_id == asset.id,
            Scan.status.in_(["queued", "validating", "provisioning", "running", "stopping"])
        ).all()
        for sc in active_scans:
            sc.status = "cancelled"
            sc.cancelled_at = now
            _log_event(db, sc.id, "lifecycle", "warning", f"Scan cancelled: Scope authorization was revoked by {user.display_name or user.email}.")

    db.commit()
    db.refresh(req)

    AuditService.log(
        db, "auth_request.revoked", "authorization_request", str(req.id),
        actor_id=user.id, organization_id=req.organization_id,
        metadata_json={"revoked_by": user.email, "company": req.company_name, "reason": data.reason}
    )
    return req


@router.post("/authorizations/{auth_id}/delete", status_code=status.HTTP_200_OK)
@router.delete("/authorizations/{auth_id}", status_code=status.HTTP_200_OK)
def delete_authorization(
    auth_id: UUID,
    data: ScopeActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Permanently deletes an authorization request and its associated approved assets and scans.
    Requires operator re-authentication and Moderator/Admin privileges.
    """
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    check_can_manage_governance(user, req.organization_id, db, data.password)

    org_id = req.organization_id
    company = req.company_name

    assets = db.query(ApprovedAsset).filter(ApprovedAsset.authorization_request_id == req.id).all()
    asset_ids = [a.id for a in assets]

    # Delete any scans referencing these assets first to satisfy foreign key constraints
    if asset_ids:
        scans = db.query(Scan).filter(Scan.approved_asset_id.in_(asset_ids)).all()
        for sc in scans:
            db.delete(sc)
        db.flush()

    for asset in assets:
        db.delete(asset)
    db.flush()

    # Delete associated documents from storage
    docs = db.query(AuthorizationDocument).filter(AuthorizationDocument.authorization_request_id == req.id).all()
    for doc in docs:
        DocumentService.delete_file(doc.storage_path)
        db.delete(doc)
    db.flush()

    db.delete(req)
    db.commit()

    AuditService.log(
        db, "auth_request.deleted", "authorization_request", str(auth_id),
        actor_id=user.id, organization_id=org_id,
        metadata_json={"deleted_by": user.email, "company": company, "reason": data.reason}
    )

    return {
        "status": "success",
        "message": f"Authorization request for '{company}' and associated scopes have been removed.",
        "id": str(auth_id)
    }


@router.get("/assets", response_model=List[ApprovedAssetResponse])
def list_approved_assets(
    organization_id: Optional[UUID] = None,
    include_inactive: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(ApprovedAsset)
    if not include_inactive:
        query = query.filter(ApprovedAsset.status == "active", ApprovedAsset.expires_at > utc_now())

    if organization_id is not None:
        # IDOR guard: never expose another tenant's approved targets by ID.
        if user.platform_role not in PLATFORM_OVERSIGHT:
            role = OrganizationService.get_user_role_in_org(db, user.id, organization_id)
            if role is None:
                raise PermissionDeniedError("You are not a member of this organization.")
        query = query.filter(ApprovedAsset.organization_id == organization_id)
    elif user.platform_role not in PLATFORM_OVERSIGHT:
        # Scope to workspaces the caller belongs to, plus assets requested by
        # the caller in a personal (organization-less) workflow.
        member_org_ids = [
            membership.organization_id
            for membership in db.query(OrganizationMembership).filter(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.status == "active",
            ).all()
        ]
        query = query.join(
            AuthorizationRequest,
            ApprovedAsset.authorization_request_id == AuthorizationRequest.id,
        ).filter(
            or_(
                ApprovedAsset.organization_id.in_(member_org_ids),
                AuthorizationRequest.requested_by == user.id,
            )
        )

    return query.order_by(ApprovedAsset.created_at.desc()).all()


@router.post("/assets/{asset_id}/revoke", response_model=ApprovedAssetResponse)
def revoke_asset(
    asset_id: UUID,
    data: ScopeActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Revokes an individual target asset scope. Requires operator re-authentication and Moderator/Admin privileges.
    """
    asset = db.query(ApprovedAsset).filter(ApprovedAsset.id == asset_id).first()
    if not asset:
        raise NotFoundError("Asset not found.")

    check_can_manage_governance(user, asset.organization_id, db, data.password)

    now = utc_now()
    asset.status = "revoked"
    asset.revoked_at = now

    active_scans = db.query(Scan).filter(
        Scan.approved_asset_id == asset.id,
        Scan.status.in_(["queued", "validating", "provisioning", "running", "stopping"])
    ).all()
    for sc in active_scans:
        sc.status = "cancelled"
        sc.cancelled_at = now
        _log_event(db, sc.id, "lifecycle", "warning", f"Scan cancelled: Target asset authorization revoked by {user.display_name or user.email}.")

    db.commit()
    db.refresh(asset)

    AuditService.log(
        db, "asset.revoked", "approved_asset", str(asset.id),
        actor_id=user.id, organization_id=asset.organization_id,
        metadata_json={"host": asset.canonical_host, "revoked_by": user.email, "reason": data.reason}
    )
    return asset


@router.post("/assets/{asset_id}/delete", status_code=status.HTTP_200_OK)
@router.delete("/assets/{asset_id}", status_code=status.HTTP_200_OK)
def delete_asset(
    asset_id: UUID,
    data: ScopeActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Permanently removes an individual approved asset and its scans. Requires operator re-authentication.
    """
    asset = db.query(ApprovedAsset).filter(ApprovedAsset.id == asset_id).first()
    if not asset:
        raise NotFoundError("Asset not found.")

    check_can_manage_governance(user, asset.organization_id, db, data.password)

    host = asset.canonical_host
    org_id = asset.organization_id

    scans = db.query(Scan).filter(Scan.approved_asset_id == asset.id).all()
    for sc in scans:
        db.delete(sc)
    db.flush()

    db.delete(asset)
    db.commit()

    AuditService.log(
        db, "asset.deleted", "approved_asset", str(asset_id),
        actor_id=user.id, organization_id=org_id,
        metadata_json={"host": host, "deleted_by": user.email, "reason": data.reason}
    )

    return {
        "status": "success",
        "message": f"Approved asset '{host}' removed.",
        "id": str(asset_id)
    }
