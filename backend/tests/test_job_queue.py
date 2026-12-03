"""Tests for durable PostgreSQL scan_jobs queue and worker lifecycle."""
import uuid
from datetime import timedelta

from app.models.base import utc_now
from app.models.job import ScanJob
from app.models.scan import Scan
from app.services import job_queue
from tests.test_scans import create_verified_user


def _seed_scan(client, db, email="queue_analyst@sec.com"):
    cookie = create_verified_user(client, email, "Password123!", "Queue Analyst")
    mod_cookie = create_verified_user(client, f"mod_{email}", "Password123!", "Queue Mod")

    from app.models.user import User

    mod_user = db.query(User).filter(User.email == f"mod_{email}").first()
    mod_user.platform_role = "MODERATOR"
    db.commit()

    now = utc_now()
    authz = client.post(
        "/api/v1/authorizations",
        json={
            "company_name": "Queue Test Corp",
            "employee_name": "Queue Analyst",
            "contact_email": email,
            "requested_domains": ["example.com"],
            "allow_subdomains": False,
            "requested_start_at": now.isoformat(),
            "requested_expiry_at": (now + timedelta(days=30)).isoformat(),
        },
        cookies={"reconx_session": cookie},
    )
    assert authz.status_code == 201
    authz_id = authz.json()["id"]

    client.post(
        f"/api/v1/moderation/authorizations/{authz_id}/decision",
        json={
            "decision": "approved",
            "reason": "Queue test approval",
            "approved_domains": ["example.com"],
        },
        cookies={"reconx_session": mod_cookie},
    )

    assets = client.get("/api/v1/assets", cookies={"reconx_session": cookie}).json()
    asset_id = [a["id"] for a in assets if a.get("authorization_request_id") == authz_id][0]
    return cookie, uuid.UUID(asset_id)


def test_job_queue_enqueue_claim_heartbeat_complete(client, db):
    cookie, asset_id = _seed_scan(client, db, "q1@sec.com")
    scan_res = client.post(
        "/api/v1/scans",
        json={"approved_asset_id": str(asset_id), "target_url": "https://example.com", "preset": "normal"},
        cookies={"reconx_session": cookie},
    )
    assert scan_res.status_code == 201
    scan_id = uuid.UUID(scan_res.json()["id"])

    job = job_queue.enqueue(db, scan_id, commit=True)
    assert job.status == "queued"

    # Second enqueue is idempotent
    job_again = job_queue.enqueue(db, scan_id, commit=True)
    assert job_again.id == job.id

    claimed = job_queue.claim(db, "worker-a")
    assert claimed is not None
    assert claimed.id == job.id
    assert claimed.status == "running"
    assert claimed.attempts == 1
    assert claimed.locked_by == "worker-a"

    # Second worker cannot claim an already-running job
    assert job_queue.claim(db, "worker-b") is None

    assert job_queue.heartbeat(db, job.id, "worker-a") is True
    assert job_queue.heartbeat(db, job.id, "worker-b") is False

    job_queue.complete(db, job.id, "worker-a")
    db.refresh(job)
    assert job.status == "completed"


def test_job_queue_reclaims_stale_job_after_worker_crash(client, db):
    cookie, asset_id = _seed_scan(client, db, "q2@sec.com")
    scan_res = client.post(
        "/api/v1/scans",
        json={"approved_asset_id": str(asset_id), "target_url": "https://example.com", "preset": "normal"},
        cookies={"reconx_session": cookie},
    )
    scan_id = uuid.UUID(scan_res.json()["id"])

    job = job_queue.enqueue(db, scan_id, commit=True)
    claimed = job_queue.claim(db, "crashed-worker")
    assert claimed is not None

    # Simulate stale heartbeat 5 minutes in the past
    claimed.heartbeat_at = utc_now() - timedelta(minutes=5)
    db.commit()

    reclaimed = job_queue.reclaim_stale(db, lease_seconds=60)
    assert reclaimed == 1

    reclaimed_job = db.query(ScanJob).filter(ScanJob.id == job.id).first()
    assert reclaimed_job.status == "queued"
    assert reclaimed_job.locked_by is None

    # New worker can now claim and complete it
    reclaimed_claim = job_queue.claim(db, "healthy-worker")
    assert reclaimed_claim is not None
    assert reclaimed_claim.attempts == 2


def test_worker_mode_enqueues_without_inline_background_task(client, db, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "SCAN_EXECUTION_MODE", "worker")
    cookie, asset_id = _seed_scan(client, db, "q3@sec.com")

    scan_res = client.post(
        "/api/v1/scans",
        json={"approved_asset_id": str(asset_id), "target_url": "https://example.com", "preset": "normal"},
        cookies={"reconx_session": cookie},
    )
    assert scan_res.status_code == 201
    scan_id = uuid.UUID(scan_res.json()["id"])

    job = db.query(ScanJob).filter(ScanJob.scan_id == scan_id).first()
    assert job is not None
    assert job.status == "queued"

    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    assert scan.status == "queued"

    depth = job_queue.queue_depth(db)
    assert depth["queued"] >= 1
