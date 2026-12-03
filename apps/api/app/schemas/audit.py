"""Audit log schemas and hash-chain verification response."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import UserRole


class AuditLogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    actor_id: uuid.UUID | None
    actor_role: UserRole | None
    action: str
    target_type: str | None
    target_id: str | None
    metadata_json: dict
    prev_hash: str
    row_hash: str
    created_at: datetime


class AuditChainVerifyResponse(BaseModel):
    valid: bool
    checked_rows: int
    broken_seq: int | None = None
    reason: str | None = None
