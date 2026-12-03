"""Invitations router: Admin-only creation/listing and invite-only registration."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Invitation, UserRole
from app.db.session import get_db_session
from app.schemas.auth import UserPublic
from app.schemas.invitations import (
    InvitationCreatedResponse,
    InvitationCreateRequest,
    InvitationPublic,
    InvitationValidateResponse,
    RegisterWithInviteRequest,
)
from app.security.rate_limit import enforce_ip_rate_limit
from app.security.rbac import AuthenticatedPrincipal, require_roles
from app.services.invite_service import (
    accept_invitation,
    create_invitation,
    get_valid_invitation,
)

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.post(
    "",
    response_model=InvitationCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    payload: InvitationCreateRequest,
    principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> InvitationCreatedResponse:
    """Admin-only: create an invitation for invite-only registration."""
    invitation, raw_token = await create_invitation(
        db,
        actor=principal.user,
        email=payload.email,
        role=payload.role,
        organization_name=payload.organization_name,
        expires_in_hours=payload.expires_in_hours,
    )
    return InvitationCreatedResponse(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        organization_name=invitation.organization_name,
        expires_at=invitation.expires_at,
        invite_token=raw_token,
    )


@router.get("", response_model=list[InvitationPublic])
async def list_invites(
    _principal: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db_session),
) -> list[InvitationPublic]:
    """Admin-only: list issued invitations."""
    rows = (
        await db.execute(select(Invitation).order_by(Invitation.created_at.desc()))
    ).scalars().all()
    return [InvitationPublic.model_validate(row) for row in rows]


@router.get("/validate", response_model=InvitationValidateResponse)
async def validate_invite(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> InvitationValidateResponse:
    """Validate an invitation token before rendering the 3-step registration stepper."""
    enforce_ip_rate_limit(request, bucket_name="invite_validate", limit=30)
    invitation = await get_valid_invitation(db, token)
    return InvitationValidateResponse(
        valid=True,
        email=invitation.email,
        role=invitation.role,
        organization_name=invitation.organization_name,
        expires_at=invitation.expires_at,
    )


@router.post(
    "/accept",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
async def accept_invite(
    payload: RegisterWithInviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> UserPublic:
    """Complete invite-only registration using a single-use invitation token."""
    enforce_ip_rate_limit(request, bucket_name="invite_accept", limit=15)
    user = await accept_invitation(
        db,
        raw_token=payload.token,
        full_name=payload.full_name,
        password=payload.password,
    )
    return UserPublic.model_validate(user)
