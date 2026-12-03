# Contributing to ReconX

Thank you for contributing to ReconX.

## Development Setup

### Backend (FastAPI + PostgreSQL 16)

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend (Next.js 16 + TypeScript)

```bash
cd frontend
npm ci
npm run dev
```

## Running Checks

```bash
# Backend
cd backend
pytest tests
ruff check .

# Frontend
cd frontend
npx tsc --noEmit
npm run build
```

## Pull Request Guidelines

- Keep changes focused and atomic; commit messages follow Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- Ensure backend `pytest`, `ruff`, frontend `tsc --noEmit`, and `npm run build` pass before requesting review.
- Never commit `.env` files, API keys, or real client authorization documents.
