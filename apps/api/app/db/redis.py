"""Redis client factory (cache, rate limits, execution coordination)."""

from fastapi import Request
from redis.asyncio import Redis


def create_redis(redis_url: str, *, timeout_seconds: float) -> Redis:
    client: Redis = Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_connect_timeout=timeout_seconds,
        socket_timeout=timeout_seconds,
        health_check_interval=30,
    )
    return client


def get_redis(request: Request) -> Redis:
    client: Redis = request.app.state.redis
    return client
