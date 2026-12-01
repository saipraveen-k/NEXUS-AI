import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.middleware import resolve_request_id
from app.main import create_app
from tests.conftest import make_client, unit_settings


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["x-request-id"]


def test_unhandled_exception_returns_generic_500_without_internals() -> None:
    app = create_app(unit_settings())

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    with make_client(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret internal detail" not in response.text


def test_safe_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "abc12345-trace"})
    assert response.headers["x-request-id"] == "abc12345-trace"


@pytest.mark.parametrize(
    "candidate",
    [None, "", "short", "has spaces in it", "inject\nnewline-value", "x" * 200],
)
def test_unsafe_request_ids_are_replaced(candidate: str | None) -> None:
    resolved = resolve_request_id(candidate)
    assert resolved != candidate
    assert len(resolved) == 32


def test_cors_allows_configured_origin_only(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    denied = client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers


def test_docs_disabled_in_production() -> None:
    app = create_app(unit_settings(environment="production"))
    with make_client(app) as client:
        assert client.get("/api/docs").status_code == 404
        assert client.get("/api/v1/openapi.json").status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [("database_url", "mysql://x@y/z"), ("redis_url", "http://localhost:6379")],
)
def test_settings_reject_wrong_url_schemes(field: str, value: str) -> None:
    with pytest.raises(ValueError, match=r"URL|redis"):
        unit_settings(**{field: value})


def test_settings_normalise_plain_postgres_scheme() -> None:
    settings: Settings = unit_settings(database_url="postgresql://u:p@db:5432/n")
    assert settings.database_url == "postgresql+psycopg://u:p@db:5432/n"
