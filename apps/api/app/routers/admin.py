"""Admin Console routes: overview, users/roles, versioned policies, live ops, command logs."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Policy, Scan, ScanEvent, ScanStatus, ScanStep, User, UserRole
from app.db.session import get_db_session
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminUserUpdateRequest,
    CommandLogPublic,
    LiveOperationScan,
    PolicyCreateRequest,
    PolicyPublic,
)
from app.schemas.auth import UserPublic
from app.security.rbac import AuthenticatedPrincipal, require_roles
from app.services.audit_service import append_audit_event, verify_audit_chain

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
async def admin_overview(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> AdminOverviewResponse:
    """Admin-only: system overview tiles + audit chain status."""
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    active_scans = (
        await db.execute(select(func.count(Scan.id)).where(Scan.status == ScanStatus.RUNNING))
    ).scalar_one()
    queued_scans = (
        await db.execute(select(func.count(Scan.id)).where(Scan.status == ScanStatus.QUEUED))
    ).scalar_one()
    active_policy = (
        await db.execute(select(Policy).where(Policy.is_active.is_(True)).limit(1))
    ).scalar_one_or_none()
    chain = await verify_audit_chain(db)

    return AdminOverviewResponse(
        total_users=int(total_users),
        active_scans=int(active_scans),
        queued_scans=int(queued_scans),
        active_policy_version=active_policy.version if active_policy else None,
        active_policy_mode=active_policy.mode if active_policy else None,
        audit_chain_valid=chain.valid,
        audit_rows_checked=chain.checked_rows,
    )


@router.get("/users", response_model=list[UserPublic])
async def list_users(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[UserPublic]:
    """Admin-only: list platform users."""
    rows = (await db.execute(select(User).order_by(User.created_at.desc()))).scalars().all()
    return [UserPublic.model_validate(u) for u in rows]


@router.patch("/users/{user_id}", response_model=UserPublic)
async def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> UserPublic:
    """Admin-only: update user role or active status."""
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active

    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="admin.user_updated",
        target_type="user",
        target_id=str(user.id),
        metadata={"role": user.role.value, "is_active": user.is_active},
    )
    await db.commit()
    await db.refresh(user)
    return UserPublic.model_validate(user)


@router.get("/policies", response_model=list[PolicyPublic])
async def list_policies(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[PolicyPublic]:
    """Admin-only: list versioned execution policies newest first."""
    rows = (await db.execute(select(Policy).order_by(Policy.version.desc()))).scalars().all()
    return [PolicyPublic.model_validate(p) for p in rows]


@router.post("/policies", response_model=PolicyPublic, status_code=status.HTTP_201_CREATED)
async def create_policy_version(
    payload: PolicyCreateRequest,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> PolicyPublic:
    """Admin-only: publish a new active execution policy version."""
    max_ver = (await db.execute(select(func.max(Policy.version)))).scalar_one()
    next_ver = int(max_ver or 0) + 1

    await db.execute(update(Policy).values(is_active=False))
    policy = Policy(
        version=next_ver,
        mode=payload.mode,
        tool_allowlist=payload.tool_allowlist,
        limits=payload.limits,
        created_by=principal.user.id,
        is_active=True,
    )
    db.add(policy)
    await db.flush()

    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="admin.policy_published",
        target_type="policy",
        target_id=f"v{next_ver}",
        metadata={"mode": payload.mode.value, "limits": payload.limits},
    )
    await db.commit()
    await db.refresh(policy)
    return PolicyPublic.model_validate(policy)


@router.post("/policies/{version}/rollback", response_model=PolicyPublic)
async def rollback_policy(
    version: int,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> PolicyPublic:
    """Admin-only: rollback active execution policy to a previous version."""
    target = (
        await db.execute(select(Policy).where(Policy.version == version))
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="Policy version not found.")

    await db.execute(update(Policy).values(is_active=False))
    target.is_active = True

    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="admin.policy_rollback",
        target_type="policy",
        target_id=f"v{version}",
    )
    await db.commit()
    await db.refresh(target)
    return PolicyPublic.model_validate(target)


@router.get("/operations", response_model=list[LiveOperationScan])
async def list_live_operations(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[LiveOperationScan]:
    """Admin-only: list queued and running scans for live oversight."""
    rows = (
        await db.execute(
            select(Scan)
            .where(Scan.status.in_([ScanStatus.QUEUED, ScanStatus.RUNNING]))
            .order_by(Scan.created_at.desc())
        )
    ).scalars().all()
    return [LiveOperationScan.model_validate(s) for s in rows]


@router.post("/operations/scans/{scan_id}/force-stop", response_model=LiveOperationScan)
async def force_stop_scan(
    scan_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> LiveOperationScan:
    """Admin-only: emergency force-stop of an active or queued scan."""
    scan = (await db.execute(select(Scan).where(Scan.id == scan_id))).scalar_one_or_none()
    if scan is None:
        raise HTTPException(status_code=404, detail="Scan not found.")

    now = datetime.now(UTC)
    scan.cancel_requested = True
    scan.status = ScanStatus.CANCELLED
    scan.finished_at = now
    db.add(
        ScanEvent(
            scan_id=scan.id,
            event_type="scan.finished",
            payload={"status": "cancelled", "reason": "Force-stopped by Administrator"},
        )
    )
    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="admin.scan_force_stopped",
        target_type="scan",
        target_id=str(scan.id),
    )
    await db.commit()
    await db.refresh(scan)
    return LiveOperationScan.model_validate(scan)


@router.get("/command-logs", response_model=list[CommandLogPublic])
async def list_command_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[CommandLogPublic]:
    """Admin-only: inspect executed and blocked argv command steps."""
    rows = (
        await db.execute(select(ScanStep).order_by(ScanStep.step_index.desc()).limit(limit))
    ).scalars().all()
    return [CommandLogPublic.model_validate(r) for r in rows]
