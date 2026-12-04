"""OAuth connections (Google Workspace, Slack).

Admins connect and disconnect. Connecting returns the provider's authorization URL; the
provider sends the browser back to the callback, which checks the single-use state, that the
same signed-in admin started it, exchanges the code, stores the tokens encrypted and
redirects to the web app's Integrations page with a short result code.
"""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.api.deps import (
    FactoryDep,
    OrgContext,
    RequestContextDep,
    SettingsDep,
    get_principal,
    get_redis,
    require_role,
    resolve_org_context,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.session import tenant_session
from app.integrations import oauth
from app.integrations.oauth import ProviderError
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.services import integrations as service

router = APIRouter(prefix="/integrations", tags=["integrations"])
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
log = get_logger("nexus.integrations")


class ConnectOut(BaseModel):
    authorize_url: str


class DisconnectOut(BaseModel):
    revoked_by_provider: bool


@router.post(
    "/{provider}/connect",
    response_model=ConnectOut,
    responses=error_responses(401, 403, 404, 409, 503),
    summary="Start connecting (returns the provider's authorization URL)",
)
async def connect(
    provider: str,
    org: AdminDep,
    settings: SettingsDep,
    request: Request,
) -> ConnectOut:
    redis = get_redis(request)
    url = await service.start_connect(
        redis, provider=service.get_provider(provider), org=org, settings=settings
    )
    return ConnectOut(authorize_url=url)


def _back(settings: Settings, **params: str) -> RedirectResponse:
    target = f"{settings.public_web_url.rstrip('/')}/integrations?{urlencode(params)}"
    return RedirectResponse(target, status_code=303)


@router.get(
    "/oauth/{provider}/callback",
    include_in_schema=False,
)
async def callback(
    provider: str,
    request: Request,
    settings: SettingsDep,
    factory: FactoryDep,
    ctx: RequestContextDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    pending = await service.consume_state(get_redis(request), state or "")
    if pending is None or pending.provider != provider:
        return _back(settings, error="invalid_state")
    if error or not code:
        return _back(settings, provider=provider, error="denied")
    try:
        principal = await get_principal(request, settings, factory)
    except AppError:
        return _back(settings, provider=provider, error="signed_out")
    if principal.user_id != pending.user_id:
        return _back(settings, provider=provider, error="invalid_state")
    try:
        org = await resolve_org_context(factory, principal, pending.organization_id)
    except AppError:
        return _back(settings, provider=provider, error="forbidden")
    if not org.role.at_least(MembershipRole.ADMIN):
        return _back(settings, provider=provider, error="forbidden")

    spec = service.get_provider(provider)
    try:
        grant = await oauth.exchange_code(spec, settings, code=code, verifier=pending.verifier)
    except ProviderError as exc:
        log.warning("integration.connect_failed", provider=provider, reason=exc.message)
        return _back(settings, provider=provider, error="provider")
    missing = [s for s in spec.scopes if s not in grant.scopes and s not in ("openid", "email")]
    async with tenant_session(
        factory, user_id=principal.user_id, organization_id=org.organization_id
    ) as session:
        await service.save_connection(session, provider=spec, grant=grant, org=org, ctx=ctx)
    if missing:
        return _back(settings, connected=provider, partial="1")
    return _back(settings, connected=provider)


@router.delete(
    "/{provider}",
    response_model=DisconnectOut,
    responses=error_responses(401, 403, 404),
    summary="Disconnect: delete the stored tokens and ask the provider to revoke them",
)
async def disconnect(
    provider: str,
    org: AdminDep,
    settings: SettingsDep,
    factory: FactoryDep,
    ctx: RequestContextDep,
) -> DisconnectOut:
    spec = service.get_provider(provider)
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        revoked = await service.disconnect(
            session, provider=spec, org=org, settings=settings, ctx=ctx
        )
    return DisconnectOut(revoked_by_provider=revoked)
