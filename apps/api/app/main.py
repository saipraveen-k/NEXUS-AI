"""NEXUS AI API — application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.anthropic_provider import AnthropicProvider
from app.api.v1.router import API_V1_PREFIX, api_router
from app.core.config import Settings, get_settings
from app.core.cookies import ACCESS_COOKIE, REFRESH_COOKIE
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    REQUEST_ID_HEADER,
    ApiRateLimitMiddleware,
    OriginCheckMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.db.redis import create_redis
from app.db.session import create_engine, create_session_factory

logger = get_logger("nexus.app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    engine = create_engine(settings.database_url)
    redis = create_redis(settings.redis_url, timeout_seconds=settings.health_check_timeout_seconds)
    app.state.db_engine = engine
    app.state.db_session_factory = create_session_factory(engine)
    app.state.redis = redis
    # Tests may inject a provider before startup; otherwise build it from settings.
    if not hasattr(app.state, "model_provider"):
        app.state.model_provider = AnthropicProvider.from_api_key(
            settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None,
            timeout_seconds=settings.ai_request_timeout_seconds,
            base_url=settings.anthropic_base_url,
        )
    logger.info(
        "app.startup",
        environment=settings.environment,
        version=settings.version,
        claude_configured=app.state.model_provider.configured,
    )
    try:
        yield
    finally:
        await app.state.model_provider.aclose()
        await redis.aclose()
        await engine.dispose()
        logger.info("app.shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_output=settings.log_json)

    docs_enabled = not settings.is_production
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="NEXUS AI — The Autonomous Business Operating System.",
        lifespan=lifespan,
        openapi_url=f"{API_V1_PREFIX}/openapi.json" if docs_enabled else None,
        docs_url="/api/docs" if docs_enabled else None,
        redoc_url=None,
    )
    app.state.settings = settings
    # Every Depends(get_settings) in this app resolves to the settings it was built with.
    app.dependency_overrides[get_settings] = lambda: settings

    # Starlette runs the last-added middleware first:
    # CORS → request context → security headers → origin check → rate limit.
    if settings.api_rate_limit_per_minute:
        app.add_middleware(
            ApiRateLimitMiddleware,
            per_minute=settings.api_rate_limit_per_minute,
            cookie_name=ACCESS_COOKIE,
        )
    app.add_middleware(
        OriginCheckMiddleware,
        allowed_origins=settings.cors_origins,
        cookie_names=(ACCESS_COOKIE, REFRESH_COOKIE),
    )
    app.add_middleware(
        SecurityHeadersMiddleware, hsts=settings.environment not in ("development", "test")
    )
    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", REQUEST_ID_HEADER, "X-Organization-ID"],
            expose_headers=[REQUEST_ID_HEADER],
        )

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
