"""Auth cookie contract. Names are mirrored in packages/shared-types (AUTH_COOKIES)."""

from datetime import UTC, datetime

from starlette.responses import Response

from app.core.config import Settings

ACCESS_COOKIE = "nexus_access"
REFRESH_COOKIE = "nexus_refresh"


def set_auth_cookies(
    response: Response,
    *,
    settings: Settings,
    access_token: str,
    refresh_token: str,
    refresh_expires_at: datetime,
) -> None:
    secure = settings.secure_cookies
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.access_token_ttl_seconds,
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        # Cookie formatting requires tzinfo to be exactly UTC (DB values carry an offset).
        expires=refresh_expires_at.astimezone(UTC),
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        response.delete_cookie(
            name, path="/", secure=settings.secure_cookies, httponly=True, samesite="lax"
        )
