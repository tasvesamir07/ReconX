"""Server-side RBAC, CSRF enforcement, MFA enforcement, and row-level ownership."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Session, User, UserRole
from app.db.session import get_db_session
from app.security.rate_limit import ROLE_RPM_LIMITS, rate_limiter
from app.security.tokens import constant_time_equals, sha256_hex

MFA_REQUIRED_ROLES = {UserRole.ADMIN, UserRole.MODERATOR}
SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Resolved authenticated user + active session."""

    user: User
    session: Session


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def get_current_principal(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> AuthenticatedPrincipal:
    """Validate session cookie, CSRF on mutating methods, and MFA for privileged roles."""
    settings = get_settings()
    raw_session = request.cookies.get(settings.session_cookie_name)
    if not raw_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = sha256_hex(raw_session)
    stmt = (
        select(Session, User)
        .join(User, User.id == Session.user_id)
        .where(Session.token_hash == token_hash)
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        )

    session_obj, user = row
    now = datetime.now(UTC)
    if session_obj.revoked_at is not None or _as_utc(session_obj.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    # Enforce CSRF double-submit bound to session on all state-changing routes.
    if request.method.upper() not in SAFE_HTTP_METHODS:
        csrf_header = request.headers.get("X-CSRF-Token", "")
        csrf_cookie = request.cookies.get(settings.csrf_cookie_name, "")
        if (
            not csrf_header
            or not csrf_cookie
            or not constant_time_equals(csrf_header, csrf_cookie)
            or not constant_time_equals(sha256_hex(csrf_header), session_obj.csrf_token_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF verification failed.",
            )

    # Privileged roles must have completed TOTP verification on this session.
    if user.role in MFA_REQUIRED_ROLES and not session_obj.mfa_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TOTP MFA verification required for this role.",
        )

    rpm = ROLE_RPM_LIMITS.get(user.role.value, 120)
    rate_limiter.check(f"user:{user.id}", limit=rpm)

    return AuthenticatedPrincipal(user=user, session=session_obj)


def require_roles(*allowed_roles: UserRole):
    """Return a FastAPI dependency enforcing server-side role membership."""

    async def _dependency(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
    ) -> AuthenticatedPrincipal:
        if principal.user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation.",
            )
        return principal

    return _dependency


def assert_row_ownership(
    principal: AuthenticatedPrincipal,
    owner_id: uuid.UUID,
    bypass_roles: tuple[UserRole, ...] = (UserRole.ADMIN,),
) -> None:
    """Enforce row-level ownership unless principal holds an explicit oversight role."""
    if principal.user.role in bypass_roles:
        return
    if principal.user.id != owner_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this resource.",
        )
