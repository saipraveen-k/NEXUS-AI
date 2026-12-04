"""HTTP middleware: request IDs and access logging, CSRF origin checks, security headers and an
API-wide rate limit."""

import hashlib
import re
import time
import uuid

import structlog
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger

REQUEST_ID_HEADER = "X-Request-ID"
# Accept caller-supplied IDs only if they are short and free of control characters,
# so they cannot be used for log injection.
_SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{8,128}")

logger = get_logger("nexus.request")


def resolve_request_id(candidate: str | None) -> str:
    if candidate and _SAFE_REQUEST_ID.fullmatch(candidate):
        return candidate
    return uuid.uuid4().hex


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)

        response.headers[REQUEST_ID_HEADER] = request_id
        logger.info(
            "request.completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response


SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class OriginCheckMiddleware(BaseHTTPMiddleware):
    """CSRF defence for cookie-authenticated, state-changing requests.

    Auth cookies are SameSite=Lax. On top of that, any unsafe request must:
    * carry an allowlisted ``Origin`` if it sends one, and
    * carry an allowlisted ``Origin`` if it presents auth cookies (browsers always
      send Origin on cross-origin and same-origin POSTs).
    Bearer-token clients that send no cookies and no Origin are unaffected.
    """

    def __init__(self, app: object, *, allowed_origins: list[str], cookie_names: tuple[str, ...]):
        super().__init__(app)  # type: ignore[arg-type]
        self._allowed = {o.rstrip("/") for o in allowed_origins}
        self._cookie_names = cookie_names

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            has_auth_cookie = any(name in request.cookies for name in self._cookie_names)
            if (origin is not None and origin.rstrip("/") not in self._allowed) or (
                origin is None and has_auth_cookie
            ):
                logger.warning(
                    "request.origin_rejected", path=request.url.path, origin=origin or "<none>"
                )
                # Imported lazily to avoid a cycle (errors -> logging -> middleware).
                from app.core.errors import error_response

                return error_response(
                    request, 403, "origin_rejected", "Cross-site request blocked."
                )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Headers that make API responses inert in a browser: JSON is never sniffed, framed, cached
    or given a referrer; HSTS is sent outside development and test."""

    def __init__(self, app: object, *, hsts: bool):
        super().__init__(app)  # type: ignore[arg-type]
        self._hsts = hsts

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "no-referrer")
        headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if not request.url.path.startswith("/api/docs"):  # Swagger UI (development only)
            headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        headers.setdefault("Cache-Control", "no-store")
        if self._hsts:
            headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


class ApiRateLimitMiddleware(BaseHTTPMiddleware):
    """A per-caller request budget for the whole API, on top of the stricter limits on sign-in,
    task and workflow starts. Callers are told apart by their access token (hashed), else by IP.

    If Redis is down, requests are let through and the outage is logged: this limit protects
    capacity, while the limits that protect accounts (sign-in) fail closed on their own.
    """

    def __init__(self, app: object, *, per_minute: int, cookie_name: str):
        super().__init__(app)  # type: ignore[arg-type]
        self._limit = per_minute
        self._cookie = cookie_name

    def _caller(self, request: Request) -> str:
        authorization = request.headers.get("authorization", "")
        token = authorization.partition(" ")[2].strip() or request.cookies.get(self._cookie)
        if token:
            return "t:" + hashlib.sha256(token.encode()).hexdigest()[:32]
        return "ip:" + (request.client.host if request.client else "unknown")

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if request.method == "OPTIONS" or not path.startswith("/api/") or "/health" in path:
            return await call_next(request)
        window = int(time.time() // 60)
        key = f"nexus:rl:api:{self._caller(request)}:{window}"
        try:
            redis = request.app.state.redis
            async with redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, 61, nx=True)
                count, _ = await pipe.execute()
        except (RedisError, OSError) as exc:
            logger.warning("request.rate_limiter_unavailable", error_type=type(exc).__name__)
            return await call_next(request)
        if int(count) > self._limit:
            from app.core.errors import error_response  # lazy: avoids an import cycle

            response = error_response(
                request, 429, "rate_limited", "Too many requests. Please slow down."
            )
            response.headers["Retry-After"] = str(60 - int(time.time()) % 60)
            return response
        return await call_next(request)
