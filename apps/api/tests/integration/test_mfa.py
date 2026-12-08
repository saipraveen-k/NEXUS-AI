"""Two-factor sign-in: setup, the second sign-in step, recovery codes and turning it off.
Codes are computed from the secret the API returns, as an authenticator app would."""

import time
from collections.abc import Iterator
from typing import Any

import pytest

from app.core import mailer, totp
from tests.integration.helpers import DEFAULT_PASSWORD, add_member, create_org, register

pytestmark = pytest.mark.integration

ME = "/api/v1/users/me"
EMAIL = "ada@example.com"


@pytest.fixture
def outbox() -> Iterator[list[mailer.Email]]:
    box: list[mailer.Email] = []
    mailer.set_outbox(box)
    yield box
    mailer.set_outbox(None)


def _login(api: Any, password: str = DEFAULT_PASSWORD) -> Any:
    return api.post("/api/v1/auth/login", json={"email": EMAIL, "password": password})


def _next_code(secret: str) -> str:
    """A code for a later time step than any used so far (no replays allowed)."""
    return totp.code_for(secret, now=time.time() + 30)


def _enable(api: Any) -> tuple[str, list[str]]:
    setup = api.post("/api/v1/auth/mfa/setup", json={"password": DEFAULT_PASSWORD})
    assert setup.status_code == 200, setup.text
    secret: str = setup.json()["secret"]
    assert setup.json()["otpauth_uri"].startswith("otpauth://totp/NEXUS%20AI:ada@example.com")
    enabled = api.post("/api/v1/auth/mfa/enable", json={"code": totp.code_for(secret)})
    assert enabled.status_code == 200, enabled.text
    codes: list[str] = enabled.json()["recovery_codes"]
    return secret, codes


def test_setup_needs_password_and_a_confirming_code(
    make_api: Any, db: Any, outbox: list[mailer.Email]
) -> None:
    api = make_api()
    register(api, EMAIL)
    wrong = api.post("/api/v1/auth/mfa/setup", json={"password": "not it at all"})
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "wrong_password"

    setup = api.post("/api/v1/auth/mfa/setup", json={"password": DEFAULT_PASSWORD})
    secret = setup.json()["secret"]
    assert setup.headers["Cache-Control"] == "no-store"
    # Not on until a code confirms it: sign-in still needs only the password.
    assert api.get(ME).json()["mfa_enabled"] is False
    assert "access_token" not in _login(make_api()).text
    assert _login(make_api()).json()["user"]["email"] == EMAIL

    bad = api.post("/api/v1/auth/mfa/enable", json={"code": "000000"})
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "invalid_code"
    enabled = api.post("/api/v1/auth/mfa/enable", json={"code": totp.code_for(secret)})
    assert enabled.status_code == 200
    assert len(enabled.json()["recovery_codes"]) == 10
    assert api.get(ME).json()["mfa_enabled"] is True
    assert outbox[-1].subject == "Two-factor sign-in was turned on for NEXUS AI"

    stored = db.execute("SELECT secret_encrypted, recovery_code_hashes FROM user_mfa").fetchone()
    assert secret not in stored[0]  # encrypted at rest
    assert enabled.json()["recovery_codes"][0] not in str(stored[1])  # only hashes kept
    again = api.post("/api/v1/auth/mfa/setup", json={"password": DEFAULT_PASSWORD})
    assert again.status_code == 409


def test_sign_in_asks_for_a_code_and_rejects_replays(make_api: Any, db: Any) -> None:
    api = make_api()
    register(api, EMAIL)
    secret, _ = _enable(api)

    laptop = make_api()
    first = _login(laptop)
    assert first.status_code == 200
    body = first.json()
    assert body["mfa_required"] is True
    assert "user" not in body
    assert "nexus_access" not in laptop.cookies  # no session before the second step
    assert laptop.get(ME).status_code == 401

    challenge = body["challenge_token"]
    wrong = laptop.post(
        "/api/v1/auth/login/mfa", json={"challenge_token": challenge, "code": "123456"}
    )
    assert wrong.status_code == 400
    code = _next_code(secret)
    done = laptop.post("/api/v1/auth/login/mfa", json={"challenge_token": challenge, "code": code})
    assert done.status_code == 200, done.text
    assert done.json()["user"]["mfa_enabled"] is True
    assert laptop.get(ME).status_code == 200

    # The challenge works once, and the same code can't be used again elsewhere.
    reuse = laptop.post("/api/v1/auth/login/mfa", json={"challenge_token": challenge, "code": code})
    assert reuse.status_code == 400
    phone = make_api()
    replay = phone.post(
        "/api/v1/auth/login/mfa",
        json={"challenge_token": _login(phone).json()["challenge_token"], "code": code},
    )
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "invalid_code"

    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs ORDER BY created_at")]
    assert {"auth.mfa_enabled", "auth.mfa_challenged", "auth.mfa_failed"} <= set(actions)
    second_factor = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'auth.login' ORDER BY created_at DESC"
    ).fetchone()[0]
    assert second_factor["second_factor"] == "totp"


