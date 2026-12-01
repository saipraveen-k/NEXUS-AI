"""Authentication lifecycle against real PostgreSQL and Redis."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.core.config import Settings
from app.core.security import create_access_token
from tests.integration.helpers import DEFAULT_PASSWORD, register

pytestmark = pytest.mark.integration


def _set_cookie_headers(response: Any) -> list[str]:
    return [v for k, v in response.headers.multi_items() if k.lower() == "set-cookie"]


def test_register_sets_httponly_cookies_and_returns_profile(make_api: Any) -> None:
    api = make_api()
    response = api.post(
        "/api/v1/auth/register",
        json={"email": "  Ada@Example.COM ", "password": DEFAULT_PASSWORD, "full_name": "Ada"},
    )

    assert response.status_code == 201, response.text
    user = response.json()["user"]
    assert user["email"] == "ada@example.com"
    assert user["memberships"] == []
    assert "access_token" not in response.text  # tokens never appear in the body
    cookies = _set_cookie_headers(response)
    assert any(c.startswith("nexus_access=") and "HttpOnly" in c for c in cookies)
    assert any(c.startswith("nexus_refresh=") and "HttpOnly" in c for c in cookies)
    assert all("SameSite=lax" in c for c in cookies)

    me = api.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.com"


def test_register_rejects_duplicate_email_and_weak_password(make_api: Any) -> None:
    api = make_api()
    register(api, "dup@example.com")

    duplicate = make_api().post(
        "/api/v1/auth/register",
        json={"email": "DUP@example.com", "password": DEFAULT_PASSWORD, "full_name": "X"},
    )
    assert duplicate.status_code == 409

    weak = make_api().post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "password": "short", "full_name": "W"},
    )
    assert weak.status_code == 422


def test_password_is_stored_as_argon2_hash(make_api: Any, db: Any) -> None:
    register(make_api(), "hash@example.com")
    stored = db.execute(
        "SELECT password_hash FROM users WHERE email = 'hash@example.com'"
    ).fetchone()[0]
    assert stored.startswith("$argon2id$")
    assert DEFAULT_PASSWORD not in stored


def test_login_errors_are_generic(make_api: Any, db: Any) -> None:
    register(make_api(), "lin@example.com")
    api = make_api()

    wrong_password = api.post(
        "/api/v1/auth/login", json={"email": "lin@example.com", "password": "wrong password!"}
    )
    unknown_user = api.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong password!"}
    )
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json()["error"]["message"] == unknown_user.json()["error"]["message"]

    ok = api.post(
        "/api/v1/auth/login", json={"email": "LIN@example.com", "password": DEFAULT_PASSWORD}
    )
    assert ok.status_code == 200
    assert api.get("/api/v1/users/me").json()["email"] == "lin@example.com"

    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs ORDER BY created_at")]
    assert actions.count("auth.login_failed") == 2
    assert "auth.login" in actions


def test_login_rate_limited_per_email(make_api: Any) -> None:
    register(make_api(), "rl@example.com")
    api = make_api(login_rate_limit_attempts=3)

    statuses = [
        api.post(
            "/api/v1/auth/login", json={"email": "rl@example.com", "password": "bad password!"}
        ).status_code
        for _ in range(4)
    ]
    assert statuses == [401, 401, 401, 429]
    blocked = api.post(
        "/api/v1/auth/login", json={"email": "rl@example.com", "password": DEFAULT_PASSWORD}
    )
    assert blocked.status_code == 429  # even the right password is blocked while limited
    assert int(blocked.headers["retry-after"]) > 0


def test_logout_revokes_session_server_side(make_api: Any) -> None:
    api = make_api()
    register(api, "out@example.com")
    stolen_access = api.cookies.get("nexus_access")

    assert api.post("/api/v1/auth/logout").status_code == 204
    assert api.get("/api/v1/users/me").status_code == 401

    # A copy of the access token taken before logout is dead too (session revoked).
    attacker = make_api(origin=None)
    replay = attacker.get("/api/v1/users/me", headers={"Authorization": f"Bearer {stolen_access}"})
    assert replay.status_code == 401


def test_refresh_rotates_and_detects_reuse(make_api: Any, db: Any) -> None:
    api = make_api()
    register(api, "rot@example.com")
    first_refresh = api.cookies.get("nexus_refresh")

    rotated = api.post("/api/v1/auth/refresh")
    assert rotated.status_code == 200, rotated.text
    second_refresh = api.cookies.get("nexus_refresh")
    assert second_refresh
    assert second_refresh != first_refresh
    assert api.get("/api/v1/users/me").status_code == 200

    # Replaying the first (already used) refresh token is treated as theft.
    thief = make_api()
    thief.cookies.set("nexus_refresh", first_refresh)
    assert thief.post("/api/v1/auth/refresh").status_code == 401

    # The whole session is revoked: the legitimate holder is signed out too.
    assert api.post("/api/v1/auth/refresh").status_code == 401
    assert api.get("/api/v1/users/me").status_code == 401
    revoked = db.execute("SELECT revoked_reason FROM auth_sessions").fetchone()[0]
    assert revoked == "refresh_token_reuse"
    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs")]
    assert "auth.refresh_token_reuse_detected" in actions


def test_refresh_without_cookie_is_unauthorized(make_api: Any) -> None:
    assert make_api().post("/api/v1/auth/refresh").status_code == 401


def test_expired_and_foreign_tokens_rejected(make_api: Any, api_settings: Settings) -> None:
    api = make_api()
    user = register(api, "tok@example.com")
    session_id = uuid.uuid4()
    secret = api_settings.jwt_secret.get_secret_value()

    expired = create_access_token(
        user_id=uuid.UUID(user["id"]),
        session_id=session_id,
        secret=secret,
        issuer=api_settings.jwt_issuer,
        ttl_seconds=60,
        now=datetime.now(UTC) - timedelta(hours=2),
    )
    # Validly signed but bound to a session that does not exist.
    orphan = create_access_token(
        user_id=uuid.UUID(user["id"]),
        session_id=session_id,
        secret=secret,
        issuer=api_settings.jwt_issuer,
        ttl_seconds=600,
    )
    anonymous = make_api(origin=None)
    for token in (expired, orphan, "garbage"):
        response = anonymous.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, token


def test_cookie_authenticated_write_requires_trusted_origin(make_api: Any) -> None:
    api = make_api()
    register(api, "csrf@example.com")

    foreign = api.post(
        "/api/v1/organizations", json={"name": "Evil"}, headers={"Origin": "https://evil.example"}
    )
    assert foreign.status_code == 403
    assert foreign.json()["error"]["code"] == "origin_rejected"

    no_origin = make_api(origin=None)
    no_origin.cookies.update(api.cookies)
    assert no_origin.post("/api/v1/organizations", json={"name": "Evil"}).status_code == 403


def test_registration_can_be_disabled(make_api: Any) -> None:
    api = make_api(allow_registration=False)
    response = api.post(
        "/api/v1/auth/register",
        json={"email": "closed@example.com", "password": DEFAULT_PASSWORD, "full_name": "C"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "registration_disabled"
