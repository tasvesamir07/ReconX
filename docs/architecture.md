# ReconX Architecture

## Overview

ReconX separates interactive API serving from scan execution using a durable PostgreSQL job queue (`scan_jobs`) and a standalone worker process (`app.worker`).

## Components

1. **Next.js 16 Frontend (`frontend/`)**
   - App Router with route-level `error.tsx`, `global-error.tsx`, `not-found.tsx`, and `loading.tsx` boundaries.
   - Communicates with the backend via `/api/v1` with cookie-based sessions (`reconx_session`) and CSRF double-submit header (`X-CSRF-Token`).

2. **FastAPI Control Plane (`backend/app/main.py`, `backend/app/api/v1/`)**
   - Enforces Separation of Duties (Analysts execute; Moderators approve scopes; Super Admins oversee logs/health/users).
   - Appends `X-Request-ID` to every response and enforces security headers (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`).
   - Uses SQL `GROUP BY` aggregates for dashboard metrics and bounded `limit`/`offset` queries on list endpoints.

3. **Durable Job Queue (`backend/app/models/job.py`, `backend/app/services/job_queue.py`)**
   - `enqueue(scan_id)` inserts a `ScanJob` in the same transaction as `Scan` creation when `SCAN_EXECUTION_MODE=worker`.
   - `claim(worker_id)` atomically claims queued rows via `FOR UPDATE SKIP LOCKED`.
   - `heartbeat(job_id, worker_id)` extends leases; `reclaim_stale()` recovers jobs if a worker crashes mid-scan.

4. **Standalone Worker (`backend/app/worker.py`)**
   - Polls `scan_jobs` with `asyncio.Semaphore(WORKER_MAX_CONCURRENCY)`.
   - Dispatches `execute_scan_job` -> `KaliWorkerOrchestrator` -> `SecureWorkerRunner` -> `backend/app/workers/engine/`.
