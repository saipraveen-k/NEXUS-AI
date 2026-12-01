"""Integration tests against real PostgreSQL (pgvector) and Redis.

Run with:  RUN_INTEGRATION_TESTS=1 uv run pytest -m integration
Requires `docker compose up -d postgres redis` and `alembic upgrade head`.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_INTEGRATION_TESTS") != "1",
        reason="Set RUN_INTEGRATION_TESTS=1 with PostgreSQL and Redis running.",
    ),
]


@pytest.fixture
def live_client() -> Iterator[TestClient]:
    # Reads DATABASE_URL / REDIS_URL from the environment or the repo .env file.
    settings = Settings(environment="test")
    with TestClient(create_app(settings)) as client:
        yield client


def test_readiness_against_real_services(live_client: TestClient) -> None:
    response = live_client.get("/api/v1/health/ready")

    body = response.json()
    assert response.status_code == 200, body
    components = {c["name"]: c for c in body["components"]}
    assert components["postgres"]["status"] == "ok"
    assert components["pgvector"]["status"] == "ok"
    assert components["pgvector"]["version"]
    assert components["redis"]["status"] == "ok"
