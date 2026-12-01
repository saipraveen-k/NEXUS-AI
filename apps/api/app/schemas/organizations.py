import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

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
    name: OrgName


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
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
