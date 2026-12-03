"""Pydantic v2 schemas for authorization letters, AI extraction, and Moderator review."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import AuthStatus


class AuthorizationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_id: uuid.UUID
    letter_file_id: uuid.UUID
    submitted_company: str
    submitted_signer: str
    submitted_domains: list[str]
    submitted_paths: list[str]
    ai_extracted: dict | None
    status: AuthStatus
    reviewed_by: uuid.UUID | None
    reviewer_note: str | None
    expires_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    signed_letter_url: str | None = None


class ApprovedDomainPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    authorization_id: uuid.UUID
    client_id: uuid.UUID
    domain: str
    allowed_paths: list[str]
    allowed_ports: list[int]
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime


class ModeratorReviewRequest(BaseModel):
    decision: Literal["approve", "request_info", "reject"]
    reviewer_note: str = Field(min_length=5, max_length=2000)
    approved_domains: list[str] = Field(default_factory=list)
    allowed_paths: list[str] = Field(default_factory=lambda: ["/"])
    allowed_ports: list[int] = Field(default_factory=lambda: [80, 443])
    expires_in_days: int = Field(default=30, ge=1, le=365)


class DomainRevokeRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class DomainRevokeResponse(BaseModel):
    domain_id: uuid.UUID
    domain: str
    revoked_at: datetime
    cancelled_scans: int
