import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.plans import Plan
from app.models.organization import MembershipRole

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

OrgName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class OrganizationCreate(BaseModel):
    name: OrgName
    slug: str | None = None

    @field_validator("slug")
    @classmethod
    def _slug_format(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not (3 <= len(value) <= 63) or not SLUG_PATTERN.fullmatch(value):
            raise ValueError(
                "Slug must be 3-63 characters: lowercase letters, numbers and single hyphens."
            )
        return value


class OrganizationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")  # the plan, for one, is not tenant-editable

    name: OrgName


class OrganizationPolicy(BaseModel):
    """Organization-wide agent action policy."""

    auto_execute_level_1: bool = False
    approval_ttl_hours: int = Field(default=24, ge=1, le=168)
    # Members without two-factor sign-in can't open the organization until they turn it on.
    require_two_factor: bool = False


class OrganizationPolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auto_execute_level_1: bool | None = None
    approval_ttl_hours: int | None = Field(default=None, ge=1, le=168)
    require_two_factor: bool | None = None


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    settings: OrganizationPolicy = Field(default_factory=OrganizationPolicy)
    plan: Plan = Plan.FREE
    created_at: datetime
    updated_at: datetime


class OrganizationWithRole(OrganizationOut):
    role: MembershipRole


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: MembershipRole
    joined_at: datetime
