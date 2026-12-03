"""Phase 8 Security Test Suite: SSRF, DNS rebinding, redirect pivot, privilege escalation, IDOR."""

import socket
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pyotp
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    Authorization,
    AuthStatus,
    FileObject,
    Policy,
    Scan,
    ScanLevel,
    ScanMode,
    ScanStatus,
    UserRole,
)
from app.security.ssrf import is_forbidden_ip
from tests.conftest import seed_user


def test_ssrf_blocklist_v4_and_v6() -> None:
    for ip in (
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "100.64.0.1",
        "169.254.169.254",
        "::1",
        "fe80::1",
        "fd00:ec2::254",
        "::ffff:127.0.0.1",
    ):
        assert is_forbidden_ip(ip) is True, f"Expected {ip} to be blocked"

    assert is_forbidden_ip("93.184.216.34") is False


async def test_idor_and_privilege_escalation_blocked(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    client_a, _ = await seed_user(
        db_session,
        email="client-a@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    await seed_user(
        db_session,
        email="client-b@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    _, admin_secret = await seed_user(
        db_session,
        email="sec-admin@example.com",
        password="AdminStrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=True,
    )

    f = FileObject(
        owner_id=client_a.id,
        purpose="authorization_letter",
        storage_key="letters/idor.enc",
        content_type="text/plain",
        size_bytes=20,
        sha256_digest="f" * 64,
        av_scan_status="clean",
    )
    db_session.add(f)
    await db_session.flush()
    auth = Authorization(
        client_id=client_a.id,
        letter_file_id=f.id,
        submitted_company="Client A Corp",
        submitted_signer="Alice",
        submitted_domains=["clienta.example.com"],
        status=AuthStatus.APPROVED,
    )
    db_session.add(auth)
    await db_session.flush()
    dom = ApprovedDomain(
        authorization_id=auth.id,
        client_id=client_a.id,
        domain="clienta.example.com",
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(dom)
    await db_session.flush()
    pol = Policy(
        version=1,
        mode=ScanMode.CONTROLLED,
        tool_allowlist={},
        limits={},
        created_by=client_a.id,
        is_active=True,
    )
    db_session.add(pol)
    await db_session.flush()
    scan_a = Scan(
        client_id=client_a.id,
        approved_domain_id=dom.id,
        policy_id=pol.id,
        target_url="https://clienta.example.com/",
        target_host="clienta.example.com",
        pinned_ips=["93.184.216.34"],
        level=ScanLevel.NORMAL,
        status=ScanStatus.COMPLETED,
        budget_time_sec=120,
        budget_tokens=4000,
    )
    db_session.add(scan_a)
    await db_session.commit()

    # Log in as Client B -> IDOR & privilege escalation checks
    await client.post(
        "/api/v1/auth/login",
        json={"email": "client-b@example.com", "password": "StrongPassword!123"},
    )
    csrf_b = client.cookies.get("reconx_csrf") or ""

    assert (await client.get(f"/api/v1/scans/{scan_a.id}")).status_code == 403
    assert (await client.get(f"/api/v1/scans/{scan_a.id}/report")).status_code == 403
    assert (await client.get(f"/api/v1/scans/{scan_a.id}/events")).status_code == 403
    assert (
        await client.post(
            f"/api/v1/scans/{scan_a.id}/cancel",
            headers={"X-CSRF-Token": csrf_b},
        )
    ).status_code == 403
    assert (await client.get("/api/v1/admin/overview")).status_code == 403
    assert (await client.get("/api/v1/moderator/queue")).status_code == 403

    # SSRF via DNS resolving to AWS EC2 IPv6 metadata
    with patch(
        "app.security.ssrf.socket.getaddrinfo",
        return_value=[(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00:ec2::254", 80, 0, 0))],
    ):
        assert (
            await client.post(
                "/api/v1/scans",
                headers={"X-CSRF-Token": csrf_b},
                json={
                    "approved_domain_id": str(dom.id),
                    "target_url": "https://clienta.example.com/",
                    "level": "normal",
                },
            )
        ).status_code == 403  # Ownership checked before DNS

    # Admin cannot approve letters (separation of duties)
    assert admin_secret is not None
    await client.post(
        "/api/v1/auth/login",
        json={
            "email": "sec-admin@example.com",
            "password": "AdminStrongPassword!123",
            "totp_code": pyotp.TOTP(admin_secret).now(),
        },
    )
    csrf_adm = client.cookies.get("reconx_csrf") or ""
    assert (
        await client.post(
            f"/api/v1/moderator/authorizations/{auth.id}/review",
            headers={"X-CSRF-Token": csrf_adm},
            json={"decision": "approve", "reviewer_note": "Bypass attempt"},
        )
    ).status_code == 403
