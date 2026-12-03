"""Scan intake validation, DNS pinning, policy snapshot, and job queue enqueueing."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    JobQueue,
    Policy,
    Scan,
    ScanEvent,
    ScanLevel,
    ScanMode,
    ScanStatus,
    User,
)
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership
from app.security.ssrf import resolve_and_pin_host, validate_target_url_against_scope
from app.services.audit_service import append_audit_event

LEVEL_BUDGETS: dict[ScanLevel, tuple[int, int]] = {
    ScanLevel.NORMAL: (120, 4000),
    ScanLevel.MODERATE: (300, 10000),
    ScanLevel.ULTIMATE: (600, 20000),
}

DEFAULT_CONTROLLED_ALLOWLIST: dict[str, dict] = {
    "tls_inspector": {"levels": ["normal", "moderate", "ultimate"], "safety_class": "passive"},
    "security_headers": {"levels": ["normal", "moderate", "ultimate"], "safety_class": "passive"},
    "cookie_audit": {"levels": ["normal", "moderate", "ultimate"], "safety_class": "passive"},
    "tech_fingerprint": {"levels": ["moderate", "ultimate"], "safety_class": "passive"},
    "baseline_probe": {"levels": ["ultimate"], "safety_class": "active_safe"},
}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def get_or_create_active_policy(db: AsyncSession, actor: User) -> Policy:
    """Return active policy or seed default v1 Controlled policy."""
    policy = (
        await db.execute(select(Policy).where(Policy.is_active.is_(True)).limit(1))
    ).scalar_one_or_none()
    if policy is not None:
        return policy

    policy = Policy(
        version=1,
        mode=ScanMode.CONTROLLED,
        tool_allowlist=DEFAULT_CONTROLLED_ALLOWLIST,
        limits={"max_parallel": 3, "max_requests_per_min": 60},
        created_by=actor.id,
        is_active=True,
    )
    db.add(policy)
    await db.flush()
    return policy


async def submit_scan_job(
    db: AsyncSession,
    *,
    principal: AuthenticatedPrincipal,
    approved_domain_id: uuid.UUID,
    target_url: str,
    level: ScanLevel,
    resolver: Callable | None = None,
) -> tuple[Scan, int]:
    """Validate approved domain, pin DNS, enqueue job, and record scan.stage event."""
    domain_obj = (
        await db.execute(select(ApprovedDomain).where(ApprovedDomain.id == approved_domain_id))
    ).scalar_one_or_none()
    if domain_obj is None:
        raise HTTPException(status_code=404, detail="Approved domain not found.")

    assert_row_ownership(principal, domain_obj.client_id)

    now = datetime.now(UTC)
    if domain_obj.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved domain has been revoked.",
        )
    if _as_utc(domain_obj.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved domain authorization has expired.",
        )

    host, port, _ = validate_target_url_against_scope(
        target_url=target_url,
        approved_domain=domain_obj.domain,
        allowed_paths=domain_obj.allowed_paths,
        allowed_ports=domain_obj.allowed_ports,
    )
    pinned_ips = resolve_and_pin_host(host, port, resolver=resolver)

    policy = await get_or_create_active_policy(db, principal.user)
    budget_time, budget_tokens = LEVEL_BUDGETS[level]

    scan = Scan(
        client_id=principal.user.id,
        approved_domain_id=domain_obj.id,
        policy_id=policy.id,
        target_url=target_url.strip(),
        target_host=host,
        pinned_ips=pinned_ips,
        level=level,
        mode=policy.mode,
        status=ScanStatus.QUEUED,
        budget_time_sec=budget_time,
        budget_tokens=budget_tokens,
    )
    db.add(scan)
    await db.flush()

    job = JobQueue(scan_id=scan.id, status="queued")
    db.add(job)
    db.add(
        ScanEvent(
            scan_id=scan.id,
            event_type="scan.stage",
            payload={"stage": "queued", "pinned_ips": pinned_ips},
        )
    )
    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="scan.queued",
        target_type="scan",
        target_id=str(scan.id),
        metadata={"target_host": host, "level": level.value, "pinned_ips": pinned_ips},
    )
    await db.commit()
    await db.refresh(scan)

    queued_count = (
        await db.execute(select(func.count(JobQueue.id)).where(JobQueue.status == "queued"))
    ).scalar_one()
    return scan, int(queued_count)
