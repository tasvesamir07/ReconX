"""Tests for Admin console: overview, user management, versioned policies, ops force-stop."""

from datetime import UTC, datetime, timedelta

import pyotp
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    Authorization,
    AuthStatus,
    FileObject,
    Policy,
    SafetyClass,
    Scan,
    ScanLevel,
    ScanMode,
    ScanStatus,
    ScanStep,
    StepStatus,
    UserRole,
)
from tests.conftest import seed_user


async def test_admin_console_policies_rollback_ops_and_logs(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    _, admin_secret = await seed_user(
        db_session,
        email="root-admin@example.com",
        password="AdminStrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=True,
    )
    target_user, _ = await seed_user(
        db_session,
        email="member@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )

    assert admin_secret is not None
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "root-admin@example.com",
            "password": "AdminStrongPassword!123",
            "totp_code": pyotp.TOTP(admin_secret).now(),
        },
    )
    assert login_resp.status_code == 200
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None

    # Publish policy v1 (controlled) then v2 (unrestricted), then rollback to v1
    p1 = await client.post(
        "/api/v1/admin/policies",
        headers={"X-CSRF-Token": csrf},
        json={
            "mode": "controlled",
            "tool_allowlist": {"tls_inspector": {"levels": ["normal"], "safety_class": "passive"}},
            "limits": {"max_parallel": 3, "max_requests_per_min": 60},
        },
    )
    assert p1.status_code == 201
    assert p1.json()["version"] == 1

    p2 = await client.post(
        "/api/v1/admin/policies",
        headers={"X-CSRF-Token": csrf},
        json={
            "mode": "unrestricted",
            "tool_allowlist": {},
            "limits": {"max_parallel": 5, "max_requests_per_min": 120},
        },
    )
    assert p2.status_code == 201
    assert p2.json()["version"] == 2
    assert p2.json()["mode"] == "unrestricted"

    rb = await client.post(
        "/api/v1/admin/policies/1/rollback",
        headers={"X-CSRF-Token": csrf},
    )
    assert rb.status_code == 200
    assert rb.json()["version"] == 1
    assert rb.json()["is_active"] is True

    # Update user role
    u_upd = await client.patch(
        f"/api/v1/admin/users/{target_user.id}",
        headers={"X-CSRF-Token": csrf},
        json={"role": "developer", "is_active": True},
    )
    assert u_upd.status_code == 200
    assert u_upd.json()["role"] == "developer"

    # Seed running scan & step for force-stop and command logs
    f = FileObject(
        owner_id=target_user.id,
        purpose="authorization_letter",
        storage_key="letters/adm.enc",
        content_type="text/plain",
        size_bytes=12,
        sha256_digest="e" * 64,
        av_scan_status="clean",
    )
    db_session.add(f)
    await db_session.flush()
    auth = Authorization(
        client_id=target_user.id,
        letter_file_id=f.id,
        submitted_company="Acme",
        submitted_signer="Jane",
        submitted_domains=["example.com"],
        status=AuthStatus.APPROVED,
    )
    db_session.add(auth)
    await db_session.flush()
    dom = ApprovedDomain(
        authorization_id=auth.id,
        client_id=target_user.id,
        domain="example.com",
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(dom)
    await db_session.flush()

    pol_id = rb.json()["id"]
    scan = Scan(
        client_id=target_user.id,
        approved_domain_id=dom.id,
        policy_id=Policy.__table__.c.id.type.python_type(pol_id),
        target_url="https://example.com/",
        target_host="example.com",
        pinned_ips=["93.184.216.34"],
        level=ScanLevel.NORMAL,
        mode=ScanMode.CONTROLLED,
        status=ScanStatus.RUNNING,
        budget_time_sec=120,
        budget_tokens=4000,
    )
    db_session.add(scan)
    await db_session.flush()

    step = ScanStep(
        scan_id=scan.id,
        step_index=0,
        tool_name="tls_inspector",
        argv=["/opt/reconx/bin/tls_inspector", "--url=https://example.com/"],
        safety_class=SafetyClass.PASSIVE,
        rationale="Inspect TLS",
        expected_signal="TLS 1.3",
        status=StepStatus.SUCCEEDED,
    )
    db_session.add(step)
    await db_session.commit()

    ops = await client.get("/api/v1/admin/operations")
    assert ops.status_code == 200
    assert len(ops.json()) == 1

    stop = await client.post(
        f"/api/v1/admin/operations/scans/{scan.id}/force-stop",
        headers={"X-CSRF-Token": csrf},
    )
    assert stop.status_code == 200
    assert stop.json()["status"] == "cancelled"

    logs = await client.get("/api/v1/admin/command-logs")
    assert logs.status_code == 200
    assert logs.json()[0]["tool_name"] == "tls_inspector"

    ov = await client.get("/api/v1/admin/overview")
    assert ov.status_code == 200
    assert ov.json()["audit_chain_valid"] is True
    assert ov.json()["active_policy_version"] == 1
