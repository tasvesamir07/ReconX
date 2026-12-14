"""Test harness for ReconX.

Environment is configured *before* any app module is imported so that the
application engine, the seeder, and the tests all point at the dedicated test
database instead of the developer database.
"""
import base64
import os
import re

import pytest

# ---------------------------------------------------------------------------
# 1. Resolve the test database URL before importing app modules.
# ---------------------------------------------------------------------------
_TEST_URL_OVERRIDE = os.environ.get("TEST_DATABASE_URL")


def _derive_test_url(base_url: str) -> str:
    """Swap the database name for ``reconx_test``, preserving the driver/params."""
    return re.sub(r"/([^/?]+)(\?.*)?$", r"/reconx_test\2", base_url, count=1)


def _ensure_database(url: str) -> None:
    """Create the test database if it does not exist yet."""
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    db_name = parsed.database
    if not db_name:
        raise RuntimeError(f"TEST_DATABASE_URL has no database name: {url}")

    admin_url = parsed.set(drivername="postgresql", database="postgres")
    dsn = admin_url.render_as_string(hide_password=False)
    try:
        import psycopg

        with psycopg.connect(dsn, autocommit=True) as conn:
            exists = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)
            ).fetchone()
            if not exists:
                conn.execute(f'CREATE DATABASE "{db_name}"')
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "Cannot reach PostgreSQL to prepare the test database.\n"
            f"  URL: {url}\n"
            "  Start PostgreSQL (docker compose up -d db) or set TEST_DATABASE_URL.\n"
            f"  Original error: {exc}"
        ) from exc


# app.config loads .env, so import it only to read the base URL.
from app.config import settings  # noqa: E402

TEST_DATABASE_URL = _TEST_URL_OVERRIDE or _derive_test_url(settings.DATABASE_URL)

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
settings.DATABASE_URL = TEST_DATABASE_URL

# Deterministic, network-free test behaviour.
settings.RATE_LIMIT_ENABLED = False
settings.CSRF_ENABLED = False
settings.SCAN_EXECUTION_BACKEND = "native"
settings.SEED_DEMO_DATA = True  # tests rely on the seeded demo accounts
settings.INTEL_ENABLED = False
settings.EMAIL_PROVIDER = "local"

_ensure_database(TEST_DATABASE_URL)

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    join_transaction_mode="create_savepoint",
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Start every run from a clean, fully migrated test database."""
    import app.models  # noqa: F401  (register every table)
    from app.schema_upgrade import upgrade_schema

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    upgrade_schema(engine)
    yield
    engine.dispose()


@pytest.fixture
def db():
    """Session bound to a transaction that is rolled back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db):
    """FastAPI test client sharing the per-test transaction."""

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# ── Auth fixture ──────────────────────────────────────────────────────────

@pytest.fixture
def admin_session(client, db):
    """Function-scoped login as SUPER_ADMIN.

    The TestClient automatically persists the reconx_session cookie across
    all subsequent requests within the same test process.  Returning None
    (or an empty dict) is sufficient — the client keeps the cookie.
    """
    login_data = {
        "email": "admin@reconx.local",
        "password": "DemoPassword2026!",
    }
    response = client.post("/api/v1/auth/login", json=login_data)
    assert response.status_code == 200, f"Login failed: {response.status_code}"
    # The cookie is now stored in the test client; no return value needed.


# ── End of conftest ──────────────────────────────────────────────────────