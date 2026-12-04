"""Application settings loaded from the environment.

Connection URLs and the JWT secret have no defaults on purpose: a deployment
that forgets to configure them must fail at startup, not silently run with
an insecure or local value.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_API_ROOT = Path(__file__).resolve().parents[2]


def _env_files(api_root: Path) -> tuple[Path, ...]:
    """Repo-root .env (shared by all services), then apps/api/.env as an override.

    Inside a container the API lives at /app, so there is no repo root: only the
    environment (and an optional /app/.env) apply.
    """
    files = [api_root / ".env"]
    if len(api_root.parents) >= 2:
        files.insert(0, api_root.parents[1] / ".env")
    return tuple(files)


Environment = Literal["development", "test", "staging", "production"]

# The example key shipped in .env.example; rejected in staging/production.
DEV_CREDENTIALS_KEY = "ZGV2LW9ubHktY3JlZGVudGlhbHMta2V5LTMyLWJ5dGU="

# Markers that identify development placeholder secrets (see .env.example).
_INSECURE_SECRET_MARKERS = ("dev-only", "change-me", "changeme", "insecure")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # The repo-root .env is shared by every service; an apps/api/.env overrides it.
        env_file=_env_files(_API_ROOT),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "NEXUS AI API"
    version: str = "0.2.0"
    environment: Environment = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_json: bool = False

    database_url: str = Field(min_length=1)
    redis_url: str = Field(min_length=1)

    cors_allowed_origins: str = ""
    # Public URL of the web app, used in links the API generates (invitations).
    public_web_url: str = "http://localhost:3000"
    # Public URL of this API, used in inbound webhook (workflow trigger) URLs.
    public_api_url: str = "http://localhost:8000"
    health_check_timeout_seconds: float = Field(default=2.0, gt=0, le=30)

    # --- Authentication -----------------------------------------------------
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_issuer: str = "nexus-ai"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    refresh_token_ttl_seconds: int = Field(default=60 * 60 * 24 * 30, ge=3600)
    # None = secure cookies everywhere except development and test.
    cookie_secure: bool | None = None
    allow_registration: bool = True
    login_rate_limit_attempts: int = Field(default=10, ge=1)
    login_rate_limit_window_seconds: int = Field(default=900, ge=1)

    # --- AI providers ------------------------------------------------------
    # Server-side only. Without it, agents can be configured but not run.
    anthropic_api_key: SecretStr | None = None
    anthropic_base_url: str | None = None
    ai_request_timeout_seconds: float = Field(default=120, gt=0, le=900)
    agent_test_runs_per_hour: int = Field(default=30, ge=1)

    # --- Credentials and integrations --------------------------------------
    # Fernet key. Generate with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    credentials_encryption_key: SecretStr | None = None
    credentials_encryption_keys_old: str = ""
    # Outbound webhooks to private/loopback addresses are blocked (SSRF) unless enabled for dev.
    allow_private_webhook_targets: bool = False
    webhook_timeout_seconds: float = Field(default=10, gt=0, le=60)
    # OAuth apps registered by the operator with each provider. Without them the
    # integration shows "Not configured" with the setup steps. Redirect URIs are
    # {PUBLIC_API_URL}/api/v1/integrations/oauth/<provider>/callback.
    google_oauth_client_id: str | None = None
    google_oauth_client_secret: SecretStr | None = None
    slack_client_id: str | None = None
    slack_client_secret: SecretStr | None = None
    hubspot_client_id: str | None = None
    hubspot_client_secret: SecretStr | None = None
    quickbooks_client_id: str | None = None
    quickbooks_client_secret: SecretStr | None = None
    # Intuit issues separate sandbox and production keys; they use different API hosts.
    quickbooks_environment: Literal["sandbox", "production"] = "sandbox"
    integration_timeout_seconds: float = Field(default=20, gt=0, le=120)

    # --- Task execution ----------------------------------------------------
    tasks_per_hour: int = Field(default=60, ge=1, description="Per organization.")
    worker_concurrency: int = Field(default=2, ge=1, le=32)
    worker_poll_interval_seconds: float = Field(default=1.0, gt=0, le=30)
    task_lease_seconds: int = Field(default=120, ge=30, le=3600)

    @field_validator("database_url")
    @classmethod
    def _require_postgres(cls, value: str) -> str:
        if not value.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql+psycopg://...)")
        # Normalise to the psycopg 3 driver used by both the app and Alembic.
        return value.replace("postgresql://", "postgresql+psycopg://", 1)

    @field_validator("redis_url")
    @classmethod
    def _require_redis(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must start with redis:// or rediss://")
        return value

    @model_validator(mode="after")
    def _reject_placeholder_secrets_outside_dev(self) -> Self:
        if self.environment in ("staging", "production"):
            secret = self.jwt_secret.get_secret_value().lower()
            if any(marker in secret for marker in _INSECURE_SECRET_MARKERS):
                raise ValueError("JWT_SECRET is a development placeholder; set a real secret")
            if self.credentials_encryption_key is not None and (
                self.credentials_encryption_key.get_secret_value() == DEV_CREDENTIALS_KEY
            ):
                raise ValueError("CREDENTIALS_ENCRYPTION_KEY is the development example key")
            if self.allow_private_webhook_targets:
                raise ValueError("ALLOW_PRIVATE_WEBHOOK_TARGETS must be false outside development")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment not in ("development", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
