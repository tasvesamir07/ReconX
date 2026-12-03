"""Tests for invite-only registration, expiry, and single-use enforcement."""

from datetime import UTC, datetime, timedelta

import pyotp
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Invitation, UserRole
from tests.conftest import seed_user


async def _login_admin(client: AsyncClient, db_session: AsyncSession) -> str:
    _, secret = await seed_user(
        db_session,
        email="admin-invite@reconx.example.com",
        password="AdminStrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=True,
    )
    assert secret is not None
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin-invite@reconx.example.com",
            "password": "AdminStrongPassword!123",
            "totp_code": pyotp.TOTP(secret).now(),
        },
    )
    assert resp.status_code == 200
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None
    return csrf


async def test_invite_lifecycle_and_single_use(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    csrf = await _login_admin(client, db_session)

    create_resp = await client.post(
        "/api/v1/invitations",
        headers={"X-CSRF-Token": csrf},
        json={
            "email": "newclient@corp.example.com",
            "role": "client",
            "organization_name": "Corp Security",
            "expires_in_hours": 24,
        },
    )
    assert create_resp.status_code == 201
    invite_token = create_resp.json()["invite_token"]

    validate_resp = await client.get(f"/api/v1/invitations/validate?token={invite_token}")
    assert validate_resp.status_code == 200
    assert validate_resp.json()["valid"] is True
    assert validate_resp.json()["email"] == "newclient@corp.example.com"

    accept_resp = await client.post(
        "/api/v1/invitations/accept",
        json={
            "token": invite_token,
            "full_name": "Alice Analyst",
            "password": "SuperSecurePassword!2026",
        },
    )
    assert accept_resp.status_code == 201
    assert accept_resp.json()["role"] == "client"

    # Re-using the same token must fail with 410 Gone
    reuse_resp = await client.post(
        "/api/v1/invitations/accept",
        json={
            "token": invite_token,
            "full_name": "Alice Analyst",
            "password": "SuperSecurePassword!2026",
        },
    )
    assert reuse_resp.status_code == 410


async def test_expired_invite_rejected(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    csrf = await _login_admin(client, db_session)
    create_resp = await client.post(
        "/api/v1/invitations",
        headers={"X-CSRF-Token": csrf},
        json={
            "email": "expired@corp.example.com",
            "role": "moderator",
            "organization_name": "Corp Security",
        },
    )
    assert create_resp.status_code == 201
    invite_token = create_resp.json()["invite_token"]

    inv = (
        await db_session.execute(
            select(Invitation).where(Invitation.email == "expired@corp.example.com")
        )
    ).scalar_one()
    inv.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await db_session.commit()

    validate_resp = await client.get(f"/api/v1/invitations/validate?token={invite_token}")
    assert validate_resp.status_code == 410
