"""Provider failures: what kind they are, and a circuit breaker that remembers them.

The breaker covers the whole deployment, because provider keys do. It lives in Redis so every
worker shares it, and falls back to "nothing is broken" when Redis can't be reached: a missing
breaker costs a failed call, while a stuck one would stop all work.
"""

import time
from collections.abc import Iterable
from enum import StrEnum
from typing import Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.ai.provider import ProviderError, ProviderNotConfiguredError
from app.core.errors import RateLimitedError
from app.core.logging import get_logger

logger = get_logger("nexus.intelligence")

FAILURE_THRESHOLD = 3
FAILURE_WINDOW_SECONDS = 60
OPEN_SECONDS = 60
MAX_OPEN_SECONDS = 600
CREDENTIAL_OPEN_SECONDS = 600
MISSING_MODEL_OPEN_SECONDS = 3600


class FailureKind(StrEnum):
    TRANSIENT = "transient"  # overload, 5xx, timeout, network
    RATE_LIMITED = "rate_limited"
    MODEL_UNAVAILABLE = "model_unavailable"  # this key can't use this model
    CREDENTIALS = "credentials"  # rejected key, no credit
    OTHER = "other"  # bad request, our own bug: retrying elsewhere would hide it


_TRANSIENT_CODES = {
    "provider_timeout",
    "provider_unreachable",
    "provider_overloaded",
    "provider_empty",
}
_TRANSIENT_STATUS = {500, 502, 503, 504, 529}
_CREDENTIAL_CODES = {"provider_auth_failed", "provider_billing", "provider_not_configured"}
_UNAVAILABLE_CODES = {"provider_model_unavailable", "provider_permission_denied"}


def classify_failure(exc: BaseException) -> FailureKind:
    if isinstance(exc, RateLimitedError):
        return FailureKind.RATE_LIMITED
    if isinstance(exc, (ProviderError, ProviderNotConfiguredError)):
        if exc.code in _CREDENTIAL_CODES:
            return FailureKind.CREDENTIALS
        if exc.code in _UNAVAILABLE_CODES:
            return FailureKind.MODEL_UNAVAILABLE
        status = getattr(exc, "upstream_status", None)
        if exc.code in _TRANSIENT_CODES or status in _TRANSIENT_STATUS:
            return FailureKind.TRANSIENT
    return FailureKind.OTHER


def may_have_been_billed(exc: BaseException) -> bool:
    """Whether the provider may have done the work although no answer arrived."""
    if classify_failure(exc) is FailureKind.OTHER:
        return not isinstance(exc, ProviderError)
    return isinstance(exc, ProviderError) and exc.code in (
        "provider_timeout",
        "provider_unreachable",
        "provider_empty",
    )


def retry_after_seconds(exc: BaseException) -> int:
    value = getattr(exc, "headers", {}).get("Retry-After", "")
    return int(value) if str(value).isdigit() else 0


class CircuitBreaker(Protocol):
    """Keys are model ids and provider ids."""

    async def unavailable(self, keys: Iterable[str]) -> frozenset[str]: ...

    async def failure(self, key: str) -> None: ...

    async def open(self, key: str, seconds: int) -> None: ...

    async def success(self, key: str) -> None: ...


class MemoryCircuitBreaker:
    """For one process: tests, and a worker started without Redis."""

    def __init__(self) -> None:
        self._open_until: dict[str, float] = {}
        self._failures: dict[str, list[float]] = {}

    async def unavailable(self, keys: Iterable[str]) -> frozenset[str]:
        now = time.monotonic()
        return frozenset(k for k in keys if self._open_until.get(k, 0) > now)

    async def failure(self, key: str) -> None:
        now = time.monotonic()
        recent = [t for t in self._failures.get(key, []) if now - t < FAILURE_WINDOW_SECONDS]
        recent.append(now)
        self._failures[key] = recent
        if len(recent) >= FAILURE_THRESHOLD:
            await self.open(key, OPEN_SECONDS)

    async def open(self, key: str, seconds: int) -> None:
        limit = max(MAX_OPEN_SECONDS, MISSING_MODEL_OPEN_SECONDS)
        self._open_until[key] = time.monotonic() + min(seconds, limit)

    async def success(self, key: str) -> None:
        self._open_until.pop(key, None)
        self._failures.pop(key, None)


class RedisCircuitBreaker:
    def __init__(self, redis: Redis, *, prefix: str = "nexus:naie:circuit") -> None:
        self._redis = redis
        self._prefix = prefix

    def _key(self, kind: str, key: str) -> str:
        return f"{self._prefix}:{kind}:{key}"

    async def unavailable(self, keys: Iterable[str]) -> frozenset[str]:
        names = list(keys)
        if not names:
            return frozenset()
        try:
            values = await self._redis.mget([self._key("open", k) for k in names])
        except RedisError:
            logger.warning("naie.circuit_unavailable")
            return frozenset()
        return frozenset(k for k, v in zip(names, values, strict=True) if v is not None)

    async def failure(self, key: str) -> None:
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incr(self._key("failures", key))
                pipe.expire(self._key("failures", key), FAILURE_WINDOW_SECONDS, nx=True)
                count, _ = await pipe.execute()
        except RedisError:
            logger.warning("naie.circuit_unavailable")
            return
        if int(count) >= FAILURE_THRESHOLD:
            await self.open(key, OPEN_SECONDS)

    async def open(self, key: str, seconds: int) -> None:
        limit = max(MAX_OPEN_SECONDS, MISSING_MODEL_OPEN_SECONDS)
        try:
            await self._redis.set(self._key("open", key), "1", ex=max(1, min(seconds, limit)))
        except RedisError:
            logger.warning("naie.circuit_unavailable")
            return
        logger.warning("naie.circuit_opened", key=key, seconds=seconds)

    async def success(self, key: str) -> None:
        try:
            await self._redis.delete(self._key("open", key), self._key("failures", key))
        except RedisError:
            logger.warning("naie.circuit_unavailable")
