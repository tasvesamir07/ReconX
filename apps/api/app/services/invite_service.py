"""Invite-only registration and invitation management service."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Invitation, User, UserRole
from app.security.passwords import hash_password
from app.security.tokens import generate_opaque_token, sha256_hex
from app.services.audit_service import append_audit_event


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def create_invitation(
    db: AsyncSession,
    *,
    actor: User,
    email: str,
    role: UserRole,
    organization_name: str,
    expires_in_hours: int | None = None,
) -> tuple[Invitation, str]:
    """Create a single-use invitation and return (Invitation, raw_token)."""
    settings = get_settings()
    normalized_email = email.strip().lower()

    existing_user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    raw_token = generate_opaque_token(32)
    ttl_hours = expires_in_hours or settings.invite_ttl_hours
    invitation = Invitation(
        email=normalized_email,
        role=role,
        organization_name=organization_name.strip(),
        token_hash=sha256_hex(raw_token),
        invited_by=actor.id,
        expires_at=datetime.now(UTC) + timedelta(hours=ttl_hours),
    )
    db.add(invitation)
    await db.flush()

    await append_audit_event(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="invitation.created",
        target_type="invitation",
        target_id=str(invitation.id),
        metadata={"email": normalized_email, "role": role.value},
    )
    await db.commit()
    await db.refresh(invitation)
    return invitation, raw_token


async def get_valid_invitation(db: AsyncSession, raw_token: str) -> Invitation:
    """Validate an invitation token and reject expired or already-accepted invites."""
    token_hash = sha256_hex(raw_token)
    invitation = (
        await db.execute(select(Invitation).where(Invitation.token_hash == token_hash))
    ).scalar_one_or_none()
    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation token is invalid.",
        )
    if invitation.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Invitation has already been accepted.",
        )
    if _as_utc(invitation.expires_at) <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Invitation has expired.",
        )
    return invitation


async def accept_invitation(
    db: AsyncSession,
    *,
    raw_token: str,
    full_name: str,
    password: str,
) -> User:
    """Register a user strictly from a valid, unaccepted invitation."""
    invitation = await get_valid_invitation(db, raw_token)

    existing_user = (
        await db.execute(select(User).where(User.email == invitation.email))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account already registered for this email.",
        )

    now = datetime.now(UTC)
    user = User(
        email=invitation.email,
        full_name=full_name.strip(),
        organization_name=invitation.organization_name,
        password_hash=hash_password(password),
        role=invitation.role,
        is_active=True,
    )
    invitation.accepted_at = now
    db.add(user)
    await db.flush()

    await append_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="invitation.accepted",
        target_type="invitation",
        target_id=str(invitation.id),
        metadata={"email": user.email, "role": user.role.value},
    )
    await db.commit()
    await db.refresh(user)
    return user
