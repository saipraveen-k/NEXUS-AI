from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import (
    FactoryDep,
    RequestContextDep,
    SettingsDep,
    get_rate_limiter,
)
from app.core.cookies import ACCESS_COOKIE, REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.core.errors import UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import tenant_session
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest
from app.schemas.errors import error_responses
from app.services import users as user_service
from app.services.auth import AuthService, IssuedTokens

router = APIRouter(prefix="/auth", tags=["auth"])

_ERRORS = error_responses(401, 403, 429, 503)


def get_auth_service(
    factory: FactoryDep,
    settings: SettingsDep,
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> AuthService:
    return AuthService(factory, settings, limiter)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def _respond(
    response: Response, tokens: IssuedTokens, factory: FactoryDep, settings: SettingsDep
) -> AuthResponse:
    set_auth_cookies(
        response,
        settings=settings,
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        refresh_expires_at=tokens.refresh_expires_at,
    )
    response.headers["Cache-Control"] = "no-store"
    async with tenant_session(factory, user_id=tokens.user_id) as session:
        me = await user_service.get_me(session, tokens.user_id)
    return AuthResponse(user=me)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**_ERRORS, **error_responses(409)},
    summary="Create an account and sign in",
)
async def register(
    body: RegisterRequest,
    response: Response,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    factory: FactoryDep,
    settings: SettingsDep,
) -> AuthResponse:
    tokens = await service.register(
        email=body.email, password=body.password, full_name=body.full_name, ctx=ctx
    )
    return await _respond(response, tokens, factory, settings)


@router.post("/login", response_model=AuthResponse, responses=_ERRORS, summary="Sign in")
async def login(
    body: LoginRequest,
    response: Response,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    factory: FactoryDep,
    settings: SettingsDep,
) -> AuthResponse:
    tokens = await service.login(email=body.email, password=body.password, ctx=ctx)
    return await _respond(response, tokens, factory, settings)


@router.post(
    "/refresh",
    response_model=AuthResponse,
    responses=_ERRORS,
    summary="Rotate the refresh token and issue a new access token",
)
async def refresh(
    request: Request,
    response: Response,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    factory: FactoryDep,
    settings: SettingsDep,
) -> AuthResponse:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise UnauthorizedError("Your session is invalid or has expired.")
    # On failure the 401 propagates; the web layer clears stale cookies.
    tokens = await service.refresh(refresh_token=token, ctx=ctx)
    return await _respond(response, tokens, factory, settings)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out this device",
    response_class=Response,
)
async def logout(
    request: Request, service: AuthServiceDep, ctx: RequestContextDep, settings: SettingsDep
) -> Response:
    session_id = None
    access = request.cookies.get(ACCESS_COOKIE)
    if access:
        try:
            session_id = decode_access_token(
                access, secret=settings.jwt_secret.get_secret_value(), issuer=settings.jwt_issuer
            ).session_id
        except InvalidTokenError:
            session_id = None
    await service.logout(
        session_id=session_id, refresh_token=request.cookies.get(REFRESH_COOKIE), ctx=ctx
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response, settings=settings)
    return response
