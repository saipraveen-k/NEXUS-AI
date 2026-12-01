"""Shared fixtures.

Unit tests never touch real infrastructure: the app is built with explicit
settings and dependency overrides. Integration tests (``-m integration``)
use the real DATABASE_URL / REDIS_URL and are skipped unless
RUN_INTEGRATION_TESTS=1.
"""

import os
from collections.abc import Iterator

import pytest

# Settings are required at import time of app.main; provide inert test values
# without overriding anything the developer has explicitly exported.
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test:test@127.0.0.1:1/test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def unit_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "test",
        # Port 1 is never listening: any accidental real connection fails fast.
        "database_url": "postgresql+psycopg://test:test@127.0.0.1:1/test",
        "redis_url": "redis://127.0.0.1:1/0",
        "cors_allowed_origins": "http://localhost:3000",
        "health_check_timeout_seconds": 0.5,
    }
    values.update(overrides)
    return Settings.model_validate(values)


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app(unit_settings())
    with TestClient(app) as test_client:
        yield test_client
