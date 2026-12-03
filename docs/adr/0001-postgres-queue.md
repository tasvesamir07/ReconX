# ADR-0001: PostgreSQL `FOR UPDATE SKIP LOCKED` Job Queue

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

Running scans via FastAPI `BackgroundTasks` inside the API process meant restarts dropped in-flight scans and prevented enforcing `WORKER_MAX_CONCURRENCY` across processes.

## Decision

Use a `scan_jobs` table in PostgreSQL 16 claimed atomically via `SELECT ... FOR UPDATE SKIP LOCKED`, with heartbeats and stale-lease reclamation, rather than introducing Redis + arq as a mandatory infrastructure dependency.

## Consequences

- Zero new infrastructure required for Render free-tier or Docker Compose deployments.
- Horizontal worker scaling works out of the box via `python -m app.worker`.
- `SCAN_EXECUTION_MODE=inline` remains available for local single-process development and tests.
