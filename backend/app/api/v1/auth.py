import hmac
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_session_token
from app.config import settings
from app.core.csrf import clear_csrf_cookie, set_csrf_cookie
from app.core.exceptions import PolicyViolationError, ReconXException
from app.core.rate_limit import client_ip, limit_auth_requests, limit_login_attempts
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordConfirmRequest,
    ChangePasswordOTPRequest,
    FirebaseAuthRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionUserResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.services import oauth_service
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.captcha_service import CaptchaService
from app.services.otp_service import OTPService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _establish_session(response: Response, session_token: str) -> None:
    """Attach the HttpOnly session cookie and a readable CSRF token."""
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=session_token,
        max_age=settings.SESSION_IDLE_TIMEOUT_MINUTES * 60,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.cookie_samesite,
        path="/"
    )
    csrf_token = set_csrf_cookie(response)
    # Exposed for deployments where the API remains on a different origin and
    # the cookie is not readable from the frontend's document.cookie.
    response.headers[settings.CSRF_HEADER_NAME] = csrf_token

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth_requests)],
)
async def register(data: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    await CaptchaService.verify(data.captcha_token, client_ip(request))
    user = await AuthService.register(
        db,
        data.email,
        data.password,
        data.display_name,
        phone_number=data.phone_number,
        account_type=data.account_type or "analyst",
        organization_name=data.organization_name
    )
    AuditService.log(
        db, "user.register", "user", str(user.id),
        actor_id=user.id,
        metadata_json={"role": user.platform_role, "account_type": data.account_type}
    )
    return user

@router.post("/verify-email", response_model=UserResponse)
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = AuthService.verify_email(db, data.email, data.otp)
    AuditService.log(db, "user.verify_email", "user", str(user.id), actor_id=user.id)
    return user

@router.post("/resend-verification", dependencies=[Depends(limit_auth_requests)])
async def resend_verification(
    data: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    await CaptchaService.verify(data.captcha_token, client_ip(request))
    await OTPService.create_and_send_otp(db, data.email, "email_verification")
    return {"message": "Verification code sent if the email is registered."}

@router.post(
    "/login",
    response_model=UserResponse,
    dependencies=[Depends(limit_auth_requests), Depends(limit_login_attempts)],
)
def login(data: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    request_ip = client_ip(request)
    user_agent = request.headers.get("User-Agent")
    user, session_token = AuthService.login(db, data.email, data.password, request_ip, user_agent)

    # Secure HTTP-only session cookie. SameSite=None is only used when the
    # deployment is genuinely cross-site (requires Secure); CSRF tokens are
    # enforced on every unsafe request regardless.
    _establish_session(response, session_token)
    AuditService.log(db, "user.login", "user", str(user.id), actor_id=user.id, ip_address=request_ip)
    return user


@router.get("/oauth/providers")
def oauth_providers():
    """List OAuth providers that have a complete server configuration."""
    return {
        "providers": oauth_service.enabled_providers(),
        "firebase_google": bool((settings.FIREBASE_PROJECT_ID or "").strip()),
    }

@router.post("/firebase/google", dependencies=[Depends(limit_auth_requests)])
async def firebase_google_login(
    data: FirebaseAuthRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Verify a Firebase Google Sign-In ID token and establish a ReconX session."""
    from app.services.firebase_auth_service import verify_firebase_id_token

    try:
        profile = await verify_firebase_id_token(data.id_token)
    except oauth_service.OAuthError as exc:
        raise ReconXException(401, "FIREBASE_AUTH_FAILED", str(exc))

    user, session_token = AuthService.login_with_oauth(
        db,
        provider="firebase_google",
        provider_subject=profile.subject,
        provider_email=profile.email,
        display_name=profile.display_name,
        avatar_url=None,
        ip=client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    AuditService.log(
        db,
        "user.login_firebase_google",
        "user",
        str(user.id),
        actor_id=user.id,
        ip_address=client_ip(request),
        metadata_json={"provider": "firebase_google"},
    )
    _establish_session(response, session_token)
    return {"user": user, "status": "authenticated"}


@router.get("/oauth/{provider}/start")
def oauth_start(provider: str, redirect: str = "/dashboard"):
    if not oauth_service.is_enabled(provider):
        raise ReconXException(
            404,
            "OAUTH_NOT_CONFIGURED",
            f"{provider.title()} sign-in is not configured on this deployment.",
        )
    state_value = oauth_service.encode_state(
        provider, oauth_service.new_state_token(), redirect
    )
    location = oauth_service.authorize_url(provider, redirect, state=state_value)
    response = RedirectResponse(location, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key=oauth_service.OAUTH_STATE_COOKIE,
        value=state_value,
        max_age=oauth_service.OAUTH_STATE_TTL_SECONDS,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/api/v1/auth/oauth",
    )
    return response


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    db: Session = Depends(get_db),
):
    frontend = settings.FRONTEND_BASE_URL.rstrip("/")
    cookie_state = request.cookies.get(oauth_service.OAUTH_STATE_COOKIE)
    decoded = oauth_service.decode_state(state)

    def _fail(reason: str = "oauth_failed") -> RedirectResponse:
        failure = RedirectResponse(f"{frontend}/login?error={reason}", status_code=status.HTTP_302_FOUND)
        failure.delete_cookie(oauth_service.OAUTH_STATE_COOKIE, path="/api/v1/auth/oauth")
        return failure

    if not code or not state or not cookie_state or not hmac.compare_digest(state, cookie_state):
        return _fail("oauth_state")
    if not decoded or decoded.get("p") != provider:
        return _fail("oauth_state")

    try:
        profile = await oauth_service.exchange_and_profile(provider, code)
    except oauth_service.OAuthError:
        return _fail()

    try:
        user, session_token = AuthService.login_with_oauth(
            db,
            provider=provider,
            provider_subject=profile.subject,
            provider_email=profile.email,
            display_name=profile.display_name,
            avatar_url=profile.avatar_url,
            ip=client_ip(request),
            user_agent=request.headers.get("User-Agent"),
        )
    except ReconXException:
        return _fail("oauth_account")

    AuditService.log(
        db, "user.login_oauth", "user", str(user.id),
        actor_id=user.id, ip_address=client_ip(request),
        metadata_json={"provider": provider},
    )

    destination = frontend + oauth_service.safe_redirect(decoded.get("r"))
    response = RedirectResponse(destination, status_code=status.HTTP_302_FOUND)
    _establish_session(response, session_token)
    response.delete_cookie(oauth_service.OAUTH_STATE_COOKIE, path="/api/v1/auth/oauth")
    return response

@router.post("/logout")
def logout(response: Response, token: Optional[str] = Depends(get_session_token), db: Session = Depends(get_db)):
    if token:
        AuthService.logout(db, token)
    response.delete_cookie(
        settings.SESSION_COOKIE_NAME,
        path="/",
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.cookie_samesite
    )
    clear_csrf_cookie(response)
    return {"message": "Logged out successfully."}

@router.post("/forgot-password", dependencies=[Depends(limit_auth_requests)])
async def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    await CaptchaService.verify(data.captcha_token, client_ip(request))
    user = db.query(User).filter(User.email == data.email.strip().lower()).first()
    if not user:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("No account found with this email address.")
    if not user.email_verified_at:
        from app.core.exceptions import ReconXException
        raise ReconXException(
            400,
            "EMAIL_NOT_VERIFIED",
            "Please verify your email address before resetting your password.",
        )
    await OTPService.create_and_send_otp(db, user.email, "password_reset", str(user.id))
    return {"message": "A 6-character verification code has been sent to your email."}

@router.post("/reset-password", dependencies=[Depends(limit_auth_requests)])
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    AuthService.reset_password(db, data.email, data.otp, data.new_password)
    return {"message": "Password reset successfully. Please log in with your new password."}

@router.post("/change-password/request-otp", dependencies=[Depends(limit_auth_requests)])
async def request_change_password_otp(
    data: ChangePasswordOTPRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.core.exceptions import AuthenticationError, ReconXException
    from app.core.security import verify_password

    if not user.password_hash or not verify_password(data.current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")
    if data.new_password != data.confirm_password:
        raise ReconXException(400, "PASSWORD_MISMATCH", "New password and confirmation do not match.")
    if data.current_password == data.new_password:
        raise ReconXException(400, "PASSWORD_UNCHANGED", "New password must be different from your current password.")

    await OTPService.create_and_send_otp(db, user.email, "password_change", str(user.id))
    return {"message": f"A 6-character verification OTP has been sent to {user.email}."}

@router.post("/change-password/confirm", dependencies=[Depends(limit_auth_requests)])
def confirm_change_password(
    data: ChangePasswordConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.core.exceptions import AuthenticationError, ReconXException
    from app.core.security import hash_password, verify_password

    if not user.password_hash or not verify_password(data.current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")
    if data.new_password != data.confirm_password:
        raise ReconXException(400, "PASSWORD_MISMATCH", "New password and confirmation do not match.")
    if data.current_password == data.new_password:
        raise ReconXException(400, "PASSWORD_UNCHANGED", "New password must be different from your current password.")

    OTPService.verify_otp(db, user.email, data.otp, "password_change")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    AuditService.log(db, "user.change_password", "user", str(user.id), actor_id=user.id)
    return {"message": "Password changed successfully."}

@router.get("/me", response_model=SessionUserResponse)
def get_me(response: Response, request: Request, user: User = Depends(get_current_user)):
    # Ensure existing sessions (created before CSRF support) receive a token.
    if not request.cookies.get(settings.CSRF_COOKIE_NAME):
        csrf_token = set_csrf_cookie(response)
        response.headers[settings.CSRF_HEADER_NAME] = csrf_token
    return {
        "user": user,
        "active_organization_id": None,
        "role_in_active_organization": None
    }

@router.put("/profile", response_model=UserResponse)
def update_profile(
    data: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if data.display_name is not None:
        user.display_name = data.display_name.strip()

    if data.phone_number is not None:
        user.phone_number = data.phone_number.strip() or None

    if data.avatar_url is not None:
        avatar_url = data.avatar_url.strip()
        if avatar_url:
            from urllib.parse import urlparse
            parsed = urlparse(avatar_url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise PolicyViolationError(
                    "INVALID_AVATAR_URL",
                    "Avatar URL must be an absolute http(s) URL.",
                )
            user.avatar_url = avatar_url
        else:
            user.avatar_url = None

    if data.bio is not None:
        user.bio = data.bio.strip() or None

    db.commit()
    db.refresh(user)
    return user


