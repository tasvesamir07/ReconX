"""Tests for Argon2id, HttpOnly SameSite=Strict cookies, CSRF, TOTP MFA, RBAC, and ownership."""

import uuid

import pyotp
import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Session, UserRole
from app.security.passwords import hash_password, verify_password
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership
from tests.conftest import seed_user


def test_argon2id_hashing() -> None:
    digest = hash_password("CorrectHorseBatteryStaple!2026")
    assert digest.startswith("$argon2id$")
    assert verify_password("CorrectHorseBatteryStaple!2026", digest) is True
    assert verify_password("wrong-password", digest) is False


async def test_client_login_sets_strict_cookies_and_csrf_enforced(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_user(
        db_session,
        email="client@acme.example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "client@acme.example.com", "password": "StrongPassword!123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "authenticated"
    assert body["user"]["role"] == "client"

    set_cookie_headers = resp.headers.get_list("set-cookie")
    session_cookie_hdr = next(h for h in set_cookie_headers if h.startswith("reconx_session="))
    assert "HttpOnly" in session_cookie_hdr
    assert "samesite=strict" in session_cookie_hdr.lower()

    # Security headers present
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"

    # GET /me works with cookies
    me_resp = await client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "client@acme.example.com"

    # Mutating POST without X-CSRF-Token is blocked
    logout_no_csrf = await client.post("/api/v1/auth/logout")
    assert logout_no_csrf.status_code == 403

    # Mutating POST with matching X-CSRF-Token succeeds
    csrf_token = client.cookies.get("reconx_csrf")
    assert csrf_token
    logout_ok = await client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout_ok.status_code == 200


async def test_admin_totp_enrollment_and_rbac_enforcement(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_user(
        db_session,
        email="admin@reconx.example.com",
        password="AdminStrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=False,
    )

    # First login without TOTP setup returns provisioning_uri
    step1 = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@reconx.example.com", "password": "AdminStrongPassword!123"},
    )
    assert step1.status_code == 200
    data1 = step1.json()
    assert data1["status"] == "mfa_setup_required"
    assert data1["mfa_setup_required"] is True
    assert data1["provisioning_uri"].startswith("otpauth://totp/")

    # Extract secret from otpauth URI to simulate authenticator app
    secret = data1["provisioning_uri"].split("secret=")[1].split("&")[0]
    code = pyotp.TOTP(secret).now()

    step2 = await client.post(
        "/api/v1/auth/mfa/verify-setup",
        json={
            "email": "admin@reconx.example.com",
            "password": "AdminStrongPassword!123",
            "totp_code": code,
        },
    )
    assert step2.status_code == 200
    assert step2.json()["status"] == "authenticated"
    assert step2.json()["user"]["totp_enabled"] is True

    # Admin can access audit-logs
    audit_resp = await client.get("/api/v1/admin/audit-logs")
    assert audit_resp.status_code == 200


async def test_client_cannot_access_admin_routes_and_ownership_enforced(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user, _ = await seed_user(
        db_session,
        email="client2@acme.example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    await client.post(
        "/api/v1/auth/login",
        json={"email": "client2@acme.example.com", "password": "StrongPassword!123"},
    )

    resp = await client.get("/api/v1/admin/audit-logs")
    assert resp.status_code == 403

    principal = AuthenticatedPrincipal(
        user=user,
        session=Session(
            user_id=user.id,
            token_hash="x",
            csrf_token_hash="y",
            mfa_verified=False,
            expires_at=user.created_at,
        ),
    )
    assert_row_ownership(principal, user.id)
    with pytest.raises(HTTPException) as exc:
        assert_row_ownership(principal, uuid.uuid4())
    assert exc.value.status_code == 403
