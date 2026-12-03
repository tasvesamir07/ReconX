"""Tests for scan intake validation, SSRF blocklist, DNS pinning, and scope checks."""

import socket
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApprovedDomain, Authorization, AuthStatus, FileObject, UserRole
from tests.conftest import seed_user


async def test_scan_intake_pins_public_dns_and_blocks_ssrf_or_out_of_scope(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user, _ = await seed_user(
        db_session,
        email="scanner@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )

    f = FileObject(
        owner_id=user.id,
        purpose="authorization_letter",
        storage_key="letters/test.enc",
        content_type="text/plain",
        size_bytes=120,
        sha256_digest="a" * 64,
        av_scan_status="clean",
    )
    db_session.add(f)
    await db_session.flush()

    auth = Authorization(
        client_id=user.id,
        letter_file_id=f.id,
        submitted_company="Acme",
        submitted_signer="Jane",
        submitted_domains=["example.com"],
        status=AuthStatus.APPROVED,
    )
    db_session.add(auth)
    await db_session.flush()

    domain = ApprovedDomain(
        authorization_id=auth.id,
        client_id=user.id,
        domain="example.com",
        allowed_paths=["/"],
        allowed_ports=[443],
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(domain)
    await db_session.commit()

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "scanner@example.com", "password": "StrongPassword!123"},
    )
    assert login_resp.status_code == 200
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None

    # Out-of-scope domain rejected (403)
    bad_scope = await client.post(
        "/api/v1/scans",
        headers={"X-CSRF-Token": csrf},
        json={
            "approved_domain_id": str(domain.id),
            "target_url": "https://other-domain.com/",
            "level": "normal",
        },
    )
    assert bad_scope.status_code == 403

    # DNS resolving to private/metadata IP rejected (400)
    with patch(
        "app.security.ssrf.socket.getaddrinfo",
        return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
    ):
        ssrf_resp = await client.post(
            "/api/v1/scans",
            headers={"X-CSRF-Token": csrf},
            json={
                "approved_domain_id": str(domain.id),
                "target_url": "https://example.com/",
                "level": "normal",
            },
        )
        assert ssrf_resp.status_code == 400

    # Public IP pinned and queued (201)
    with patch(
        "app.security.ssrf.socket.getaddrinfo",
        return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    ):
        ok_resp = await client.post(
            "/api/v1/scans",
            headers={"X-CSRF-Token": csrf},
            json={
                "approved_domain_id": str(domain.id),
                "target_url": "https://example.com/",
                "level": "moderate",
            },
        )
        assert ok_resp.status_code == 201
        data = ok_resp.json()
        assert data["pinned_ips"] == ["93.184.216.34"]
        assert data["status"] == "queued"
        assert data["queue_position"] == 1
