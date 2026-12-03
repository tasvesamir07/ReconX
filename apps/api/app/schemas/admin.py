"""Pydantic v2 schemas for Admin Console: overview, users, policies, live ops, command logs."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ScanMode, ScanStatus, UserRole


class AdminOverviewResponse(BaseModel):
    total_users: int
    active_scans: int
    queued_scans: int
    active_policy_version: int | None
    active_policy_mode: ScanMode | None
    audit_chain_valid: bool
    audit_rows_checked: int


class AdminUserUpdateRequest(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class PolicyPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version: int
    mode: ScanMode
    tool_allowlist: dict
    limits: dict
    created_by: uuid.UUID
    is_active: bool
    created_at: datetime


class PolicyCreateRequest(BaseModel):
    mode: ScanMode
    tool_allowlist: dict
    limits: dict = Field(default_factory=lambda: {"max_parallel": 3, "max_requests_per_min": 60})


class CommandLogPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scan_id: uuid.UUID
    step_index: int
    tool_name: str
    argv: list[str]
    safety_class: str
    status: str
    gate_denied: str | None
    exit_code: int | None


class LiveOperationScan(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target_url: str
    target_host: str
    level: str
    mode: ScanMode
    status: ScanStatus
    created_at: datetime
