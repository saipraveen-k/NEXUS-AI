import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.organization import MembershipRole


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: MembershipRole = MembershipRole.MEMBER

    @field_validator("email", mode="after")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return value.strip().lower()


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: MembershipRole
    status: Literal["pending", "accepted", "revoked", "expired"]
    invited_by: str | None
    expires_at: datetime
    created_at: datetime


class InvitationCreated(InvitationOut):
    invite_url: str = Field(description="Shown once. Share it with the invitee.")


class InvitationToken(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=200)


class InvitationPreview(BaseModel):
    organization_name: str
    role: MembershipRole
    email: str
    email_matches: bool
    expires_at: datetime


class InvitationAccepted(BaseModel):
    organization_id: uuid.UUID


class RoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MembershipRole
