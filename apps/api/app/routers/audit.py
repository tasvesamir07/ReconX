"""Admin audit log router with SHA-256 hash-chain verification."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, UserRole
from app.db.session import get_db_session
from app.schemas.audit import AuditChainVerifyResponse, AuditLogEntry
from app.security.rbac import AuthenticatedPrincipal, require_roles
from app.services.audit_service import verify_audit_chain

router = APIRouter(prefix="/admin/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogEntry])
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[AuditLogEntry]:
    """Admin-only: return newest audit log entries."""
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.seq.desc()).limit(limit))
    ).scalars().all()
    return [AuditLogEntry.model_validate(row) for row in rows]


@router.get("/verify", response_model=AuditChainVerifyResponse)
async def verify_chain(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> AuditChainVerifyResponse:
    """Admin-only: verify the entire SHA-256 hash-chained audit_log."""
    return await verify_audit_chain(db)
