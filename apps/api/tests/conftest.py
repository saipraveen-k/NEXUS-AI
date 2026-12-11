"""Shared fixtures.

Unit tests never touch real infrastructure: the app is built with explicit
settings and dependency overrides.

Integration tests (``-m integration``, enabled with RUN_INTEGRATION_TESTS=1)
use a dedicated ``nexus_test`` database on the configured PostgreSQL server
(dropped, recreated and migrated once per run, truncated between tests) and
Redis database 15.
"""

import asyncio
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import pytest

# Capture real connection settings *before* inserting inert defaults below.
_REAL_ENV = {k: os.environ.get(k) for k in ("DATABASE_URL", "REDIS_URL")}
TEST_JWT_SECRET = "test-jwt-secret-for-automated-tests-0123456789"

# app.main builds an app at import time, so required settings must exist.
# Port 1 never listens: any accidental real connection in unit tests fails fast.
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test:test@127.0.0.1:1/test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")
os.environ.setdefault("JWT_SECRET", TEST_JWT_SECRET)

from dotenv import dotenv_values
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[3]
API_ROOT = Path(__file__).resolve().parents[1]
WEB_ORIGIN = "http://localhost:3000"
RUN_INTEGRATION = os.environ.get("RUN_INTEGRATION_TESTS") == "1"


def make_client(app: FastAPI, **kwargs: Any) -> TestClient:
    """TestClient on a selector event loop (psycopg async cannot use Windows' Proactor loop)."""
    return TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}, **kwargs)


def unit_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "test",
        "database_url": "postgresql+psycopg://test:test@127.0.0.1:1/test",
        "redis_url": "redis://127.0.0.1:1/0",
        "cors_allowed_origins": WEB_ORIGIN,
        "health_check_timeout_seconds": 0.5,
        "jwt_secret": TEST_JWT_SECRET,
        # Pin values the developer's .env may set, so unit tests never depend on it.
        "credentials_encryption_key": "dGVzdC1vbmx5LWNyZWRlbnRpYWxzLWtleS0zMmJ5dGU=",
        "allow_private_webhook_targets": False,
        "anthropic_api_key": None,
        "gemini_api_key": None,
        "gemini_billing_tier": "free",
        "naie_enabled": True,
        "smtp_host": None,
        "smtp_security": "starttls",
        "email_from": None,
    }
    values.update(overrides)
    return Settings.model_validate(values)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with make_client(create_app(unit_settings())) as test_client:
        yield test_client


# --------------------------------------------------------------------------
# Integration infrastructure
# --------------------------------------------------------------------------


def _configured_url(name: str) -> str:
    value = _REAL_ENV.get(name) or dotenv_values(REPO_ROOT / ".env").get(name)
    if not value:
        pytest.skip(f"{name} is not configured (.env or environment)")
    return value


def _with_database(url: str, database: str) -> str:
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=f"/{database}"))


def integration_urls() -> tuple[str, str]:
    database_url = _with_database(_configured_url("DATABASE_URL"), "nexus_test")
    redis_parts = urlsplit(_configured_url("REDIS_URL"))
    redis_url = urlunsplit(redis_parts._replace(path="/15"))
    return database_url, redis_url


def sync_dsn(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def integration_settings(**overrides: object) -> Settings:
    database_url, redis_url = integration_urls()
    return unit_settings(
        database_url=database_url,
        redis_url=redis_url,
        health_check_timeout_seconds=5,
        **overrides,
    )


TABLES_TO_TRUNCATE = (
    "model_budget_reservations",
    "model_execution_attempts",
    "model_routing_decisions",
    "model_routing_policies",
    "user_mfa",
    "user_tokens",
    "integration_syncs",
    "integration_connections",
    "executive_reports",
    "marketing_results",
    "marketing_content",
    "marketing_campaigns",
    "finance_budgets",
    "finance_transactions",
    "finance_invoices",
    "finance_imports",
    "knowledge_chunks",
    "knowledge_documents",
    "referrals",
    "interactions",
    "deals",
    "contacts",
    "workflow_runs",
    "workflows",
    "invitations",
    "approvals",
    "drafts",
    "webhook_endpoints",
    "run_events",
    "tool_calls",
    "agent_runs",
    "tasks",
    "usage_records",
    "agent_versions",
    "agents",
    "audit_logs",
    "auth_refresh_tokens",
    "auth_sessions",
    "memberships",
    "organizations",
    "users",
)


@pytest.fixture(scope="session")
def migrated_database() -> str:
    """Create a fresh nexus_test database and migrate it to head (once per run)."""
    if not RUN_INTEGRATION:
        pytest.skip("Set RUN_INTEGRATION_TESTS=1 with PostgreSQL and Redis running.")
    import psycopg
    from alembic import command
    from alembic.config import Config

    database_url, _ = integration_urls()
    admin_dsn = sync_dsn(_with_database(database_url, "postgres"))
    with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=10) as conn:
        conn.execute("DROP DATABASE IF EXISTS nexus_test WITH (FORCE)")
        conn.execute("CREATE DATABASE nexus_test")

    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")
    return database_url


@pytest.fixture
def db(migrated_database: str) -> Iterator[Any]:
    """Owner-role (RLS-bypassing) sync connection for arranging and inspecting test data."""
    import psycopg
    import redis

    _, redis_url = integration_urls()
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True, connect_timeout=10) as conn:
        conn.execute(f"TRUNCATE {', '.join(TABLES_TO_TRUNCATE)} CASCADE")
        redis.Redis.from_url(redis_url).flushdb()
        yield conn


@pytest.fixture
def api_settings(migrated_database: str) -> Settings:
    return integration_settings()


@pytest.fixture
def make_api(db: Any, api_settings: Settings) -> Iterator[Any]:
    """Factory of independent API clients (one cookie jar per simulated browser).

    Each client gets its own app instance: every TestClient runs its own event
    loop, and database engines must not be shared across loops.
    """
    clients: list[TestClient] = []

    def factory(
        *, origin: str | None = WEB_ORIGIN, model_provider: Any = None, **overrides: object
    ) -> TestClient:
        settings = api_settings.model_copy(update=overrides) if overrides else api_settings
        headers = {"Origin": origin} if origin else {}
        app = create_app(settings)
        if model_provider is not None:
            app.state.model_provider = model_provider  # picked up by the lifespan
        client = make_client(app, headers=headers)
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)
