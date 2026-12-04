"""Production hardening: signing-key rotation, re-encrypting stored credentials, security
headers and the API-wide rate limit."""

import asyncio
import uuid
from typing import Any

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from app.cli import rotate_credentials
from app.core import crypto
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import create_engine, create_session_factory
from tests.integration.helpers import DEFAULT_PASSWORD, create_org, register

pytestmark = pytest.mark.integration

ME = "/api/v1/users/me"
NEW_SECRET = "a-brand-new-production-signing-secret-0123456789"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_jwt_secret_rotation_keeps_current_sessions_until_removed(
    make_api: Any, api_settings: Settings
) -> None:
    api = make_api()
    register(api, "ada@example.com")
    old_token = api.cookies.get("nexus_access")
    assert old_token

    # New secret, old one listed as previous: existing tokens still work, new ones use the new key.
    rotated = make_api(
        jwt_secret=SecretStr(NEW_SECRET), jwt_previous_secrets=api_settings.jwt_secret
    )
    assert rotated.get(ME, headers=_bearer(old_token)).status_code == 200
    login = rotated.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": DEFAULT_PASSWORD},
    )
    assert login.status_code == 200, login.text
    new_token = rotated.cookies.get("nexus_access")
    assert new_token
    assert rotated.get(ME, headers=_bearer(new_token)).status_code == 200

    # Once the old secret is removed, tokens signed with it stop working.
    retired = make_api(jwt_secret=SecretStr(NEW_SECRET))
    assert retired.get(ME, headers=_bearer(old_token)).status_code == 401
    assert retired.get(ME, headers=_bearer(new_token)).status_code == 200

    # A token whose key ID names a secret the server doesn't hold is refused outright.
    forged = create_access_token(
        user_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        secret="x" * 48,
        issuer=api_settings.jwt_issuer,
        ttl_seconds=600,
    )
    assert retired.get(ME, headers=_bearer(forged)).status_code == 401


def test_previous_secret_placeholders_are_refused_outside_development(
    api_settings: Settings,
) -> None:
    with pytest.raises(ValueError, match="JWT_PREVIOUS_SECRETS"):
        Settings.model_validate(
            {
                **api_settings.model_dump(),
                "environment": "staging",
                "jwt_secret": SecretStr(NEW_SECRET),
                "jwt_previous_secrets": SecretStr("dev-only-secret-change-me-0123456789abcd"),
            }
        )


def test_rotate_credentials_re_encrypts_with_the_new_key(
    make_api: Any, api_settings: Settings, db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = make_api(allow_private_webhook_targets=True)
    register(api, "ada@example.com")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    created = api.post(
        "/api/v1/integrations/webhooks",
        json={"name": "Ops", "url": "http://127.0.0.1:9/nexus"},
    )
    assert created.status_code == 201, created.text
    old_key = get_settings().credentials_encryption_key  # the key crypto uses
    assert old_key is not None
    before = db.execute("SELECT secret_encrypted FROM webhook_endpoints").fetchone()[0]

    new_key = Fernet.generate_key().decode()
    monkeypatch.setattr(
        "app.core.crypto.get_settings",
        lambda: api_settings.model_copy(
            update={
                "credentials_encryption_key": SecretStr(new_key),
                "credentials_encryption_keys_old": old_key.get_secret_value(),
            }
        ),
    )

    async def go() -> Any:
        engine = create_engine(api_settings.database_url)
        try:
            return await rotate_credentials(create_session_factory(engine))
        finally:
            await engine.dispose()

    report = asyncio.run(go(), loop_factory=asyncio.SelectorEventLoop)
    assert (report.rotated, report.failed) == (1, 0)
    after = db.execute("SELECT secret_encrypted FROM webhook_endpoints").fetchone()[0]
    assert after != before
    plain = Fernet(new_key.encode()).decrypt(after.encode()).decode()
    assert plain == crypto.decrypt(before)  # same secret, now under the new key only


def test_security_headers(make_api: Any) -> None:
    api = make_api()
    response = api.get("/api/v1/auth/options")
    headers = response.headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert "Strict-Transport-Security" not in headers  # test environment
    production_like = make_api(environment="staging", jwt_secret=SecretStr(NEW_SECRET))
    hsts = production_like.get("/api/v1/auth/options").headers["Strict-Transport-Security"]
    assert hsts.startswith("max-age=")


def test_api_rate_limit_is_per_caller(make_api: Any) -> None:
    ada = make_api(api_rate_limit_per_minute=5)
    register(ada, "ada@example.com")  # counted against the IP: no session yet
    statuses = [ada.get(ME).status_code for _ in range(6)]
    assert statuses == [200, 200, 200, 200, 200, 429]
    limited = ada.get(ME)
    assert limited.json()["error"]["code"] == "rate_limited"
    assert 0 < int(limited.headers["Retry-After"]) <= 60
    # Health checks are never limited; another session has its own budget.
    assert ada.get("/api/v1/health").status_code == 200
    bea = make_api(api_rate_limit_per_minute=5)
    register(bea, "bea@example.com")
    assert bea.get(ME).status_code == 200
