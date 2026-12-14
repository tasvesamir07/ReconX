from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OrgCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    slug: Optional[str] = None

class OrgUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)

class OrgResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    status: str
    created_at: datetime
    role: Optional[str] = None

class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    email: str
    display_name: str
    role: str
    status: str
    joined_at: datetime

class InviteRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    role: str = Field("ANALYST", pattern="^(ADMIN|ANALYST|VIEWER)$")
    custom_subject: Optional[str] = Field(None, max_length=200)
    custom_message: Optional[str] = Field(None, max_length=3000)
    resend_reason: Optional[str] = Field(None, max_length=500)

class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    email: str
    role: str
    expires_at: datetime
    created_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    email_sent: bool = False
    invite_url: Optional[str] = None


class InvitationPreviewResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    invited_email: str
    role: str
    status: str
    expires_at: datetime


class AcceptInvitationRequest(BaseModel):
    token: str
