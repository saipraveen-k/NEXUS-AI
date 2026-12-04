"""Password hashing, access tokens and refresh-token primitives.

- Passwords: argon2id (argon2-cffi defaults: t=3, m=64 MiB, p=4).
- Access tokens: short-lived HS256 JWTs bound to a server-side session (``sid``),
  so revoking the session invalidates the token immediately. The header's ``kid`` is a
  fingerprint of the signing secret, so the secret can be rotated: new tokens use the current
  secret while tokens signed with a listed previous secret stay valid until they expire.
- Refresh tokens: 384-bit random opaque strings; only their SHA-256 is stored.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

PASSWORD_MIN_LENGTH = 12
# argon2 cost is independent of length, but an upper bound avoids abuse via huge payloads.
PASSWORD_MAX_LENGTH = 128

ACCESS_TOKEN_TYPE = "access"  # noqa: S105 - token type claim, not a secret
ACCESS_TOKEN_AUDIENCE = "nexus-api"  # noqa: S105 - audience claim
JWT_ALGORITHM = "HS256"

_hasher = PasswordHasher()


class InvalidTokenError(Exception):
    """Raised for any access token that must not be trusted."""


def validate_password_policy(password: str) -> str:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_LENGTH} characters.")
    if not password.strip():
        raise ValueError("Password cannot be blank.")
    return password


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(16))


def burn_password_check(password: str) -> None:
    """Spend the same time as a real verification when the account does not exist."""
    verify_password(_dummy_hash(), password)


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    expires_at: datetime


def key_id(secret: str) -> str:
    """A public fingerprint of a signing secret (not reversible to the secret)."""
    return hashlib.sha256(b"nexus-jwt-kid:" + secret.encode()).hexdigest()[:16]


def create_access_token(
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    secret: str,
    issuer: str,
    ttl_seconds: int,
    now: datetime | None = None,
) -> str:
    issued_at = now or datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "typ": ACCESS_TOKEN_TYPE,
        "iss": issuer,
        "aud": ACCESS_TOKEN_AUDIENCE,
        "iat": issued_at,
        "exp": issued_at + timedelta(seconds=ttl_seconds),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM, headers={"kid": key_id(secret)})


def _verification_secret(token: str, secret: str, previous: tuple[str, ...]) -> str:
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(type(exc).__name__) from exc
    if kid is None:
        return secret  # issued before key IDs; only the current secret applies
    for candidate in (secret, *previous):
        if isinstance(kid, str) and secrets.compare_digest(kid, key_id(candidate)):
            return candidate
    raise InvalidTokenError("unknown signing key")


def decode_access_token(
    token: str, *, secret: str, issuer: str, previous_secrets: tuple[str, ...] = ()
) -> AccessTokenClaims:
    verify_with = _verification_secret(token, secret, previous_secrets)
    try:
        payload = jwt.decode(
            token,
            verify_with,
            algorithms=[JWT_ALGORITHM],  # explicit allowlist: rejects "none" and alg confusion
            audience=ACCESS_TOKEN_AUDIENCE,
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "sid", "typ", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(type(exc).__name__) from exc

    if payload.get("typ") != ACCESS_TOKEN_TYPE:
        raise InvalidTokenError("wrong token type")
    try:
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except ValueError as exc:
        raise InvalidTokenError("malformed subject") from exc
    return AccessTokenClaims(
        user_id=user_id,
        session_id=session_id,
        expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
    )


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
