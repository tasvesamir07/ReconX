# Testing Guide

## Backend (pytest + ruff)

```bash
cd backend
ruff check .
pytest tests --cov=app --cov-report=term-missing
```

`backend/tests/conftest.py` automatically isolates all tests into the `reconx_test` database and disables rate limiting and CSRF for deterministic execution.

## Frontend (Vitest + RTL + TypeScript)

```bash
cd frontend
npx tsc --noEmit
npm run test
npm run build
```

## End-to-End & Accessibility (Playwright + axe-core)

```bash
cd frontend
npx playwright install --with-deps chromium
npm run test:e2e
```

## Load Testing (k6)

```bash
k6 run tests/load/read.js
```
