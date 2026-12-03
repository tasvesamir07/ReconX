"""Append-only SHA-256 hash-chained audit log service."""

import hashlib
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, UserRole
from app.schemas.audit import AuditChainVerifyResponse

GENESIS_HASH = "GENESIS"


def _canonical_ts(dt: datetime) -> str:
    utc_dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return utc_dt.astimezone(UTC).isoformat()


def compute_audit_row_hash(
    *,
    actor_id: uuid.UUID | None,
    actor_role: UserRole | None,
    action: str,
    target_type: str | None,
    target_id: str | None,
    metadata: dict,
    prev_hash: str,
    created_at: datetime,
) -> str:
    """Compute deterministic SHA-256 hash over an audit log entry and its predecessor."""
    payload = {
        "actor_id": str(actor_id) if actor_id else None,
        "actor_role": actor_role.value if actor_role else None,
        "action": action,
        "target_type": target_type,
        "target_id": target_id,
        "metadata": metadata,
        "prev_hash": prev_hash,
        "created_at": _canonical_ts(created_at),
    }
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


async def append_audit_event(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    actor_role: UserRole | None,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    metadata: dict | None = None,
) -> AuditLog:
    """Append an immutable hash-chained record to audit_log."""
    last_row = (
        await db.execute(select(AuditLog).order_by(AuditLog.seq.desc()).limit(1))
    ).scalar_one_or_none()

    prev_hash = last_row.row_hash if last_row is not None else GENESIS_HASH
    created_at = datetime.now(UTC)
    meta = metadata or {}

    row_hash = compute_audit_row_hash(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata=meta,
        prev_hash=prev_hash,
        created_at=created_at,
    )

    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata_json=meta,
        prev_hash=prev_hash,
        row_hash=row_hash,
        created_at=created_at,
    )
    db.add(entry)
    await db.flush()
    return entry


async def verify_audit_chain(db: AsyncSession) -> AuditChainVerifyResponse:
    """Walk the entire audit_log in sequence order and verify every SHA-256 link."""
    rows = (await db.execute(select(AuditLog).order_by(AuditLog.seq.asc()))).scalars().all()

    expected_prev = GENESIS_HASH
    for row in rows:
        if row.prev_hash != expected_prev:
            return AuditChainVerifyResponse(
                valid=False,
                checked_rows=len(rows),
                broken_seq=row.seq,
                reason="prev_hash mismatch",
            )
        recomputed = compute_audit_row_hash(
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            action=row.action,
            target_type=row.target_type,
            target_id=row.target_id,
            metadata=row.metadata_json,
            prev_hash=row.prev_hash,
            created_at=row.created_at,
        )
        if row.row_hash != recomputed:
            return AuditChainVerifyResponse(
                valid=False,
                checked_rows=len(rows),
                broken_seq=row.seq,
                reason="row_hash mismatch",
            )
        expected_prev = row.row_hash

    return AuditChainVerifyResponse(valid=True, checked_rows=len(rows))
