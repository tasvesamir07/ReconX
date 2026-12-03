"""Tests for SHA-256 hash-chained audit_log append and tamper detection."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, UserRole
from app.services.audit_service import GENESIS_HASH, append_audit_event, verify_audit_chain
from tests.conftest import seed_user


async def test_audit_hash_chain_valid_and_detects_tampering(db_session: AsyncSession) -> None:
    user, _ = await seed_user(
        db_session,
        email="auditor@reconx.example.com",
        password="StrongPassword!123",
        role=UserRole.ADMIN,
        enable_totp=True,
    )

    e1 = await append_audit_event(
        db_session,
        actor_id=user.id,
        actor_role=user.role,
        action="policy.created",
        target_type="policy",
        target_id="v1",
        metadata={"mode": "controlled"},
    )
    e2 = await append_audit_event(
        db_session,
        actor_id=user.id,
        actor_role=user.role,
        action="invitation.created",
        target_type="invitation",
        target_id="inv-1",
    )
    await db_session.commit()

    assert e1.prev_hash == GENESIS_HASH
    assert e2.prev_hash == e1.row_hash

    ok = await verify_audit_chain(db_session)
    assert ok.valid is True
    assert ok.checked_rows == 2

    # Simulate direct DB tampering on row 1
    row1 = (await db_session.execute(select(AuditLog).where(AuditLog.seq == e1.seq))).scalar_one()
    row1.action = "tampered.action"
    await db_session.commit()

    broken = await verify_audit_chain(db_session)
    assert broken.valid is False
    assert broken.broken_seq == e1.seq
    assert broken.reason == "row_hash mismatch"
