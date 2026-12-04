"""Email verification, password reset and password change. Emails are captured in an
in-memory outbox instead of being sent."""

import re
from collections.abc import Iterator
from typing import Any

import pytest

from app.core import mailer
from tests.integration.helpers import DEFAULT_PASSWORD, create_org, register

pytestmark = pytest.mark.integration

ME = "/api/v1/users/me"
NEW_PASSWORD = "a much longer passphrase 42"


@pytest.fixture
def outbox() -> Iterator[list[mailer.Email]]:
    box: list[mailer.Email] = []
    mailer.set_outbox(box)
    yield box
    mailer.set_outbox(None)


def _token(email: mailer.Email) -> str:
    match = re.search(r"\?token=([A-Za-z0-9_\-]+)", email.text)
    assert match, email.text
    return match.group(1)


def _login(api: Any, password: str) -> Any:
    return api.post("/api/v1/auth/login", json={"email": "ada@example.com", "password": password})


def test_registration_sends_a_single_use_verification_link(
    make_api: Any, outbox: list[mailer.Email], db: Any
) -> None:
    api = make_api()
    register(api, "ada@example.com", full_name="Ada")
    assert api.get(ME).json()["email_verified"] is False
    [email] = outbox
    assert email.to == "ada@example.com"
    assert "http://localhost:3000/verify-email?token=" in email.text
    token = _token(email)
    stored = db.execute("SELECT token_hash FROM user_tokens").fetchone()[0]
    assert token not in stored  # only a hash is stored

    # A new link supersedes the old one.
    resent = api.post("/api/v1/auth/verify-email/resend")
    assert resent.json() == {"sent": True}
    newer = _token(outbox[-1])
    stale = api.post("/api/v1/auth/verify-email", json={"token": token})
    assert stale.status_code == 400
    assert stale.json()["error"]["code"] == "invalid_link"

    # The link works without being signed in, once.
    anonymous = make_api()
    assert anonymous.post("/api/v1/auth/verify-email", json={"token": newer}).status_code == 204
    assert anonymous.post("/api/v1/auth/verify-email", json={"token": newer}).status_code == 400
    assert api.get(ME).json()["email_verified"] is True
    assert api.post("/api/v1/auth/verify-email/resend").status_code == 409
    actions = {r[0] for r in db.execute("SELECT action FROM audit_logs").fetchall()}
    assert {"auth.verification_sent", "auth.email_verified"} <= actions


def test_expired_link_is_refused(make_api: Any, outbox: list[mailer.Email], db: Any) -> None:
    api = make_api()
    register(api, "ada@example.com")
    db.execute("UPDATE user_tokens SET expires_at = now() - interval '1 second'")
    expired = api.post("/api/v1/auth/verify-email", json={"token": _token(outbox[0])})
    assert expired.status_code == 400


def test_password_reset_signs_out_everywhere(
    make_api: Any, outbox: list[mailer.Email], db: Any
) -> None:
    api = make_api()
    register(api, "ada@example.com", full_name="Ada")
    outbox.clear()

    anonymous = make_api()
    # Same answer whether or not the account exists; no email for unknown addresses.
    unknown = anonymous.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"})
    assert unknown.status_code == 202
    assert outbox == []
    known = anonymous.post("/api/v1/auth/password/forgot", json={"email": "ADA@example.com"})
    assert known.status_code == 202
    assert known.content == unknown.content
    [email] = outbox
    assert email.subject == "Reset your NEXUS AI password"
    token = _token(email)

    weak = anonymous.post("/api/v1/auth/password/reset", json={"token": token, "password": "x"})
    assert weak.status_code == 422
    done = anonymous.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD}
    )
    assert done.status_code == 204
    again = anonymous.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD}
    )
    assert again.status_code == 400

    assert api.get(ME).status_code == 401  # the existing session was revoked
    assert _login(make_api(), DEFAULT_PASSWORD).status_code == 401
    fresh = make_api()
    assert _login(fresh, NEW_PASSWORD).status_code == 200
    assert fresh.get(ME).json()["email_verified"] is True  # the link proved the mailbox
    assert outbox[-1].subject == "Your NEXUS AI password was changed"
    reason = db.execute(
        "SELECT revoked_reason FROM auth_sessions WHERE revoked_at IS NOT NULL"
    ).fetchone()[0]
    assert reason == "password_reset"
    audit = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'auth.password_reset'"
    ).fetchone()[0]
    assert audit["sessions_signed_out"] == 1


def test_forgot_password_is_rate_limited(make_api: Any, outbox: list[mailer.Email]) -> None:
    api = make_api()
    register(api, "ada@example.com")
    statuses = [
        api.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"}).status_code
        for _ in range(4)
    ]
    assert statuses == [202, 202, 202, 429]
    # Only the latest link works.
    resets = [e for e in outbox if "reset-password" in e.text]
    assert len(resets) == 3
    first = api.post(
        "/api/v1/auth/password/reset", json={"token": _token(resets[0]), "password": NEW_PASSWORD}
    )
    assert first.status_code == 400


def test_change_password_keeps_this_device_only(make_api: Any, outbox: list[mailer.Email]) -> None:
    api = make_api()
    register(api, "ada@example.com")
    laptop = make_api()
    assert _login(laptop, DEFAULT_PASSWORD).status_code == 200

    wrong = api.post(
        "/api/v1/auth/password/change",
        json={"current_password": "not it", "password": NEW_PASSWORD},
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "wrong_password"
    changed = api.post(
        "/api/v1/auth/password/change",
        json={"current_password": DEFAULT_PASSWORD, "password": NEW_PASSWORD},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json() == {"other_sessions_signed_out": 1}
    assert api.get(ME).status_code == 200
    assert laptop.get(ME).status_code == 401
    assert outbox[-1].subject == "Your NEXUS AI password was changed"
    assert make_api().post("/api/v1/auth/password/change", json={}).status_code in (401, 422)


def test_invitations_can_require_a_verified_email(
    make_api: Any, outbox: list[mailer.Email]
) -> None:
    owner = make_api(require_email_verification=True)
    register(owner, "owner@example.com")
    org = create_org(owner, "Acme")
    invite = owner.post(
        f"/api/v1/organizations/{org['id']}/invitations",
        json={"email": "bea@example.com", "role": "member"},
    ).json()
    token = invite["invite_url"].rsplit("/", 1)[1]

    bea = make_api(require_email_verification=True)
    register(bea, "bea@example.com")
    refused = bea.post("/api/v1/invitations/accept", json={"token": token})
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "email_unverified"
    link = _token(next(e for e in outbox if e.to == "bea@example.com"))
    assert bea.post("/api/v1/auth/verify-email", json={"token": link}).status_code == 204
    assert bea.post("/api/v1/invitations/accept", json={"token": token}).status_code == 200


def test_options_report_email_delivery_honestly(make_api: Any) -> None:
    api = make_api()  # test environment without SMTP
    assert api.get("/api/v1/auth/options").json() == {
        "registration_open": True,
        "email_delivery": "log",
        "email_verification_required": False,
    }
    production_like = make_api(environment="staging", jwt_secret="x" * 40)
    assert production_like.get("/api/v1/auth/options").json()["email_delivery"] == "off"
    configured = make_api(smtp_host="smtp.example.com", email_from="NEXUS <no-reply@example.com>")
    assert configured.get("/api/v1/auth/options").json()["email_delivery"] == "smtp"
