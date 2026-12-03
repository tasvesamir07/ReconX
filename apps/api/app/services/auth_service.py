"""Authentication service: Argon2id verification, lockout, TOTP MFA, and sessions."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Session, User
from app.security.passwords import hash_password, needs_rehash, verify_password
from app.security.rbac import MFA_REQUIRED_ROLES
from app.security.tokens import generate_opaque_token, sha256_hex
from app.security.totp import (
    build_provisioning_uri,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    verify_totp_code,
)
from app.services.audit_service import append_audit_event


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def _verify_user_credentials(
    db: AsyncSession,
    *,
    email: str,
    password: str,
) -> User:
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    now = datetime.now(UTC)
    if user.locked_until is not None and _as_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to failed login attempts.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
        await append_audit_event(
            db,
            actor_id=user.id,
            actor_role=user.role,
            action="auth.login_failed",
            target_type="user",
            target_id=str(user.id),
            metadata={"failed_attempts": user.failed_login_attempts},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


async def create_user_session(
    db: AsyncSession,
    *,
    user: User,
    mfa_verified: bool,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[Session, str, str]:
    """Create a persisted session and return (Session, raw_session_token, raw_csrf_token)."""
    settings = get_settings()
    raw_session = generate_opaque_token(32)
    raw_csrf = generate_opaque_token(24)
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)

    session_obj = Session(
        user_id=user.id,
        token_hash=sha256_hex(raw_session),
        csrf_token_hash=sha256_hex(raw_csrf),
        mfa_verified=mfa_verified,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=expires_at,
    )
    db.add(session_obj)
    await append_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="auth.login_succeeded",
        target_type="session",
        target_id=str(session_obj.id),
        metadata={"mfa_verified": mfa_verified},
    )
    await db.commit()
    return session_obj, raw_session, raw_csrf


async def authenticate_login(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    totp_code: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> dict:
    """Authenticate user credentials and enforce TOTP for Admin/Moderator."""
    user = await _verify_user_credentials(db, email=email, password=password)
    requires_mfa = user.role in MFA_REQUIRED_ROLES or user.totp_enabled

    if requires_mfa:
        if not user.totp_enabled or not user.totp_secret_encrypted:
            secret = generate_totp_secret()
            user.totp_secret_encrypted = encrypt_totp_secret(secret)
            await db.commit()
            return {
                "status": "mfa_setup_required",
                "mfa_required": True,
                "mfa_setup_required": True,
                "provisioning_uri": build_provisioning_uri(secret, user.email),
                "user": None,
                "cookies": None,
            }

        if not totp_code:
            await db.commit()
            return {
                "status": "mfa_required",
                "mfa_required": True,
                "mfa_setup_required": False,
                "provisioning_uri": None,
                "user": None,
                "cookies": None,
            }

        secret = decrypt_totp_secret(user.totp_secret_encrypted)
        if not secret or not verify_totp_code(secret, totp_code):
            await append_audit_event(
                db,
                actor_id=user.id,
                actor_role=user.role,
                action="auth.mfa_failed",
                target_type="user",
                target_id=str(user.id),
            )
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid TOTP verification code.",
            )

    _, raw_session, raw_csrf = await create_user_session(
        db,
        user=user,
        mfa_verified=requires_mfa,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "status": "authenticated",
        "mfa_required": False,
        "mfa_setup_required": False,
        "provisioning_uri": None,
        "user": user,
        "cookies": (raw_session, raw_csrf),
    }


async def enroll_and_verify_totp(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    totp_code: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, str, str]:
    """Verify the first TOTP code, enable MFA on the user, and issue an MFA-verified session."""
    user = await _verify_user_credentials(db, email=email, password=password)
    if not user.totp_secret_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA enrollment has not been initiated.",
        )

    secret = decrypt_totp_secret(user.totp_secret_encrypted)
    if not secret or not verify_totp_code(secret, totp_code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid TOTP verification code.",
        )

    user.totp_enabled = True
    await append_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="auth.mfa_enrolled",
        target_type="user",
        target_id=str(user.id),
    )
    _, raw_session, raw_csrf = await create_user_session(
        db,
        user=user,
        mfa_verified=True,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user, raw_session, raw_csrf
