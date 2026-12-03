"""Pytest fixtures for ReconX Phase 1 API tests."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import Base, User, UserRole
from app.db.session import get_db_session
from app.main import create_app
from app.security.passwords import hash_password
from app.security.rate_limit import rate_limiter
from app.security.totp import encrypt_totp_secret, generate_totp_secret

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:")


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(TEST_DB_URL, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    rate_limiter.reset()
    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def seed_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    role: UserRole,
    full_name: str = "Test User",
    organization_name: str = "ReconX Lab",
    enable_totp: bool = False,
) -> tuple[User, str | None]:
    """Create a user directly in the test DB and return (User, raw_totp_secret)."""
    raw_secret: str | None = None
    encrypted_secret: str | None = None
    if enable_totp:
        raw_secret = generate_totp_secret()
        encrypted_secret = encrypt_totp_secret(raw_secret)

    user = User(
        email=email,
        full_name=full_name,
        organization_name=organization_name,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        totp_enabled=enable_totp,
        totp_secret_encrypted=encrypted_secret,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user, raw_secret
