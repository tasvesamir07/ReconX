"""Authentication and MFA Pydantic v2 schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import UserRole


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    organization_name: str
    role: UserRole
    totp_enabled: bool
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, min_length=6, max_length=12)


class LoginResponse(BaseModel):
    status: str
    mfa_required: bool = False
    mfa_setup_required: bool = False
    provisioning_uri: str | None = None
    user: UserPublic | None = None


class MfaEnrollVerifyRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    totp_code: str = Field(min_length=6, max_length=12)


class MessageResponse(BaseModel):
    message: str
