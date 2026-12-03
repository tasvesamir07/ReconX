"""Tests for SSE streaming, event replay, and scan cancellation."""

import socket
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApprovedDomain, Authorization, AuthStatus, FileObject, UserRole
from tests.conftest import seed_user


async def test_scan_events_sse_stream_and_cancel(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user, _ = await seed_user(
        db_session,
        email="sse-user@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    f = FileObject(
        owner_id=user.id,
        purpose="authorization_letter",
        storage_key="letters/sse.enc",
        content_type="text/plain",
        size_bytes=50,
        sha256_digest="b" * 64,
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

    await client.post(
        "/api/v1/auth/login",
        json={"email": "sse-user@example.com", "password": "StrongPassword!123"},
    )
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None

    with patch(
        "app.security.ssrf.socket.getaddrinfo",
        return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    ):
        created = await client.post(
            "/api/v1/scans",
            headers={"X-CSRF-Token": csrf},
            json={
                "approved_domain_id": str(domain.id),
                "target_url": "https://example.com/",
                "level": "normal",
            },
        )
    assert created.status_code == 201
    scan_id = created.json()["id"]

    # Replay JSON events
    events_resp = await client.get(f"/api/v1/scans/{scan_id}/events")
    assert events_resp.status_code == 200
    assert len(events_resp.json()) >= 1
    assert events_resp.json()[0]["event_type"] == "scan.stage"

    # Cancel scan (sets terminal status so SSE stream terminates immediately)
    cancel_resp = await client.post(
        f"/api/v1/scans/{scan_id}/cancel",
        headers={"X-CSRF-Token": csrf},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Stream SSE replay from id 0
    sse_resp = await client.get(f"/api/v1/scans/{scan_id}/stream?since_id=0")
    assert sse_resp.status_code == 200
    assert "text/event-stream" in sse_resp.headers["content-type"]
    assert "event: scan.stage" in sse_resp.text
    assert "event: scan.finished" in sse_resp.text
