"""Request context middleware: request IDs and structured access logging."""

import re
import time
import uuid

import structlog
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
