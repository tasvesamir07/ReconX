"""Pydantic v2 schemas for scan submission, intake validation, and queue status."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ScanLevel, ScanMode, ScanStatus


class ScanCreateRequest(BaseModel):
    approved_domain_id: uuid.UUID
    target_url: str = Field(min_length=8, max_length=2048)
    level: ScanLevel = ScanLevel.NORMAL


class ScanPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_id: uuid.UUID
    approved_domain_id: uuid.UUID
    policy_id: uuid.UUID
    target_url: str
    target_host: str
    pinned_ips: list[str]
    level: ScanLevel
    mode: ScanMode
    status: ScanStatus
    cancel_requested: bool
    budget_time_sec: int
    budget_tokens: int
    tokens_used: int
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    queue_position: int | None = None


class ScanEventPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scan_id: uuid.UUID
    event_type: str
    payload: dict
    created_at: datetime
