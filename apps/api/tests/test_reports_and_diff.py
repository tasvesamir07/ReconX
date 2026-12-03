"""Tests for NVD confidence threshold, safety post-filter, report bundle, PDF, and scan diff."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovedDomain,
    Authorization,
    AuthStatus,
    Evidence,
    FileObject,
    Finding,
    Policy,
    SafetyClass,
    Scan,
    ScanLevel,
    ScanMode,
    ScanStatus,
    ScanStep,
    SeverityLevel,
    StepStatus,
    UserRole,
)
from app.services.report_service import assert_no_exploitation_instructions, match_nvd_versions
from tests.conftest import seed_user


def test_nvd_matcher_threshold_and_safety_post_filter() -> None:
    matched = match_nvd_versions(
        [
            {"product": "nginx", "version": "1.18.0", "confidence": 0.92},
            {"product": "express", "version": "4.17.1", "confidence": 0.50},
        ]
    )
    assert matched[0]["nvd_matched"] is True
    assert matched[0]["cves"][0]["cve_id"] == "CVE-2021-23017"
    assert matched[1]["nvd_matched"] is False
    assert matched[1]["cves"] == []

    assert_no_exploitation_instructions("Enable Strict-Transport-Security with max-age=31536000.")
    with pytest.raises(HTTPException) as exc:
        assert_no_exploitation_instructions(
            "Run this step-by-step exploit to open a reverse shell."
        )
    assert exc.value.status_code == 500


async def test_report_bundle_mark_fixed_pdf_and_two_scan_diff(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user, _ = await seed_user(
        db_session,
        email="rep-user@example.com",
        password="StrongPassword!123",
        role=UserRole.CLIENT,
    )
    f = FileObject(
        owner_id=user.id,
        purpose="authorization_letter",
        storage_key="letters/rep.enc",
        content_type="text/plain",
        size_bytes=20,
        sha256_digest="c" * 64,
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
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(domain)
    await db_session.flush()

    policy = Policy(
        version=1,
        mode=ScanMode.CONTROLLED,
        tool_allowlist={},
        limits={},
        created_by=user.id,
        is_active=True,
    )
    db_session.add(policy)
    await db_session.flush()

    scan_a = Scan(
        client_id=user.id,
        approved_domain_id=domain.id,
        policy_id=policy.id,
        target_url="https://example.com/",
        target_host="example.com",
        pinned_ips=["93.184.216.34"],
        level=ScanLevel.NORMAL,
        status=ScanStatus.PARTIAL,
        budget_time_sec=120,
        budget_tokens=4000,
    )
    scan_b = Scan(
        client_id=user.id,
        approved_domain_id=domain.id,
        policy_id=policy.id,
        target_url="https://example.com/",
        target_host="example.com",
        pinned_ips=["93.184.216.34"],
        level=ScanLevel.NORMAL,
        status=ScanStatus.COMPLETED,
        budget_time_sec=120,
        budget_tokens=4000,
    )
    db_session.add_all([scan_a, scan_b])
    await db_session.flush()

    step = ScanStep(
        scan_id=scan_a.id,
        step_index=0,
        tool_name="baseline_probe",
        argv=["baseline_probe"],
        safety_class=SafetyClass.ACTIVE_SAFE,
        rationale="Probe paths",
        expected_signal="Paths",
        status=StepStatus.BLOCKED,
        gate_denied="gate_1_allowlist",
    )
    db_session.add(step)
    await db_session.flush()

    ev = Evidence(
        scan_id=scan_a.id,
        step_id=step.id,
        tool_name="tech_fingerprint",
        summary="Detected nginx 1.18.0",
        structured_data={
            "versions": [{"product": "nginx", "version": "1.18.0", "confidence": 0.9}]
        },
        sha256_digest="d" * 64,
    )
    db_session.add(ev)
    await db_session.flush()

    f_a = Finding(
        scan_id=scan_a.id,
        title="Missing HSTS Header",
        severity=SeverityLevel.MEDIUM,
        confidence=0.95,
        what_we_saw="Strict-Transport-Security absent.",
        why_it_matters="Browsers may allow downgrade.",
        how_to_fix={"nginx": "add_header Strict-Transport-Security max-age=31536000;"},
        evidence_ids=[str(ev.id)],
    )
    f_b = Finding(
        scan_id=scan_b.id,
        title="Cookie Missing SameSite",
        severity=SeverityLevel.LOW,
        confidence=0.9,
        what_we_saw="Session cookie lacked SameSite.",
        why_it_matters="Increases CSRF exposure.",
        how_to_fix={"express": "cookie: { sameSite: 'strict' }"},
        evidence_ids=[],
    )
    db_session.add_all([f_a, f_b])
    await db_session.commit()

    await client.post(
        "/api/v1/auth/login",
        json={"email": "rep-user@example.com", "password": "StrongPassword!123"},
    )
    csrf = client.cookies.get("reconx_csrf")
    assert csrf is not None

    rep_resp = await client.get(f"/api/v1/scans/{scan_a.id}/report")
    assert rep_resp.status_code == 200
    rep = rep_resp.json()
    assert rep["completeness"] == "partial"
    assert rep["detected_versions"][0]["nvd_matched"] is True
    assert rep["scan_trace"][0]["gate_denied"] == "gate_1_allowlist"

    # Toggle fixed
    fix_resp = await client.patch(
        f"/api/v1/findings/{f_a.id}/fixed",
        headers={"X-CSRF-Token": csrf},
    )
    assert fix_resp.status_code == 200
    assert fix_resp.json()["is_fixed"] is True

    # PDF export
    pdf_resp = await client.get(f"/api/v1/scans/{scan_a.id}/report/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-1.4")

    # Two-scan diff
    diff_resp = await client.get(f"/api/v1/scans/diff?scan_a={scan_a.id}&scan_b={scan_b.id}")
    assert diff_resp.status_code == 200
    diff = diff_resp.json()
    assert diff["new_findings"][0]["title"] == "Cookie Missing SameSite"
    assert diff["resolved_findings"][0]["title"] == "Missing HSTS Header"
