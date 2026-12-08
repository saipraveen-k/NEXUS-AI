import uuid
from datetime import datetime
from typing import Annotated, Literal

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


class _NewPassword(BaseModel):
    password: str = Field(max_length=PASSWORD_MAX_LENGTH)

    @field_validator("password")
    @classmethod
    def _password_policy(cls, value: str) -> str:
        return validate_password_policy(value)


LinkToken = Annotated[str, StringConstraints(min_length=20, max_length=200)]


class VerifyEmailRequest(BaseModel):
    token: LinkToken


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    _email = field_validator("email", mode="after")(_normalize_email)


class ResetPasswordRequest(_NewPassword):
    token: LinkToken


class ChangePasswordRequest(_NewPassword):
    current_password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class ChangePasswordResponse(BaseModel):
    other_sessions_signed_out: int


class VerificationSent(BaseModel):
    sent: bool


class AuthOptions(BaseModel):
    registration_open: bool
    # smtp: emails are sent; log: development, written to the API log only; off: not sent.
    email_delivery: Literal["smtp", "log", "off"]
    email_verification_required: bool


class AuthResponse(BaseModel):
    """Tokens are delivered only as httpOnly cookies, never in the body."""

    user: UserMe


# --- Two-factor sign-in ---------------------------------------------------------------

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=20)]


class MfaRequired(BaseModel):
    """The password was right; send a code to ``POST /auth/login/mfa`` to finish signing in."""

    mfa_required: Literal[True] = True
    challenge_token: str
    expires_in_seconds: int


class MfaLoginRequest(BaseModel):
    challenge_token: str = Field(min_length=20, max_length=200)
    code: Code


class PasswordConfirmation(BaseModel):
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class MfaSetupResponse(BaseModel):
    """Shown once. ``secret`` is for typing into an app that can't open ``otpauth_uri``."""

    secret: str
    otpauth_uri: str


class MfaCodeRequest(BaseModel):
    code: Code


class MfaManageRequest(PasswordConfirmation):
    code: Code


class RecoveryCodes(BaseModel):
    """Single-use codes for when the phone is unavailable. Shown once; only hashes are kept."""

    recovery_codes: list[str]


class SessionOut(BaseModel):
    """A signed-in device of the caller's. Tokens are never included."""

    id: uuid.UUID
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    current: bool


class SessionsRevoked(BaseModel):
    sessions_signed_out: int
