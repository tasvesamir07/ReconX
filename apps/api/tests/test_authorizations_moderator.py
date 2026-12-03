"""Tests for upload sniffing, AV checks, AI extraction mismatches, Moderator RBAC, and revoke."""

from datetime import UTC, datetime, timedelta

import pyotp
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    Policy,
    Scan,
    ScanLevel,
    ScanMode,
    ScanStatus,
    UserRole,
)
from tests.conftest import seed_user


async def _login_user(
    client: AsyncClient, *, email: str, password: str, totp_secret: str | None = None
) -> str:
    payload: dict[str, str] = {"email": email, "password": password}
    if totp_secret:
        payload["totp_code"] = pyotp.TOTP(totp_secret).now()
    resp = await client.post("/api/v1/auth/login", json=payload)
    assert resp.status_code == 200
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None
    return csrf


async def test_upload_sniffing_and_av_block(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_user(
        db_session,
        email="client-up@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    csrf = await _login_user(
        client, email="client-up@example.com", password="StrongPassword!123"
    )

    # EICAR test signature must be blocked by AV check
    eicar_resp = await client.post(
        "/api/v1/authorizations",
        headers={"X-CSRF-Token": csrf},
        data={
            "submitted_company": "Acme Corp",
            "submitted_signer": "Jane Doe",
            "submitted_domains": "acme.example.com",
        },
        files={"letter": ("letter.txt", b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE", "text/plain")},
    )
    assert eicar_resp.status_code == 400

    # Unsupported binary magic bytes must be blocked with 415
    bad_resp = await client.post(
        "/api/v1/authorizations",
        headers={"X-CSRF-Token": csrf},
        data={
            "submitted_company": "Acme Corp",
            "submitted_signer": "Jane Doe",
            "submitted_domains": "acme.example.com",
        },
        files={"letter": ("bad.bin", b"\x00\x01\x02\xff\xfe\xfd", "application/octet-stream")},
    )
    assert bad_resp.status_code == 415


async def test_ai_extraction_mismatches_admin_blocked_and_moderator_revoke(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    client_user, _ = await seed_user(
        db_session,
        email="client-flow@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    _, admin_secret = await seed_user(
        db_session,
        email="admin-flow@example.com",
        password="AdminStrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=True,
    )
    _, mod_secret = await seed_user(
        db_session,
        email="mod-flow@example.com",
        password="ModStrongPassword!123",
        role=UserRole.MODERATOR,
        enable_totp=True,
    )

    # 1. Client submits letter where company name mismatches form
    client_csrf = await _login_user(
        client, email="client-flow@example.com", password="StrongPassword!123"
    )
    letter_text = (
        b"Company: Beta Security LLC\n"
        b"Signer: Jane Doe\n"
        b"Authorized Domains: app.example.com\n"
        b"Valid Until: 2027-01-15\n"
    )
    submit_resp = await client.post(
        "/api/v1/authorizations",
        headers={"X-CSRF-Token": client_csrf},
        data={
            "submitted_company": "Acme Corp",
            "submitted_signer": "Jane Doe",
            "submitted_domains": "app.example.com",
            "submitted_paths": "/,/api",
        },
        files={"letter": ("auth.txt", letter_text, "text/plain")},
    )
    assert submit_resp.status_code == 201
    auth_data = submit_resp.json()
    auth_id = auth_data["id"]
    assert auth_data["ai_extracted"]["has_flags"] is True
    assert any(m["field"] == "company" for m in auth_data["ai_extracted"]["mismatches"])

    # Signed letter URL downloads cleanly for owner
    dl_resp = await client.get(auth_data["signed_letter_url"])
    assert dl_resp.status_code == 200
    assert b"Beta Security LLC" in dl_resp.content

    # 2. Admin CANNOT approve letters (must return 403)
    admin_csrf = await _login_user(
        client,
        email="admin-flow@example.com",
        password="AdminStrongPassword!123",
        totp_secret=admin_secret,
    )
    admin_review = await client.post(
        f"/api/v1/moderator/authorizations/{auth_id}/review",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "decision": "approve",
            "reviewer_note": "Admin attempting approval",
            "approved_domains": ["app.example.com"],
            "expires_in_days": 30,
        },
    )
    assert admin_review.status_code == 403

    # 3. Moderator approves letter -> creates ApprovedDomain
    mod_csrf = await _login_user(
        client,
        email="mod-flow@example.com",
        password="ModStrongPassword!123",
        totp_secret=mod_secret,
    )
    queue_resp = await client.get("/api/v1/moderator/queue")
    assert queue_resp.status_code == 200
    assert any(item["id"] == auth_id for item in queue_resp.json())

    approve_resp = await client.post(
        f"/api/v1/moderator/authorizations/{auth_id}/review",
        headers={"X-CSRF-Token": mod_csrf},
        json={
            "decision": "approve",
            "reviewer_note": "Verified company name addendum with client.",
            "approved_domains": ["app.example.com"],
            "allowed_paths": ["/"],
            "allowed_ports": [443],
            "expires_in_days": 30,
        },
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    domain_row = (
        await db_session.execute(
            select(ApprovedDomain).where(ApprovedDomain.domain == "app.example.com")
        )
    ).scalar_one()

    # Seed an active scan to verify domain revocation cancels running scans
    policy = Policy(
        version=1,
        mode=ScanMode.CONTROLLED,
        tool_allowlist={},
        limits={"max_parallel": 2},
        created_by=client_user.id,
        is_active=True,
    )
    db_session.add(policy)
    await db_session.flush()

    scan = Scan(
        client_id=client_user.id,
        approved_domain_id=domain_row.id,
        policy_id=policy.id,
        target_url="https://app.example.com/",
        target_host="app.example.com",
        pinned_ips=["93.184.216.34"],
        level=ScanLevel.NORMAL,
        mode=ScanMode.CONTROLLED,
        status=ScanStatus.RUNNING,
        budget_time_sec=120,
        budget_tokens=4000,
        started_at=datetime.now(UTC) - timedelta(seconds=10),
    )
    db_session.add(scan)
    await db_session.commit()

    revoke_resp = await client.post(
        f"/api/v1/moderator/domains/{domain_row.id}/revoke",
        headers={"X-CSRF-Token": mod_csrf},
        json={"reason": "Client requested emergency scope revocation."},
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["cancelled_scans"] == 1

    await db_session.refresh(scan)
    assert scan.status == ScanStatus.CANCELLED
    assert scan.cancel_requested is True
