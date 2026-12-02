"""Symmetric encryption for stored credentials (webhook secrets, integration tokens).

Fernet (AES-128-CBC + HMAC-SHA256) with a key from CREDENTIALS_ENCRYPTION_KEY.
Rotation: set CREDENTIALS_ENCRYPTION_KEYS_OLD to a comma-separated list of
previous keys; decryption tries the current key first, encryption always uses it
(MultiFernet). Re-encrypt rows with ``rotate()`` to retire an old key.
"""

from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings
from app.core.errors import AppError


class CredentialsUnavailableError(AppError):
    status_code = 503
    code = "credentials_unavailable"


@lru_cache(maxsize=4)
def _cipher(current: str, old: str) -> MultiFernet:
    keys = [current, *[k.strip() for k in old.split(",") if k.strip()]]
    return MultiFernet([Fernet(k.encode()) for k in keys])


def _get_cipher() -> MultiFernet:
    settings = get_settings()
    if settings.credentials_encryption_key is None:
        raise CredentialsUnavailableError(
            "Credential storage is not configured. "
            "Set CREDENTIALS_ENCRYPTION_KEY on the API server."
        )
    return _cipher(
        settings.credentials_encryption_key.get_secret_value(),
        settings.credentials_encryption_keys_old,
    )


def encrypt(plaintext: str) -> str:
    return _get_cipher().encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _get_cipher().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise CredentialsUnavailableError(
            "A stored credential could not be decrypted (wrong or rotated key)."
        ) from exc


def rotate(token: str) -> str:
    """Re-encrypt with the current key."""
    return _get_cipher().rotate(token.encode()).decode()
