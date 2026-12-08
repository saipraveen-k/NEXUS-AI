import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.organization import MembershipRole


class OrganizationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    require_two_factor: bool = False


class MembershipOut(BaseModel):
    organization: OrganizationSummary
    role: MembershipRole


class UserMe(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    email_verified: bool = False
    mfa_enabled: bool = False
    created_at: datetime
    memberships: list[MembershipOut]
