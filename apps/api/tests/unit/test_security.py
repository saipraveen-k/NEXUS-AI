import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_password,
)
from app.main import create_app
from app.models.organization import MembershipRole
from app.services.organizations import slugify
from tests.conftest import TEST_JWT_SECRET, make_client, unit_settings

ISSUER = "nexus-ai"


def _token(**overrides: object) -> str:
    params: dict[str, object] = {
        "user_id": uuid.uuid4(),
        "session_id": uuid.uuid4(),
        "secret": TEST_JWT_SECRET,
        "issuer": ISSUER,
        "ttl_seconds": 900,
    }
    params.update(overrides)
    return create_access_token(**params)  # type: ignore[arg-type]


# --- passwords --------------------------------------------------------------


def test_password_hash_roundtrip_uses_argon2id() -> None:
    hashed = hash_password("correct horse battery staple")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "correct horse battery staple")
    assert not verify_password(hashed, "correct horse battery stapl")


def test_verify_password_tolerates_garbage_hash() -> None:
    assert not verify_password("not-a-hash", "whatever-password")


@pytest.mark.parametrize("password", ["short", "x" * 11, "            ", "y" * 129])
def test_password_policy_rejects(password: str) -> None:
    with pytest.raises(ValueError, match="Password"):
        validate_password_policy(password)


def test_password_policy_accepts_twelve_characters() -> None:
    assert validate_password_policy("twelve chars") == "twelve chars"


# --- access tokens ----------------------------------------------------------


def test_access_token_roundtrip() -> None:
    user_id, session_id = uuid.uuid4(), uuid.uuid4()
    claims = decode_access_token(
        _token(user_id=user_id, session_id=session_id), secret=TEST_JWT_SECRET, issuer=ISSUER
    )
    assert claims.user_id == user_id
    assert claims.session_id == session_id


def test_expired_token_rejected() -> None:
    token = _token(now=datetime.now(UTC) - timedelta(hours=1), ttl_seconds=60)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_token_signed_with_other_secret_rejected() -> None:
    token = _token(secret="another-secret-that-is-long-enough-0123456789")
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_wrong_issuer_rejected() -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(_token(issuer="someone-else"), secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_unsigned_alg_none_token_rejected() -> None:
    now = datetime.now(UTC)
    forged = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "sid": str(uuid.uuid4()),
            "typ": "access",
            "iss": ISSUER,
            "aud": "nexus-api",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        key=None,
        algorithm="none",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(forged, secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_wrong_token_type_rejected() -> None:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "sid": str(uuid.uuid4()),
            "typ": "refresh",
            "iss": ISSUER,
            "aud": "nexus-api",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError, match="type"):
        decode_access_token(token, secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_tampered_token_rejected() -> None:
    header, payload, signature = _token().split(".")
    tampered = f"{header}.{payload[:-2]}AA.{signature}"
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered, secret=TEST_JWT_SECRET, issuer=ISSUER)


def test_refresh_tokens_are_random_and_stored_hashed() -> None:
    a, b = generate_refresh_token(), generate_refresh_token()
    assert a != b
    assert len(a) >= 64
    assert hash_token(a) != a
    assert len(hash_token(a)) == 64


# --- settings ---------------------------------------------------------------


def test_placeholder_jwt_secret_rejected_in_production() -> None:
    with pytest.raises(ValueError, match="placeholder"):
        unit_settings(environment="production", jwt_secret="dev-only-" + "x" * 40)


def test_short_jwt_secret_rejected() -> None:
    with pytest.raises(ValueError, match="at least 32"):
        unit_settings(jwt_secret="too-short")


@pytest.mark.parametrize(
    ("environment", "expected"),
    [("development", False), ("test", False), ("staging", True), ("production", True)],
)
def test_secure_cookie_default_by_environment(environment: str, expected: bool) -> None:
    secret = "a-real-random-secret-value-0123456789abcdef"
    assert unit_settings(environment=environment, jwt_secret=secret).secure_cookies is expected


# --- roles and slugs --------------------------------------------------------


def test_role_ranking() -> None:
    assert MembershipRole.OWNER.at_least(MembershipRole.ADMIN)
    assert MembershipRole.ADMIN.at_least(MembershipRole.ADMIN)
    assert not MembershipRole.MEMBER.at_least(MembershipRole.ADMIN)
    assert not MembershipRole.VIEWER.at_least(MembershipRole.MEMBER)


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Acme Corp", "acme-corp"),
        ("  Café Déjà Vu!! ", "cafe-deja-vu"),
        ("A", "org-a"),
        ("!!!", "org"),
        ("x" * 80, "x" * 48),
    ],
)
def test_slugify(name: str, slug: str) -> None:
    assert slugify(name) == slug


# --- CSRF origin check (rejected before any database access) -----------------


@pytest.fixture
def unit_client() -> Iterator[TestClient]:
    # Lifespan creates lazy engine/Redis clients; nothing connects in these tests.
    with make_client(create_app(unit_settings())) as test_client:
        yield test_client


def test_unsafe_request_from_foreign_origin_rejected(unit_client: TestClient) -> None:
    response = unit_client.post("/api/v1/auth/login", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_rejected"


def test_cookie_authenticated_unsafe_request_without_origin_rejected(
    unit_client: TestClient,
) -> None:
    unit_client.cookies.set("nexus_access", "anything")
    response = unit_client.post("/api/v1/organizations", json={"name": "Acme"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_rejected"


def test_allowed_origin_passes_origin_check(unit_client: TestClient) -> None:
    # Passes the origin check, then fails validation (empty body) without touching the DB.
    response = unit_client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 422


def test_protected_endpoint_requires_authentication(unit_client: TestClient) -> None:
    response = unit_client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_malformed_authorization_header_rejected(unit_client: TestClient) -> None:
    response = unit_client.get("/api/v1/users/me", headers={"Authorization": "Basic abc"})
    assert response.status_code == 401


def test_invalid_bearer_token_rejected_before_database(unit_client: TestClient) -> None:
    response = unit_client.get("/api/v1/users/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Your session is invalid or has expired."


def test_env_file_lookup_works_outside_the_repo_layout() -> None:
    from pathlib import Path

    from app.core.config import _env_files

    # Container layout: the API is at /app with no repository root above it.
    assert _env_files(Path("/app")) == (Path("/app/.env"),)
    repo = Path("/src/nexus/apps/api")
    assert _env_files(repo) == (Path("/src/nexus/.env"), Path("/src/nexus/apps/api/.env"))
