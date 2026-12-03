# ReconX — Authorized Autonomous Web Security Assessment Platform

ReconX is an enterprise-grade, policy-enforced web security assessment platform. Every scan is gated by signed domain authorization records, moderator approval, deterministic SSRF blocklists, and non-destructive check plans backed by cryptographic SHA-256 evidence digests.

---

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js 16<br/>proxy /api/v1]
  N --> A[FastAPI API]
  A --> P[(PostgreSQL 16)]
  A -- enqueue --> J[(scan_jobs)]
  W[Worker process] -- claim SKIP LOCKED --> J
  W --> E[Scan engine subprocess]
  E --> P
  W --> P
  E --> X[NVD / OSV / KEV / EPSS]
  A --> G[Groq / Gemini<br/>summary only]
```

- **Frontend:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS (dark-only Northline palette `#0B0B0C` + `#C6F432`).
- **Backend API:** FastAPI + SQLAlchemy 2 + PostgreSQL 16 + Alembic.
- **Worker:** Standalone `python -m app.worker` claiming jobs via `FOR UPDATE SKIP LOCKED` with heartbeats and stale-lease reclamation (or `SCAN_EXECUTION_MODE=inline` for single-process local dev).
- **Deterministic Scan Engine:** Stdlib-only engine under `backend/app/workers/engine/` enriched with NVD, OSV, CISA KEV, FIRST EPSS, and optional Nuclei verification.

---

## Quickstart (Docker Compose)

```bash
docker compose up -d --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- Health & Queue Depth: `http://localhost:8000/api/v1/health`

## Quickstart (Local Development)

### 1. Backend

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Optional standalone worker (when `SCAN_EXECUTION_MODE=worker`):

```bash
python -m app.worker
```

### 2. Frontend

```bash
cd frontend
npm ci
npm run dev
```

---

## Seeded Demo Accounts (Development Only)

When `SEED_DEMO_DATA=true` (blocked in production):

| Role | Email | Password |
| --- | --- | --- |
| Security Analyst | `analyst@reconx.local` | `DemoPassword2026!` |
| Compliance Moderator | `moderator@reconx.local` | `DemoPassword2026!` |
| Platform Super Admin | `admin@reconx.local` | `DemoPassword2026!` |

---

## Testing & Verification

```bash
# Backend lint + tests + coverage
cd backend
ruff check .
pytest tests --cov=app --cov-report=term-missing

# Frontend typecheck + unit/component tests + build
cd frontend
npx tsc --noEmit
npm run test
npm run build
```

---

## Documentation

- [Architecture](docs/architecture.md)
- [Security Model](docs/security-model.md)
- [Deployment Guide](docs/deployment.md)
- [Operations Runbook](docs/operations.md)
- [Testing Guide](docs/testing.md)
- [Platform Status & Scorecard](docs/status.md)
- [ADR-0001: PostgreSQL SKIP LOCKED Job Queue](docs/adr/0001-postgres-queue.md)
