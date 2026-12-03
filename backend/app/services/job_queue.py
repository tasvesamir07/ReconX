"""PostgreSQL-backed durable scan job queue using FOR UPDATE SKIP LOCKED."""
import uuid
from datetime import timedelta
from typing import Dict, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.job import ScanJob
from app.models.scan import Scan


def enqueue(db: Session, scan_id: uuid.UUID, max_attempts: int = 3, commit: bool = False) -> ScanJob:
    """Create or return an existing ScanJob for ``scan_id``."""
    existing = db.query(ScanJob).filter(ScanJob.scan_id == scan_id).first()
    if existing is not None:
        return existing

    job = ScanJob(
        scan_id=scan_id,
        status="queued",
        attempts=0,
        max_attempts=max_attempts,
        available_at=utc_now(),
    )
    db.add(job)
    if commit:
        db.commit()
        db.refresh(job)
    else:
        db.flush()
    return job


def claim(db: Session, worker_id: str, lease_seconds: int = 60) -> Optional[ScanJob]:
    """Atomically claim the next available queued job via FOR UPDATE SKIP LOCKED."""
    now = utc_now()
    job = (
        db.query(ScanJob)
        .filter(ScanJob.status == "queued", ScanJob.available_at <= now)
        .order_by(ScanJob.available_at.asc(), ScanJob.created_at.asc())
        .with_for_update(skip_locked=True)
        .first()
    )
    if job is None:
        return None

    job.status = "running"
    job.attempts += 1
    job.locked_at = now
    job.locked_by = worker_id
    job.heartbeat_at = now
    job.updated_at = now
    db.commit()
    db.refresh(job)
    return job


def heartbeat(db: Session, job_id: uuid.UUID, worker_id: str) -> bool:
    """Extend the lease for a running job owned by ``worker_id``."""
    now = utc_now()
    updated = (
        db.query(ScanJob)
        .filter(
            ScanJob.id == job_id,
            ScanJob.status == "running",
            ScanJob.locked_by == worker_id,
        )
        .update({"heartbeat_at": now, "updated_at": now}, synchronize_session=False)
    )
    db.commit()
    return updated > 0


def complete(db: Session, job_id: uuid.UUID, worker_id: str) -> None:
    """Mark a claimed job as completed."""
    now = utc_now()
    (
        db.query(ScanJob)
        .filter(ScanJob.id == job_id, ScanJob.locked_by == worker_id)
        .update(
            {
                "status": "completed",
                "locked_at": None,
                "heartbeat_at": now,
                "updated_at": now,
            },
            synchronize_session=False,
        )
    )
    db.commit()


def fail(db: Session, job_id: uuid.UUID, worker_id: str, error: str) -> None:
    """Mark a job failed, or re-queue with backoff if attempts remain."""
    now = utc_now()
    job = db.query(ScanJob).filter(ScanJob.id == job_id, ScanJob.locked_by == worker_id).first()
    if job is None:
        return

    job.last_error = (error or "")[:2000]
    job.locked_at = None
    job.locked_by = None
    job.heartbeat_at = None
    job.updated_at = now

    if job.attempts < job.max_attempts:
        backoff_seconds = min(30, 2 ** job.attempts)
        job.status = "queued"
        job.available_at = now + timedelta(seconds=backoff_seconds)
    else:
        job.status = "failed"
    db.commit()


def reclaim_stale(db: Session, lease_seconds: int = 60) -> int:
    """Re-queue or fail jobs whose worker heartbeat expired."""
    now = utc_now()
    cutoff = now - timedelta(seconds=lease_seconds)
    stale_jobs = (
        db.query(ScanJob)
        .filter(
            ScanJob.status == "running",
            func.coalesce(ScanJob.heartbeat_at, ScanJob.locked_at) < cutoff,
        )
        .with_for_update(skip_locked=True)
        .all()
    )
    reclaimed = 0
    for job in stale_jobs:
        job.locked_at = None
        job.locked_by = None
        job.heartbeat_at = None
        job.updated_at = now
        if job.attempts < job.max_attempts:
            job.status = "queued"
            job.available_at = now
            job.last_error = "Reclaimed after worker lease expired"
        else:
            job.status = "failed"
            job.last_error = "Exceeded max attempts after worker lease expired"
            scan = db.query(Scan).filter(Scan.id == job.scan_id).first()
            if scan and scan.status not in ("completed", "failed", "cancelled"):
                scan.status = "failed"
                scan.finished_at = now
        reclaimed += 1
    if reclaimed:
        db.commit()
    return reclaimed


def request_cancel(db: Session, scan_id: uuid.UUID) -> None:
    """Mark any queued job for ``scan_id`` as cancelled."""
    now = utc_now()
    (
        db.query(ScanJob)
        .filter(ScanJob.scan_id == scan_id, ScanJob.status == "queued")
        .update({"status": "cancelled", "updated_at": now}, synchronize_session=False)
    )
    db.commit()


def queue_depth(db: Session) -> Dict[str, Optional[float]]:
    """Return current queued/running counts and oldest queued age in seconds."""
    queued_count = db.query(func.count(ScanJob.id)).filter(ScanJob.status == "queued").scalar() or 0
    running_count = db.query(func.count(ScanJob.id)).filter(ScanJob.status == "running").scalar() or 0
    oldest_queued = (
        db.query(func.min(ScanJob.available_at)).filter(ScanJob.status == "queued").scalar()
    )
    oldest_age_seconds: Optional[float] = None
    if oldest_queued is not None:
        oldest_age_seconds = max(0.0, (utc_now() - oldest_queued).total_seconds())
    return {
        "queued": int(queued_count),
        "running": int(running_count),
        "oldest_queued_seconds": oldest_age_seconds,
    }
