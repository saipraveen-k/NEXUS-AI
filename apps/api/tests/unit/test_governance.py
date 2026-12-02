import asyncio
import time

import pytest
from cryptography.fernet import Fernet

from app.core import crypto
from app.core.config import DEV_CREDENTIALS_KEY
from app.integrations.webhooks import (
    WebhookTargetError,
    ensure_public_target,
    sign,
    validate_url_syntax,
    verify,
)
from app.services.approvals import payload_hash
from tests.conftest import unit_settings


def test_payload_hash_is_canonical_and_tool_bound() -> None:
    a = payload_hash("webhook.send", {"subject": "Hi", "message": "x", "endpoint": "ops"})
    b = payload_hash("webhook.send", {"endpoint": "ops", "message": "x", "subject": "Hi"})
    assert a == b  # key order does not matter
    assert len(a) == 64
    assert payload_hash("webhook.send", {"endpoint": "ops", "message": "y", "subject": "Hi"}) != a
    assert payload_hash("drafts.create", {"endpoint": "ops", "message": "x", "subject": "Hi"}) != a


def test_signature_roundtrip_and_tamper_detection() -> None:
    body = b'{"event":"agent.message"}'
    header = sign("whsec_test", int(time.time()), body)
    assert verify("whsec_test", header, body)
    assert not verify("whsec_other", header, body)
    assert not verify("whsec_test", header, body + b" ")
    stale = sign("whsec_test", int(time.time()) - 3600, body)
    assert not verify("whsec_test", stale, body)  # replay window


@pytest.mark.parametrize(
    ("url", "environment", "ok"),
    [
        ("https://hooks.example.com/x", "production", True),
        ("http://hooks.example.com/x", "production", False),
        ("http://hooks.example.com/x", "development", True),
        ("https://user:pass@hooks.example.com/x", "development", False),
        ("ftp://hooks.example.com/x", "development", False),
    ],
)
def test_url_syntax_rules(url: str, environment: str, ok: bool) -> None:
    settings = unit_settings(
        environment=environment, jwt_secret="a-real-random-secret-value-0123456789abcdef"
    )
    if ok:
        assert validate_url_syntax(url, settings) == url
    else:
        with pytest.raises(WebhookTargetError):
            validate_url_syntax(url, settings)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8080/hook",
        "http://10.0.0.5/hook",
        "http://192.168.1.10/hook",
        "http://169.254.169.254/latest/meta-data",  # cloud metadata endpoint
        "http://[::1]/hook",
        "http://localhost/hook",
    ],
)
def test_ssrf_targets_are_blocked(url: str) -> None:
    settings = unit_settings(allow_private_webhook_targets=False)
    with pytest.raises(WebhookTargetError, match="public"):
        asyncio.run(ensure_public_target(url, settings), loop_factory=asyncio.SelectorEventLoop)


def test_private_targets_allowed_only_when_enabled() -> None:
    settings = unit_settings(allow_private_webhook_targets=True)
    asyncio.run(
        ensure_public_target("http://127.0.0.1:1/hook", settings),
        loop_factory=asyncio.SelectorEventLoop,
    )


def test_credentials_encrypt_decrypt_and_rotate(monkeypatch: pytest.MonkeyPatch) -> None:
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()
    from app.core.config import get_settings

    monkeypatch.setattr(
        "app.core.crypto.get_settings",
        lambda: get_settings().model_copy(
            update={
                "credentials_encryption_key": _secret(old_key),
                "credentials_encryption_keys_old": "",
            }
        ),
    )
    token = crypto.encrypt("whsec_abc")
    assert token != "whsec_abc"
    assert crypto.decrypt(token) == "whsec_abc"

    # Rotate: new key current, old key still accepted for decryption.
    monkeypatch.setattr(
        "app.core.crypto.get_settings",
        lambda: get_settings().model_copy(
            update={
                "credentials_encryption_key": _secret(new_key),
                "credentials_encryption_keys_old": old_key,
            }
        ),
    )
    assert crypto.decrypt(token) == "whsec_abc"
    rotated = crypto.rotate(token)
    assert Fernet(new_key.encode()).decrypt(rotated.encode()) == b"whsec_abc"


def test_missing_key_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(
        "app.core.crypto.get_settings",
        lambda: get_settings().model_copy(update={"credentials_encryption_key": None}),
    )
    with pytest.raises(crypto.CredentialsUnavailableError, match="CREDENTIALS_ENCRYPTION_KEY"):
        crypto.encrypt("x")


def test_production_rejects_dev_key_and_private_targets() -> None:
    real = "a-real-random-secret-value-0123456789abcdef"
    with pytest.raises(ValueError, match="development example key"):
        unit_settings(
            environment="production",
            jwt_secret=real,
            credentials_encryption_key=DEV_CREDENTIALS_KEY,
        )
    with pytest.raises(ValueError, match="PRIVATE_WEBHOOK"):
        unit_settings(environment="production", jwt_secret=real, allow_private_webhook_targets=True)


def _secret(value: str) -> object:
    from pydantic import SecretStr

    return SecretStr(value)
