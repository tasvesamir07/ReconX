"""Scan submission and status routes."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Scan, UserRole
from app.db.session import get_db_session
from app.schemas.scans import ScanCreateRequest, ScanPublic
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership, get_current_principal
from app.services.scans_service import submit_scan_job

router = APIRouter(prefix="/scans", tags=["scans"])


@router.post("", response_model=ScanPublic, status_code=status.HTTP_201_CREATED)
async def create_scan(
    payload: ScanCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> ScanPublic:
    """Submit an authorized target URL for assessment and enqueue for VM poller."""
    scan, queue_pos = await submit_scan_job(
        db,
        principal=principal,
        approved_domain_id=payload.approved_domain_id,
        target_url=payload.target_url,
        level=payload.level,
    )
    out = ScanPublic.model_validate(scan)
    out.queue_position = queue_pos
    return out


@router.get("", response_model=list[ScanPublic])
async def list_scans(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> list[ScanPublic]:
    """List scans owned by caller (or all for Admin/Moderator)."""
    stmt = select(Scan).order_by(Scan.created_at.desc())
    if principal.user.role not in (UserRole.ADMIN, UserRole.MODERATOR):
        stmt = stmt.where(Scan.client_id == principal.user.id)
    rows = (await db.execute(stmt)).scalars().all()
    return [ScanPublic.model_validate(r) for r in rows]


@router.get("/{scan_id}", response_model=ScanPublic)
async def get_scan(
    scan_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> ScanPublic:
    """Return a single scan with row-level ownership enforcement."""
    scan = (await db.execute(select(Scan).where(Scan.id == scan_id))).scalar_one_or_none()
    if scan is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Scan not found.")
    assert_row_ownership(
        principal,
        scan.client_id,
        bypass_roles=(UserRole.ADMIN, UserRole.MODERATOR),
    )
    return ScanPublic.model_validate(scan)
