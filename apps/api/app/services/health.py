"""Dependency health checks for readiness probes.

Each check is bounded by a timeout and reports failures by exception *type*
only, so connection strings or credentials never leak into responses.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Protocol

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.logging import get_logger
from app.schemas.health import ComponentHealth

logger = get_logger("nexus.health")


class HealthChecker(Protocol):
    async def check(self) -> list[ComponentHealth]: ...


async def _timed[T](
    name: str, limit_s: float, probe: Callable[[], Awaitable[T]]
) -> tuple[T | None, ComponentHealth | None, float]:
    """Run a probe; return (result, failure, latency_ms). `failure` is None on success."""
    started = time.perf_counter()
    try:
        result = await asyncio.wait_for(probe(), timeout=limit_s)
    except TimeoutError:
        latency = _elapsed_ms(started)
        logger.warning("health.check_timeout", component=name, timeout_s=limit_s)
        return (
            None,
            ComponentHealth(
                name=name, status="error", latency_ms=latency, detail=f"Timed out after {limit_s}s"
            ),
            latency,
        )
    except Exception as exc:
        latency = _elapsed_ms(started)
        logger.warning("health.check_failed", component=name, error_type=type(exc).__name__)
        return (
            None,
            ComponentHealth(
                name=name,
                status="error",
                latency_ms=latency,
                detail=f"Unavailable ({type(exc).__name__})",
            ),
            latency,
        )
    return result, None, _elapsed_ms(started)


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


class DependencyHealthChecker:
    def __init__(self, engine: AsyncEngine, redis: Redis, *, timeout_seconds: float) -> None:
        self._engine = engine
        self._redis = redis
        self._timeout = timeout_seconds

    async def check(self) -> list[ComponentHealth]:
        postgres_and_vector, redis = await asyncio.gather(
            self._check_postgres(), self._check_redis()
        )
        return [*postgres_and_vector, redis]

    async def _check_postgres(self) -> list[ComponentHealth]:
        async def probe() -> tuple[str, str | None]:
            async with self._engine.connect() as conn:
                server_version = (await conn.execute(text("SHOW server_version"))).scalar_one()
                vector_version = (
                    await conn.execute(
                        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                    )
                ).scalar_one_or_none()
                return str(server_version), vector_version

        result, failure, latency = await _timed("postgres", self._timeout, probe)
        if failure is not None or result is None:
            pg = failure or ComponentHealth(name="postgres", status="error", detail="No result")
            vector = ComponentHealth(
                name="pgvector", status="error", detail="Cannot verify: PostgreSQL unavailable"
            )
            return [pg, vector]

        server_version, vector_version = result
        pg = ComponentHealth(
            name="postgres", status="ok", latency_ms=latency, version=server_version.split(" ")[0]
        )
        if vector_version is None:
            vector = ComponentHealth(
                name="pgvector",
                status="error",
                detail="Extension not installed. Run database migrations (alembic upgrade head).",
            )
        else:
            vector = ComponentHealth(name="pgvector", status="ok", version=vector_version)
        return [pg, vector]

    async def _check_redis(self) -> ComponentHealth:
        async def probe() -> str | None:
            await self._redis.ping()
            info = await self._redis.info("server")
            version = info.get("redis_version")
            return str(version) if version is not None else None

        version, failure, latency = await _timed("redis", self._timeout, probe)
        if failure is not None:
            return failure
        return ComponentHealth(name="redis", status="ok", latency_ms=latency, version=version)
