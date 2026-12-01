from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.v1.routes.health import get_health_checker
from app.main import create_app
from app.schemas.health import ComponentHealth
from tests.conftest import make_client, unit_settings


class StaticChecker:
    def __init__(self, components: list[ComponentHealth]) -> None:
        self._components = components

    async def check(self) -> list[ComponentHealth]:
        return self._components


def _client_with(components: list[ComponentHealth]) -> Iterator[TestClient]:
    app = create_app(unit_settings())
    app.dependency_overrides[get_health_checker] = lambda: StaticChecker(components)
    with make_client(app) as client:
        yield client


@pytest.fixture
def healthy_client() -> Iterator[TestClient]:
    yield from _client_with(
        [
            ComponentHealth(name="postgres", status="ok", latency_ms=1.2, version="17.6"),
            ComponentHealth(name="pgvector", status="ok", version="0.8.1"),
            ComponentHealth(name="redis", status="ok", latency_ms=0.4, version="8.2.0"),
        ]
    )


@pytest.fixture
def degraded_client() -> Iterator[TestClient]:
    yield from _client_with(
        [
            ComponentHealth(name="postgres", status="ok", latency_ms=1.2),
            ComponentHealth(name="pgvector", status="error", detail="Extension not installed."),
            ComponentHealth(name="redis", status="error", detail="Unavailable (ConnectionError)"),
        ]
    )


def test_liveness_reports_service_metadata(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "NEXUS AI API"
    assert body["environment"] == "test"
    assert "timestamp" in body


def test_readiness_is_200_when_all_components_ok(healthy_client: TestClient) -> None:
    response = healthy_client.get("/api/v1/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert [c["name"] for c in body["components"]] == ["postgres", "pgvector", "redis"]
    assert response.headers["cache-control"] == "no-store"


def test_readiness_is_503_when_any_component_fails(degraded_client: TestClient) -> None:
    response = degraded_client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    failing = {c["name"] for c in body["components"] if c["status"] == "error"}
    assert failing == {"pgvector", "redis"}


def test_readiness_with_unreachable_dependencies_fails_without_leaking_secrets(
    client: TestClient,
) -> None:
    """Real checker against closed ports: must degrade to 503, never 500, never leak URLs."""
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    text = response.text
    assert "test:test@" not in text
    assert "127.0.0.1:1" not in text
    statuses = {c["name"]: c["status"] for c in response.json()["components"]}
    assert statuses == {"postgres": "error", "pgvector": "error", "redis": "error"}
