"""Readiness against real PostgreSQL (pgvector) and Redis.

Run with:  RUN_INTEGRATION_TESTS=1 uv run pytest -m integration
"""

from typing import Any

import pytest

pytestmark = pytest.mark.integration


def test_readiness_against_real_services(make_api: Any) -> None:
    response = make_api().get("/api/v1/health/ready")

    body = response.json()
    assert response.status_code == 200, body
    components = {c["name"]: c for c in body["components"]}
    assert components["postgres"]["status"] == "ok"
    assert components["pgvector"]["status"] == "ok"
    assert components["pgvector"]["version"]
    assert components["redis"]["status"] == "ok"
