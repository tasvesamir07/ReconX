# Deployment Guide

## Docker Compose (Recommended)

`docker-compose.yml` provisions three services:
- `db`: PostgreSQL 16 with healthchecks.
- `backend`: FastAPI API (`SCAN_EXECUTION_MODE=worker`).
- `worker`: Standalone `python -m app.worker` (`WORKER_MAX_CONCURRENCY=3`).
- `frontend`: Next.js 16 UI on port 3000.

## Database Migrations (Alembic)

```bash
cd backend
alembic upgrade head
```

## Render Blueprint (`render.yaml`)

- Free-tier single-service deployments use `SCAN_EXECUTION_MODE=inline`.
- Multi-service deployments with a background worker set `SCAN_EXECUTION_MODE=worker` on the API and run `python -m app.worker` on the worker service.
- Ensure `APP_SECRET_KEY` (32+ chars), `SEED_DEMO_DATA=false`, and `SESSION_COOKIE_SECURE=true` are set in production.
