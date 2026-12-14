"""OAuth 2.0 sign-in helpers for Google and GitHub.

Deliberately dependency-free (httpx + stdlib): the API only needs the
authorization-code dance, a token exchange and a profile lookup, so a full
OAuth framework would add more surface than value.
"""
import base64
import json
import secrets
from dataclasses import dataclass
from typing import Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.config import settings

OAUTH_STATE_COOKIE = "reconx_oauth_state"
OAUTH_STATE_TTL_SECONDS = 600

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USERINFO_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


class OAuthError(Exception):
    """Raised when an OAuth provider flow cannot be completed safely."""


@dataclass(frozen=True)
class OAuthProfile:
    subject: str
    email: str
    display_name: str
    avatar_url: Optional[str] = None


def _provider_settings(provider: str) -> Dict[str, str]:
    if provider == "google":
        return {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "authorize_url": GOOGLE_AUTHORIZE_URL,
            "token_url": GOOGLE_TOKEN_URL,
            "scope": "openid email profile",
        }
    if provider == "github":
        return {
            "client_id": settings.GITHUB_CLIENT_ID,
            "client_secret": settings.GITHUB_CLIENT_SECRET,
            "redirect_uri": settings.GITHUB_REDIRECT_URI,
            "authorize_url": GITHUB_AUTHORIZE_URL,
            "token_url": GITHUB_TOKEN_URL,
            "scope": "read:user user:email",
        }
    raise OAuthError("Unsupported OAuth provider.")


def enabled_providers() -> List[str]:
    """Providers with a complete client configuration."""
    enabled = []
    for name in ("google", "github"):
        values = _provider_settings(name)
        if values["client_id"] and values["client_secret"]:
            enabled.append(name)
    return enabled


def is_enabled(provider: str) -> bool:
    try:
        values = _provider_settings(provider)
    except OAuthError:
        return False
    return bool(values["client_id"] and values["client_secret"])


def safe_redirect(value: Optional[str]) -> str:
    """Only allow same-site absolute paths as post-login destinations."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/dashboard"


def encode_state(provider: str, state: str, redirect: str) -> str:
    payload = json.dumps(
        {"p": provider, "s": state, "r": safe_redirect(redirect)},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_state(value: Optional[str]) -> Optional[dict]:
    if not value:
        return None
    try:
        padded = value + "=" * (-len(value) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, UnicodeError):
        return None
    if not isinstance(data, dict) or not data.get("p") or not data.get("s"):
        return None
    return data


def new_state_token() -> str:
    return secrets.token_urlsafe(32)


def authorize_url(provider: str, redirect: str = "/dashboard", state: Optional[str] = None) -> str:
    values = _provider_settings(provider)
    if not values["client_id"] or not values["client_secret"]:
        raise OAuthError(f"{provider} sign-in is not configured.")
    state = state or encode_state(provider, new_state_token(), redirect)
    params = {
        "client_id": values["client_id"],
        "redirect_uri": values["redirect_uri"],
        "response_type": "code",
        "scope": values["scope"],
        "state": state,
    }
    if provider == "google":
        params["access_type"] = "online"
        params["prompt"] = "select_account"
    return f"{values['authorize_url']}?{urlencode(params)}"


async def _exchange_code(provider: str, code: str) -> str:
    values = _provider_settings(provider)
    data = {
        "client_id": values["client_id"],
        "client_secret": values["client_secret"],
        "code": code,
        "redirect_uri": values["redirect_uri"],
        "grant_type": "authorization_code",
    }
    headers = {"Accept": "application/json"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(values["token_url"], data=data, headers=headers)
        if response.status_code != 200:
            raise OAuthError("The provider rejected the authorization code.")
        payload = response.json()
    token = payload.get("access_token")
    if not token or not isinstance(token, str):
        raise OAuthError("The provider did not return an access token.")
    return token


async def _google_profile(token: str) -> OAuthProfile:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            raise OAuthError("Could not read the Google profile.")
        data = response.json()

    email = (data.get("email") or "").strip().lower()
    # Never trust an unverified address to link an existing account.
    if not email or not data.get("email_verified"):
        raise OAuthError("Google did not confirm a verified email address.")
    return OAuthProfile(
        subject=str(data.get("sub") or ""),
        email=email,
        display_name=data.get("name") or email.split("@")[0],
        avatar_url=data.get("picture"),
    )


async def _github_profile(token: str) -> OAuthProfile:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(GITHUB_USERINFO_URL, headers=headers)
        if response.status_code != 200:
            raise OAuthError("Could not read the GitHub profile.")
        data = response.json()

        email = (data.get("email") or "").strip().lower()
        if not email:
            # Private emails are only exposed through the dedicated endpoint.
            emails_response = await client.get(GITHUB_EMAILS_URL, headers=headers)
            if emails_response.status_code == 200:
                emails = emails_response.json()
                verified = [
                    entry for entry in emails
                    if isinstance(entry, dict) and entry.get("verified")
                ]
                primary = next(
                    (entry for entry in verified if entry.get("primary")),
                    verified[0] if verified else None,
                )
                if primary:
                    email = (primary.get("email") or "").strip().lower()

    if not email:
        raise OAuthError("GitHub did not expose a verified email address.")
    return OAuthProfile(
        subject=str(data.get("id") or ""),
        email=email,
        display_name=data.get("name") or data.get("login") or email.split("@")[0],
        avatar_url=data.get("avatar_url"),
    )


async def exchange_and_profile(provider: str, code: str) -> OAuthProfile:
    token = await _exchange_code(provider, code)
    if provider == "google":
        profile = await _google_profile(token)
    elif provider == "github":
        profile = await _github_profile(token)
    else:
        raise OAuthError("Unsupported OAuth provider.")
    if not profile.subject:
        raise OAuthError("The provider did not return a stable account identifier.")
    return profile
