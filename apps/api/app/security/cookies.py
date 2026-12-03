"""HttpOnly SameSite=Strict session and CSRF cookie helpers."""

from fastapi import Response

from app.config import get_settings


def set_auth_cookies(response: Response, session_token: str, csrf_token: str) -> None:
    """Set HttpOnly SameSite=Strict session cookie and readable CSRF cookie."""
    settings = get_settings()
    max_age = settings.session_ttl_minutes * 60

    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
        domain=settings.cookie_domain,
    )
    # CSRF cookie is readable by the SPA so it can echo it in X-CSRF-Token.
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
        domain=settings.cookie_domain,
    )


def clear_auth_cookies(response: Response) -> None:
    """Clear session and CSRF cookies on logout."""
    settings = get_settings()
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        domain=settings.cookie_domain,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        domain=settings.cookie_domain,
    )
