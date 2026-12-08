"""OAuth connections (Google Workspace, Microsoft 365, Slack, HubSpot, QuickBooks), imports.

Admins connect, disconnect and start imports; any member can read the import history.
Connecting returns the provider's authorization URL; the
provider sends the browser back to the callback, which checks the single-use state, that the
same signed-in admin started it, exchanges the code, stores the tokens encrypted and
redirects to the web app's Integrations page with a short result code.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict

from app.api.deps import (
    FactoryDep,
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    get_principal,
    get_redis,
    require_role,
    resolve_org_context,
)
from app.core.config import Settings
from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.db.session import tenant_session
from app.integrations import oauth
from app.integrations.oauth import ProviderError
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.sync_schedules import SyncScheduleIn, SyncScheduleOut
from app.services import imports, sync_schedules
from app.services import integrations as service

router = APIRouter(prefix="/integrations", tags=["integrations"])
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
log = get_logger("nexus.integrations")


class ConnectOut(BaseModel):
    authorize_url: str


class DisconnectOut(BaseModel):
    revoked_by_provider: bool


class SyncRunOut(BaseModel):
    id: uuid.UUID
    provider: str
    status: str
    params: dict[str, Any]
    stats: dict[str, Any]
    error: str | None
    started_by: str | None
    started_at: datetime
    finished_at: datetime
    duration_seconds: int


class QuickBooksImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date
    end: date


IMPORT_PROVIDERS = ("hubspot", "quickbooks")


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
    realm_id: Annotated[str | None, Query(alias="realmId", max_length=40)] = None,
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
        grant = await oauth.exchange_code(
            spec, settings, code=code, verifier=pending.verifier, realm_id=realm_id
        )
    except ProviderError as exc:
        log.warning("integration.connect_failed", provider=provider, reason=exc.message)
        return _back(settings, provider=provider, error="provider")
    missing = [s for s in spec.scopes if s not in grant.scopes and s not in oauth.IMPLICIT_SCOPES]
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


@router.post(
    "/hubspot/sync",
    response_model=SyncRunOut,
    responses=error_responses(401, 403, 404),
    summary="Import HubSpot contacts and deals into the CRM (adds and fills, never overwrites)",
)
async def sync_hubspot(
    org: AdminDep, settings: SettingsDep, factory: FactoryDep, ctx: RequestContextDep
) -> SyncRunOut:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        run = await imports.import_hubspot(session, org=org, settings=settings, ctx=ctx)
        return SyncRunOut(**await imports.describe(session, run))


@router.post(
    "/quickbooks/sync",
    response_model=SyncRunOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Import QuickBooks payments, sales receipts and expenses into the Finance ledger",
)
async def sync_quickbooks(
    body: QuickBooksImportIn,
    org: AdminDep,
    settings: SettingsDep,
    factory: FactoryDep,
    ctx: RequestContextDep,
) -> SyncRunOut:
    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=org.organization_id
    ) as session:
        run = await imports.import_quickbooks(
            session, org=org, settings=settings, ctx=ctx, start=body.start, end=body.end
        )
        return SyncRunOut(**await imports.describe(session, run))


@router.get(
    "/{provider}/syncs",
    response_model=list[SyncRunOut],
    responses=error_responses(401, 404),
    summary="Recent import runs (newest first)",
)
async def list_syncs(provider: str, _org: OrgContextDep, session: OrgDbDep) -> list[SyncRunOut]:
    if provider not in IMPORT_PROVIDERS:
        raise NotFoundError("Unknown import source.")
    return [SyncRunOut(**run) for run in await imports.list_runs(session, provider)]


@router.get(
    "/{provider}/schedule",
    response_model=SyncScheduleOut | None,
    responses=error_responses(401, 404),
    summary="The recurring import schedule (null when none is set)",
)
async def read_sync_schedule(
    provider: str, _org: OrgContextDep, session: OrgDbDep
) -> SyncScheduleOut | None:
    return await sync_schedules.get_schedule(session, provider)


@router.put(
    "/{provider}/schedule",
    response_model=SyncScheduleOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Run this import every few hours, as you (admins)",
    description=(
        "Saving makes you the admin the imports run as. Each run is recorded in the import "
        "history like a manual one. If you stop being an admin, the schedule switches off."
    ),
)
async def save_sync_schedule(
    provider: str,
    body: SyncScheduleIn,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> SyncScheduleOut:
    return await sync_schedules.save_schedule(
        session, org=org, provider=provider, data=body, ctx=ctx
    )


@router.delete(
    "/{provider}/schedule",
    status_code=204,
    responses=error_responses(401, 403, 404),
    summary="Stop the recurring import (admins)",
)
async def delete_sync_schedule(
    provider: str, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> None:
    await sync_schedules.delete_schedule(session, org=org, provider=provider, ctx=ctx)
