import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status

from app.api.deps import (
    FactoryDep,
    PrincipalDep,
    RequestContextDep,
    SettingsDep,
    get_rate_limiter,
)
from app.core import mailer
from app.core.cookies import ACCESS_COOKIE, REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.core.errors import ConflictError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import tenant_session
from app.schemas.auth import (
    AuthOptions,
    AuthResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MfaCodeRequest,
    MfaLoginRequest,
    MfaManageRequest,
    MfaRequired,
    MfaSetupResponse,
    PasswordConfirmation,
    RecoveryCodes,
    RegisterRequest,
    ResetPasswordRequest,
    SessionOut,
    SessionsRevoked,
    VerificationSent,
    VerifyEmailRequest,
)
from app.schemas.errors import error_responses
from app.services import users as user_service
from app.services.auth import AuthService, IssuedTokens, MfaChallenge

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


@router.post(
    "/login",
    response_model=AuthResponse | MfaRequired,
    responses=_ERRORS,
    summary="Sign in (may ask for a two-factor code)",
)
async def login(
    body: LoginRequest,
    response: Response,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    factory: FactoryDep,
    settings: SettingsDep,
) -> AuthResponse | MfaRequired:
    result = await service.login(email=body.email, password=body.password, ctx=ctx)
    if isinstance(result, MfaChallenge):
        response.headers["Cache-Control"] = "no-store"
        return MfaRequired(
            challenge_token=result.token, expires_in_seconds=result.expires_in_seconds
        )
    return await _respond(response, result, factory, settings)


@router.post(
    "/login/mfa",
    response_model=AuthResponse,
    responses=error_responses(400, 401, 429, 503),
    summary="Finish signing in with an authenticator or recovery code",
)
async def login_mfa(
    body: MfaLoginRequest,
    response: Response,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    factory: FactoryDep,
    settings: SettingsDep,
) -> AuthResponse:
    tokens = await service.complete_mfa_login(
        challenge=body.challenge_token, code=body.code, ctx=ctx
    )
    return await _respond(response, tokens, factory, settings)


