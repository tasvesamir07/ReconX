"""Invitation schemas for invite-only registration."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import UserRole


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.CLIENT
    organization_name: str = Field(min_length=2, max_length=200)
    expires_in_hours: int | None = Field(default=None, ge=1, le=336)


class InvitationCreatedResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: UserRole
    organization_name: str
    expires_at: datetime
    invite_token: str


class InvitationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: UserRole
    organization_name: str
    expires_at: datetime
    accepted_at: datetime | None
    created_at: datetime


class InvitationValidateResponse(BaseModel):
    valid: bool
    email: EmailStr
    role: UserRole
    organization_name: str
    expires_at: datetime


class RegisterWithInviteRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=256)
