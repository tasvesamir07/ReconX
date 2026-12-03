# Operations Runbook

## Health & Queue Inspection

Query `/api/v1/health`:
- `database.ok` and `database.latency_ms` verify Postgres connectivity.
- `queue.queued`, `queue.running`, and `queue.oldest_queued_seconds` expose backlog depth.

## Stuck Scan Jobs

If a worker crashes mid-scan:
1. The worker reaper (`job_queue.reclaim_stale`) automatically re-queues jobs whose `heartbeat_at` is older than `WORKER_LEASE_SECONDS` (default 60s).
2. After `max_attempts` (3), the job and scan are marked `failed` with `last_error` recorded.

## Emergency Scan Cancellation

1. Call `POST /api/v1/scans/{scan_id}/cancel` (or use the Admin Logs Halt button).
2. `job_queue.request_cancel` marks queued jobs `cancelled` and writes `cancel.flag` for active workers.
