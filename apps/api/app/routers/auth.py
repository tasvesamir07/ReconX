"""Authentication router: login, TOTP MFA enrollment/verify, logout, current user."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MessageResponse,
    MfaEnrollVerifyRequest,
    UserPublic,
)
from app.security.cookies import clear_auth_cookies, set_auth_cookies
from app.security.rate_limit import enforce_ip_rate_limit
from app.security.rbac import AuthenticatedPrincipal, get_current_principal
from app.services.audit_service import append_audit_event
from app.services.auth_service import authenticate_login, enroll_and_verify_totp

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> LoginResponse:
    """Authenticate email + password (+ TOTP for Admin/Moderator) and set Strict cookies."""
    enforce_ip_rate_limit(request, bucket_name="login", limit=20)
    result = await authenticate_login(
        db,
        email=payload.email,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    if result["cookies"] is not None:
        raw_session, raw_csrf = result["cookies"]
        set_auth_cookies(response, raw_session, raw_csrf)

    user_obj = result["user"]
    return LoginResponse(
        status=result["status"],
        mfa_required=result["mfa_required"],
        mfa_setup_required=result["mfa_setup_required"],
        provisioning_uri=result["provisioning_uri"],
        user=UserPublic.model_validate(user_obj) if user_obj is not None else None,
    )


@router.post("/mfa/verify-setup", response_model=LoginResponse)
async def verify_mfa_setup(
    payload: MfaEnrollVerifyRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> LoginResponse:
    """Complete initial TOTP enrollment and issue an MFA-verified session."""
    enforce_ip_rate_limit(request, bucket_name="mfa", limit=15)
    user, raw_session, raw_csrf = await enroll_and_verify_totp(
        db,
        email=payload.email,
        password=payload.password,
        totp_code=payload.totp_code,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    set_auth_cookies(response, raw_session, raw_csrf)
    return LoginResponse(
        status="authenticated",
        mfa_required=False,
        mfa_setup_required=False,
        user=UserPublic.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Revoke current session and clear cookies (CSRF protected)."""
    principal.session.revoked_at = datetime.now(UTC)
    await append_audit_event(
        db,
        actor_id=principal.user.id,
        actor_role=principal.user.role,
        action="auth.logout",
        target_type="session",
        target_id=str(principal.session.id),
    )
    await db.commit()
    clear_auth_cookies(response)
    return MessageResponse(message="Logged out.")


@router.get("/me", response_model=UserPublic)
async def me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> UserPublic:
    """Return authenticated user profile."""
    return UserPublic.model_validate(principal.user)