def test_wrong_codes_are_rate_limited_per_attempt(make_api: Any) -> None:
    api = make_api()
    register(api, EMAIL)
    _enable(api)
    other = make_api()
    challenge = _login(other).json()["challenge_token"]
    statuses = [
        other.post(
            "/api/v1/auth/login/mfa", json={"challenge_token": challenge, "code": "000000"}
        ).status_code
        for _ in range(6)
    ]
    assert statuses == [400, 400, 400, 400, 400, 429]


def test_expired_challenge_is_refused(make_api: Any, db: Any) -> None:
    api = make_api()
    register(api, EMAIL)
    secret, _ = _enable(api)
    other = make_api()
    challenge = _login(other).json()["challenge_token"]
    db.execute("UPDATE user_tokens SET expires_at = now() - interval '1 second'")
    expired = other.post(
        "/api/v1/auth/login/mfa",
        json={"challenge_token": challenge, "code": _next_code(secret)},
    )
    assert expired.status_code == 400
    assert expired.json()["error"]["code"] == "invalid_link"


def test_recovery_codes_work_once_and_can_be_replaced(make_api: Any, db: Any) -> None:
    api = make_api()
    register(api, EMAIL)
    secret, codes = _enable(api)

    def sign_in_with(code: str) -> Any:
        client = make_api()
        challenge = _login(client).json()["challenge_token"]
        return client.post(
            "/api/v1/auth/login/mfa", json={"challenge_token": challenge, "code": code}
        )

    assert sign_in_with(codes[0].upper()).status_code == 200  # case and dashes don't matter
    assert sign_in_with(codes[0]).status_code == 400  # used up
    left = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'auth.login' ORDER BY created_at DESC"
    ).fetchone()[0]
    assert left == {"second_factor": "recovery_code", "recovery_codes_left": 9}

    replaced = api.post(
        "/api/v1/auth/mfa/recovery-codes",
        json={"password": DEFAULT_PASSWORD, "code": _next_code(secret)},
    )
    assert replaced.status_code == 200, replaced.text
    fresh = replaced.json()["recovery_codes"]
    assert sign_in_with(codes[1]).status_code == 400  # old codes no longer work
    assert sign_in_with(fresh[0]).status_code == 200


def test_turning_it_off_needs_password_and_code(make_api: Any, outbox: list[mailer.Email]) -> None:
    api = make_api()
    register(api, EMAIL)
    _secret, codes = _enable(api)
    no_code = api.post(
        "/api/v1/auth/mfa/disable", json={"password": DEFAULT_PASSWORD, "code": "000000"}
    )
    assert no_code.status_code == 400
    wrong_password = api.post(
        "/api/v1/auth/mfa/disable", json={"password": "not it at all", "code": codes[0]}
    )
    assert wrong_password.status_code == 400
    off = api.post(
        "/api/v1/auth/mfa/disable", json={"password": DEFAULT_PASSWORD, "code": codes[0]}
    )
    assert off.status_code == 204
    assert api.get(ME).json()["mfa_enabled"] is False
    assert outbox[-1].subject == "Two-factor sign-in was turned off for NEXUS AI"
    assert _login(make_api()).json()["user"]["email"] == EMAIL  # password alone again
    signed_out = make_api().post("/api/v1/auth/mfa/disable", json={})
    assert signed_out.status_code in (401, 422)


def test_password_change_cancels_half_finished_sign_ins(make_api: Any) -> None:
    api = make_api()
    register(api, EMAIL)
    secret, _ = _enable(api)
    attacker = make_api()
    challenge = _login(attacker).json()["challenge_token"]
    changed = api.post(
        "/api/v1/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "password": "a much longer passphrase 42"},
    )
    assert changed.status_code == 200
    late = attacker.post(
        "/api/v1/auth/login/mfa",
        json={"challenge_token": challenge, "code": _next_code(secret)},
    )
    assert late.status_code == 400
    assert late.json()["error"]["code"] == "invalid_link"


def test_organizations_can_require_two_factor(make_api: Any, db: Any) -> None:
    owner = make_api()
    register(owner, EMAIL)
    org = create_org(owner, "Acme")
    settings_url = f"/api/v1/organizations/{org['id']}/settings"
    # The admin must have it themselves first, so they can't lock themselves out.
    refused = owner.patch(settings_url, json={"require_two_factor": True})
    assert refused.status_code == 409
    _enable(owner)
    turned_on = owner.patch(settings_url, json={"require_two_factor": True})
    assert turned_on.status_code == 200, turned_on.text
    assert turned_on.json()["settings"]["require_two_factor"] is True

    bea = make_api()
    bea_user = register(bea, "bea@example.com")
    add_member(db, organization_id=org["id"], user_id=bea_user["id"], role="member")
    bea.headers["X-Organization-ID"] = org["id"]
    # Without two-factor: the organization's data is closed, but she can still set it up.
    blocked = bea.get("/api/v1/agents")
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "two_factor_required"
    membership = bea.get(ME).json()["memberships"][0]
    assert membership["organization"]["require_two_factor"] is True
    assert (
        bea.post("/api/v1/auth/mfa/setup", json={"password": DEFAULT_PASSWORD}).status_code == 200
    )

    owner.headers["X-Organization-ID"] = org["id"]
    assert owner.get("/api/v1/agents").status_code == 200
    action = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'organization.policy_updated'"
    ).fetchone()[0]
    assert action["to"]["require_two_factor"] is True
