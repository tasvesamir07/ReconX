"""Tests for the dependency-free OAuth helpers (network mocked)."""
import json
import urllib.parse

import pytest

from app.config import settings
from app.services import oauth_service
from app.services.oauth_service import (
    OAuthError,
    OAuthProfile,
    authorize_url,
    decode_state,
    enabled_providers,
    encode_state,
    exchange_and_profile,
    is_enabled,
    new_state_token,
    safe_redirect,
)


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "google-id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "google-secret")
    monkeypatch.setattr(settings, "GOOGLE_REDIRECT_URI", "http://localhost/cb/google")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "github-id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "github-secret")
    monkeypatch.setattr(settings, "GITHUB_REDIRECT_URI", "http://localhost/cb/github")


@pytest.fixture
def unconfigured(monkeypatch):
    for name in (
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GITHUB_CLIENT_ID",
        "GITHUB_CLIENT_SECRET",
    ):
        monkeypatch.setattr(settings, name, "")


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload


class FakeClient:
    """Scripted async httpx.AsyncClient replacement."""

    scripts = {}
    calls = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, data=None, headers=None):
        FakeClient.calls.append(("POST", url, data))
        return FakeClient.scripts[url]

    async def get(self, url, headers=None):
        FakeClient.calls.append(("GET", url, headers))
        return FakeClient.scripts[url]


@pytest.fixture
def fake_httpx(monkeypatch):
    FakeClient.calls = []
    monkeypatch.setattr(oauth_service.httpx, "AsyncClient", FakeClient)
    return FakeClient


def test_provider_enablement(configured):
    assert enabled_providers() == ["google", "github"]
    assert is_enabled("google") is True
    assert is_enabled("github") is True
    assert is_enabled("twitter") is False


def test_provider_enablement_unconfigured(unconfigured):
    assert enabled_providers() == []
    assert is_enabled("google") is False


def test_safe_redirect():
    assert safe_redirect("/dashboard/scans") == "/dashboard/scans"
    assert safe_redirect(None) == "/dashboard"
    assert safe_redirect("") == "/dashboard"
    assert safe_redirect("https://evil.example") == "/dashboard"
    assert safe_redirect("//evil.example") == "/dashboard"
    assert safe_redirect("/\\evil") == "/dashboard"


def test_state_round_trip():
    state = encode_state("google", "nonce", "/settings")
    decoded = decode_state(state)
    assert decoded == {"p": "google", "s": "nonce", "r": "/settings"}
    # Unsafe redirects are normalized before encoding.
    assert decode_state(encode_state("github", "n", "https://evil.example"))["r"] == "/dashboard"


def test_decode_state_rejects_garbage():
    assert decode_state(None) is None
    assert decode_state("") is None
    assert decode_state("!!!not-base64!!!") is None
    # Valid base64 but not a state payload.
    import base64

    assert decode_state(base64.urlsafe_b64encode(b'"str"').decode()) is None
    assert decode_state(base64.urlsafe_b64encode(json.dumps({"p": "google"}).encode()).decode()) is None


def test_new_state_token_unique():
    assert new_state_token() != new_state_token()
    assert len(new_state_token()) >= 32


def test_authorize_url_google_and_github(configured):
    google = authorize_url("google", "/settings")
    parsed = urllib.parse.urlsplit(google)
    params = urllib.parse.parse_qs(parsed.query)
    assert parsed.netloc == "accounts.google.com"
    assert params["client_id"] == ["google-id"]
    assert params["redirect_uri"] == ["http://localhost/cb/google"]
    assert params["state"][0]
    assert decode_state(params["state"][0])["r"] == "/settings"
    assert params["prompt"] == ["select_account"]

    github = authorize_url("github", state="fixed-state")
    params = urllib.parse.parse_qs(urllib.parse.urlsplit(github).query)
    assert params["state"] == ["fixed-state"]
    assert params["redirect_uri"] == ["http://localhost/cb/github"]


def test_authorize_url_requires_configuration(unconfigured):
    with pytest.raises(OAuthError):
        authorize_url("google")
    with pytest.raises(OAuthError):
        authorize_url("twitter")


@pytest.mark.asyncio
async def test_google_exchange_happy_path(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GOOGLE_USERINFO_URL: FakeResponse(
            200,
            {
                "sub": "123",
                "email": "User@Example.com",
                "email_verified": True,
                "name": "Real User",
                "picture": "https://img",
            },
        ),
    }
    profile = await exchange_and_profile("google", "code")
    assert profile == OAuthProfile(
        subject="123",
        email="user@example.com",
        display_name="Real User",
        avatar_url="https://img",
    )


@pytest.mark.asyncio
async def test_google_rejects_unverified_email(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GOOGLE_USERINFO_URL: FakeResponse(
            200, {"sub": "123", "email": "user@example.com", "email_verified": False}
        ),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("google", "code")


@pytest.mark.asyncio
async def test_exchange_rejects_bad_token_response(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(400, {"error": "bad_code"}),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("google", "code")


@pytest.mark.asyncio
async def test_exchange_rejects_missing_access_token(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {}),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("google", "code")


@pytest.mark.asyncio
async def test_github_public_email(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GITHUB_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GITHUB_USERINFO_URL: FakeResponse(
            200,
            {"id": 77, "email": "Dev@Example.com", "name": "Dev", "avatar_url": "https://a"},
        ),
    }
    profile = await exchange_and_profile("github", "code")
    assert profile.subject == "77"
    assert profile.email == "dev@example.com"
    assert profile.display_name == "Dev"


@pytest.mark.asyncio
async def test_github_private_email_fallback(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GITHUB_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GITHUB_USERINFO_URL: FakeResponse(
            200, {"id": 77, "email": None, "login": "devlogin"}
        ),
        oauth_service.GITHUB_EMAILS_URL: FakeResponse(
            200,
            [
                {"email": "old@example.com", "verified": False, "primary": True},
                {"email": "secondary@example.com", "verified": True, "primary": False},
                {"email": "primary@example.com", "verified": True, "primary": True},
            ],
        ),
    }
    profile = await exchange_and_profile("github", "code")
    assert profile.email == "primary@example.com"
    assert profile.display_name == "devlogin"


@pytest.mark.asyncio
async def test_github_no_verified_email(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GITHUB_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GITHUB_USERINFO_URL: FakeResponse(200, {"id": 77}),
        oauth_service.GITHUB_EMAILS_URL: FakeResponse(
            200, [{"email": "unverified@example.com", "verified": False}]
        ),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("github", "code")


@pytest.mark.asyncio
async def test_unsupported_provider(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("twitter", "code")


@pytest.mark.asyncio
async def test_profile_requires_stable_subject(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GOOGLE_USERINFO_URL: FakeResponse(
            200, {"email": "user@example.com", "email_verified": True}
        ),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("google", "code")


@pytest.mark.asyncio
async def test_google_profile_read_failure(configured, fake_httpx):
    fake_httpx.scripts = {
        oauth_service.GOOGLE_TOKEN_URL: FakeResponse(200, {"access_token": "tok"}),
        oauth_service.GOOGLE_USERINFO_URL: FakeResponse(500, {}),
    }
    with pytest.raises(OAuthError):
        await exchange_and_profile("google", "code")
