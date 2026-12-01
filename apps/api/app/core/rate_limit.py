"""Fixed-window rate limiting backed by Redis.

Atomic per key: INCR + EXPIRE NX in one MULTI/EXEC. Redis errors propagate:
callers decide whether to fail closed (authentication does).
"""

from dataclasses import dataclass

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


class RateLimiter:
    def __init__(self, redis: Redis, *, prefix: str = "nexus:rl") -> None:
        self._redis = redis
        self._prefix = prefix

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        full_key = f"{self._prefix}:{key}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(full_key)
            pipe.expire(full_key, window_seconds, nx=True)
            pipe.ttl(full_key)
            count, _, ttl = await pipe.execute()
        count = int(count)
        ttl = int(ttl)
        return RateLimitResult(
            allowed=count <= limit,
            count=count,
            limit=limit,
            retry_after_seconds=ttl if ttl > 0 else window_seconds,
        )

    async def reset(self, key: str) -> None:
        await self._redis.delete(f"{self._prefix}:{key}")