@router.post(
    "/mfa/setup",
    response_model=MfaSetupResponse,
    responses=error_responses(400, 401, 409, 429, 503),
    summary="Start two-factor setup: a new authenticator secret (not active until confirmed)",
)
async def mfa_setup(
    body: PasswordConfirmation,
    response: Response,
    principal: PrincipalDep,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> MfaSetupResponse:
    setup = await service.start_mfa_setup(
        user_id=principal.user_id, password=body.password, ctx=ctx
    )
    response.headers["Cache-Control"] = "no-store"
    return MfaSetupResponse(secret=setup.secret, otpauth_uri=setup.otpauth_uri)


@router.post(
    "/mfa/enable",
    response_model=RecoveryCodes,
    responses=error_responses(400, 401, 409, 429, 503),
    summary="Confirm setup with a code; turns two-factor sign-in on",
)
async def mfa_enable(
    body: MfaCodeRequest,
    response: Response,
    principal: PrincipalDep,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> RecoveryCodes:
    codes = await service.enable_mfa(user_id=principal.user_id, code=body.code, ctx=ctx)
    response.headers["Cache-Control"] = "no-store"
    return RecoveryCodes(recovery_codes=codes)


@router.post(
    "/mfa/disable",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(400, 401, 409, 429, 503),
    summary="Turn two-factor sign-in off (password and a code required)",
)
async def mfa_disable(
    body: MfaManageRequest, principal: PrincipalDep, service: AuthServiceDep, ctx: RequestContextDep
) -> Response:
    await service.disable_mfa(
        user_id=principal.user_id, password=body.password, code=body.code, ctx=ctx
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/mfa/recovery-codes",
    response_model=RecoveryCodes,
    responses=error_responses(400, 401, 409, 429, 503),
    summary="Replace the recovery codes (the old ones stop working)",
)
async def mfa_recovery_codes(
    body: MfaManageRequest,
    response: Response,
    principal: PrincipalDep,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> RecoveryCodes:
    codes = await service.regenerate_recovery_codes(
        user_id=principal.user_id, password=body.password, code=body.code, ctx=ctx
    )
    response.headers["Cache-Control"] = "no-store"
    return RecoveryCodes(recovery_codes=codes)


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
                access,
                secret=settings.jwt_secret.get_secret_value(),
                issuer=settings.jwt_issuer,
                previous_secrets=settings.jwt_previous_secret_values,
            ).session_id
        except InvalidTokenError:
            session_id = None
    await service.logout(
        session_id=session_id, refresh_token=request.cookies.get(REFRESH_COOKIE), ctx=ctx
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response, settings=settings)
    return response


@router.get("/options", response_model=AuthOptions, summary="What this server supports")
async def options(settings: SettingsDep) -> AuthOptions:
    return AuthOptions(
        registration_open=settings.allow_registration,
        email_delivery=mailer.delivery_mode(settings),
        email_verification_required=settings.require_email_verification,
    )


@router.post(
    "/verify-email",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(400),
    summary="Confirm an email address with the link token",
)
async def verify_email(
    body: VerifyEmailRequest, service: AuthServiceDep, ctx: RequestContextDep
) -> Response:
    await service.verify_email(token=body.token, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/verify-email/resend",
    response_model=VerificationSent,
    responses=error_responses(401, 409, 429, 503),
    summary="Send a new verification link to the signed-in user",
)
async def resend_verification(
    principal: PrincipalDep, service: AuthServiceDep, ctx: RequestContextDep
) -> VerificationSent:
    sent = await service.resend_verification(user_id=principal.user_id, ctx=ctx)
    return VerificationSent(sent=sent)


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=error_responses(429, 503),
    summary="Email a password reset link (same answer whether or not the account exists)",
)
async def forgot_password(
    body: ForgotPasswordRequest,
    background: BackgroundTasks,
    service: AuthServiceDep,
    ctx: RequestContextDep,
    settings: SettingsDep,
) -> Response:
    email = await service.forgot_password(email=body.email, ctx=ctx)
    if email is not None:
        # Sent after the response so its timing doesn't reveal whether the account exists.
        background.add_task(mailer.send, settings, email)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(400),
    summary="Set a new password with the link token; signs out every device",
)
async def reset_password(
    body: ResetPasswordRequest, service: AuthServiceDep, ctx: RequestContextDep
) -> Response:
    await service.reset_password(token=body.token, password=body.password, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password/change",
    response_model=ChangePasswordResponse,
    responses=error_responses(400, 401, 429, 503),
    summary="Change the password; signs out every other device",
)
async def change_password(
    body: ChangePasswordRequest,
    principal: PrincipalDep,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> ChangePasswordResponse:
    count = await service.change_password(
        user_id=principal.user_id,
        session_id=principal.session_id,
        current_password=body.current_password,
        new_password=body.password,
        ctx=ctx,
    )
    return ChangePasswordResponse(other_sessions_signed_out=count)


@router.get(
    "/sessions",
    response_model=list[SessionOut],
    responses=error_responses(401),
    summary="Your signed-in devices",
)
async def list_sessions(
    principal: PrincipalDep, service: AuthServiceDep, response: Response
) -> list[SessionOut]:
    response.headers["Cache-Control"] = "no-store"
    return await service.list_sessions(
        user_id=principal.user_id, current_session_id=principal.session_id
    )


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404, 409),
    summary="Sign out one of your other devices",
)
async def revoke_session(
    session_id: uuid.UUID,
    principal: PrincipalDep,
    service: AuthServiceDep,
    ctx: RequestContextDep,
) -> None:
    if session_id == principal.session_id:
        raise ConflictError("This is the device you're using. Use Sign out instead.")
    await service.revoke_session(user_id=principal.user_id, session_id=session_id, ctx=ctx)


@router.post(
    "/sessions/revoke-others",
    response_model=SessionsRevoked,
    responses=error_responses(401),
    summary="Sign out every device except this one",
)
async def revoke_other_sessions(
    principal: PrincipalDep, service: AuthServiceDep, ctx: RequestContextDep
) -> SessionsRevoked:
    count = await service.revoke_other_sessions(
        user_id=principal.user_id, keep=principal.session_id, ctx=ctx
    )
    return SessionsRevoked(sessions_signed_out=count)
