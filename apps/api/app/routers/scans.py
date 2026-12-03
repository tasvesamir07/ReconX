"""Scan submission, replayable events, SSE streaming, and cancellation routes."""

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Scan, ScanEvent, ScanStatus, UserRole
from app.db.session import get_db_session
from app.schemas.scans import ScanCreateRequest, ScanEventPublic, ScanPublic
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership, get_current_principal
from app.services.audit_service import append_audit_event
from app.services.scans_service import submit_scan_job

router = APIRouter(prefix="/scans", tags=["scans"])


async def _load_authorized_scan(
    db: AsyncSession, scan_id: uuid.UUID, principal: AuthenticatedPrincipal
) -> Scan:
    scan = (await db.execute(select(Scan).where(Scan.id == scan_id))).scalar_one_or_none()
    if scan is None:
        raise HTTPException(status_code=404, detail="Scan not found.")
    assert_row_ownership(
        principal,
        scan.client_id,
        bypass_roles=(UserRole.ADMIN, UserRole.MODERATOR),
    )
    return scan


@router.post("", response_model=ScanPublic, status_code=201)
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
    scan = await _load_authorized_scan(db, scan_id, principal)
    return ScanPublic.model_validate(scan)


@router.get("/{scan_id}/events", response_model=list[ScanEventPublic])
async def list_scan_events(
    scan_id: uuid.UUID,
    since_id: int = Query(default=0, ge=0),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> list[ScanEventPublic]:
    """Replayable event log for polling fallback and state reconstruction."""
    await _load_authorized_scan(db, scan_id, principal)
    rows = (
        await db.execute(
            select(ScanEvent)
            .where(ScanEvent.scan_id == scan_id, ScanEvent.id > since_id)
            .order_by(ScanEvent.id.asc())
        )
    ).scalars().all()
    return [ScanEventPublic.model_validate(r) for r in rows]


@router.get("/{scan_id}/stream")
async def stream_scan_events(
    scan_id: uuid.UUID,
    since_id: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """SSE endpoint replaying scan_events and streaming updates until terminal state."""
    scan = await _load_authorized_scan(db, scan_id, principal)
    cursor = since_id
    if last_event_id and last_event_id.isdigit():
        cursor = max(cursor, int(last_event_id))

    async def _event_generator() -> AsyncGenerator[str, None]:
        nonlocal cursor
        for _ in range(30):
            rows = (
                await db.execute(
                    select(ScanEvent)
                    .where(ScanEvent.scan_id == scan_id, ScanEvent.id > cursor)
                    .order_by(ScanEvent.id.asc())
                )
            ).scalars().all()
            for row in rows:
                cursor = row.id
                payload_json = json.dumps(
                    {
                        "id": row.id,
                        "scan_id": str(row.scan_id),
                        "event_type": row.event_type,
                        "payload": row.payload,
                        "created_at": row.created_at.isoformat(),
                    }
                )
                yield f"id: {row.id}\nevent: {row.event_type}\ndata: {payload_json}\n\n"

            await db.refresh(scan)
            if scan.status in (
                ScanStatus.COMPLETED,
                ScanStatus.PARTIAL,
                ScanStatus.FAILED,
                ScanStatus.CANCELLED,
                ScanStatus.ABORTED_TARGET_CHANGED,
            ):
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(_event_generator(), media_type="text/event-stream")


@router.post("/{scan_id}/cancel", response_model=ScanPublic)
async def cancel_scan(
    scan_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> ScanPublic:
    """Request cancellation of a queued or running scan (CSRF + ownership protected)."""
    scan = await _load_authorized_scan(db, scan_id, principal)
    if scan.status in (ScanStatus.QUEUED, ScanStatus.RUNNING):
        now = datetime.now(UTC)
        scan.cancel_requested = True
        scan.status = ScanStatus.CANCELLED
        scan.finished_at = now
        db.add(
            ScanEvent(
                scan_id=scan.id,
                event_type="scan.finished",
                payload={"status": "cancelled", "reason": "Cancelled by operator"},
            )
        )
        await append_audit_event(
            db,
            actor_id=principal.user.id,
            actor_role=principal.user.role,
            action="scan.cancelled",
            target_type="scan",
            target_id=str(scan.id),
        )
        await db.commit()
        await db.refresh(scan)
    return ScanPublic.model_validate(scan)
