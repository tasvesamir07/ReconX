"""Moderator-only review queue, authorization decision, and domain revocation routes."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Authorization, AuthStatus, UserRole
from app.db.session import get_db_session
from app.routers.authorizations import _to_public
from app.schemas.authorizations import (
    AuthorizationPublic,
    DomainRevokeRequest,
    DomainRevokeResponse,
    ModeratorReviewRequest,
)
from app.security.rbac import AuthenticatedPrincipal, require_roles
from app.services.authorizations_service import (
    moderator_review_authorization,
    revoke_approved_domain,
)

router = APIRouter(prefix="/moderator", tags=["moderator"])


@router.get("/queue", response_model=list[AuthorizationPublic])
async def get_review_queue(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.MODERATOR)),
    db: AsyncSession = Depends(get_db_session),
) -> list[AuthorizationPublic]:
    """Moderator-only: list pending and needs_info authorizations ordered oldest first (SLA)."""
    rows = (
        await db.execute(
            select(Authorization)
            .where(Authorization.status.in_([AuthStatus.PENDING, AuthStatus.NEEDS_INFO]))
            .order_by(Authorization.created_at.asc())
        )
    ).scalars().all()
    return [_to_public(row) for row in rows]


@router.post("/authorizations/{auth_id}/review", response_model=AuthorizationPublic)
async def review_authorization(
    auth_id: uuid.UUID,
    payload: ModeratorReviewRequest,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.MODERATOR)),
    db: AsyncSession = Depends(get_db_session),
) -> AuthorizationPublic:
    """Moderator-only: approve, request_info, or reject an authorization letter (Admin blocked)."""
    updated = await moderator_review_authorization(
        db,
        moderator=principal.user,
        auth_id=auth_id,
        payload=payload,
    )
    return _to_public(updated)


@router.post("/domains/{domain_id}/revoke", response_model=DomainRevokeResponse)
async def revoke_domain(
    domain_id: uuid.UUID,
    payload: DomainRevokeRequest,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.MODERATOR)),
    db: AsyncSession = Depends(get_db_session),
) -> DomainRevokeResponse:
    """Moderator-only: revoke an approved domain and cancel active scans."""
    return await revoke_approved_domain(
        db,
        moderator=principal.user,
        domain_id=domain_id,
        reason=payload.reason,
    )
