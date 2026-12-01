from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from app.core.security import PASSWORD_MAX_LENGTH, validate_password_policy
from app.schemas.users import UserMe

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _normalize_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=PASSWORD_MAX_LENGTH)
    full_name: FullName

    _email = field_validator("email", mode="after")(_normalize_email)

    @field_validator("password")
    @classmethod
    def _password_policy(cls, value: str) -> str:
        return validate_password_policy(value)


class LoginRequest(BaseModel):
    email: EmailStr
    # No policy check on login: never reveal password rules for existing accounts.
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)

    _email = field_validator("email", mode="after")(_normalize_email)


class AuthResponse(BaseModel):
    """Tokens are delivered only as httpOnly cookies, never in the body."""

    user: UserMe
