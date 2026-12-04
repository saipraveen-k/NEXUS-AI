"""Integrations: catalog with honest connection status, outbound webhooks, and drafts."""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import (
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    require_role,
)
from app.core.config import Settings
from app.core.crypto import decrypt, encrypt
from app.core.errors import ConflictError, NotFoundError
from app.integrations.catalog import INTEGRATIONS, integration_status
from app.integrations.oauth import PROVIDERS
from app.integrations.webhooks import (
    WebhookDeliveryError,
    deliver,
    ensure_public_target,
    generate_secret,
    validate_url_syntax,
)
from app.models.governance import Draft, WebhookEndpoint
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.services import audit
from app.services import integrations as integration_service

router = APIRouter(tags=["integrations"])
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]

EndpointName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=2, max_length=60, pattern=r"^[A-Za-z0-9 _.-]+$"
    ),
]


class IntegrationOut(BaseModel):
    key: str
    name: str
    category: str
    description: str
    status: str  # available | connected | error | not_configured | planned
    detail: str
    connected_count: int
    # OAuth integrations: an admin can connect, reconnect or disconnect it.
    oauth: bool = False
    account_name: str | None = None
    scopes: list[str] = []
    connected_at: datetime | None = None


class WebhookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    url: str
    status: str
    last_delivery_at: datetime | None
    last_delivery_status: int | None
    created_at: datetime


class WebhookCreated(WebhookOut):
    secret: str = Field(description="Shown once. Use it to verify X-Nexus-Signature.")


class WebhookCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: EndpointName
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=2000)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class WebhookUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = (
        None
    )
    status: Annotated[str, StringConstraints(pattern="^(active|disabled)$")] | None = None


class DeliveryOut(BaseModel):
    delivered: bool
    status_code: int | None
    duration_ms: int | None
    error: str | None


class DraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    body: str
    status: str
    task_id: uuid.UUID | None
    agent_name: str | None
    created_at: datetime
    updated_at: datetime


class DraftUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    body: Annotated[str, StringConstraints(min_length=1, max_length=20_000)] | None = None
    status: Annotated[str, StringConstraints(pattern="^(draft|archived)$")] | None = None


@router.get(
    "/integrations", response_model=list[IntegrationOut], responses=error_responses(401, 404)
)
async def list_integrations(
    _org: OrgContextDep, session: OrgDbDep, settings: SettingsDep
) -> list[IntegrationOut]:
    webhook_count = int(
        await session.scalar(
            select(func.count())
            .select_from(WebhookEndpoint)
            .where(WebhookEndpoint.status == "active")
        )
        or 0
    )
    connected = await integration_service.connections(session)
    out: list[IntegrationOut] = []
    for item in INTEGRATIONS:
        connection = connected.get(item["key"])
        out.append(
            IntegrationOut(
                **{k: v for k, v in item.items() if k != "requires"},
                **integration_status(item, settings, webhook_count, connection),
                oauth=item["key"] in PROVIDERS,
                account_name=connection.account_name if connection else None,
                scopes=connection.scopes if connection else [],
                connected_at=connection.updated_at if connection else None,
            )
        )
    return out


async def _check_target(url: str, settings: Settings) -> str:
    url = validate_url_syntax(url, settings)
    await ensure_public_target(url, settings)
    return url


@router.get(
    "/integrations/webhooks", response_model=list[WebhookOut], responses=error_responses(401, 404)
)
async def list_webhooks(_org: OrgContextDep, session: OrgDbDep) -> list[WebhookOut]:
    rows = (await session.scalars(select(WebhookEndpoint).order_by(WebhookEndpoint.name))).all()
    return [WebhookOut.model_validate(r) for r in rows]


@router.post(
    "/integrations/webhooks",
    response_model=WebhookCreated,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409, 422, 503),
    summary="Add an outbound webhook endpoint (secret returned once)",
)
async def create_webhook(
    body: WebhookCreate,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> WebhookCreated:
    url = await _check_target(body.url, settings)
    secret = generate_secret()
    endpoint = WebhookEndpoint(
        organization_id=org.organization_id,
        name=body.name,
        description=body.description,
        url=url,
        secret_encrypted=encrypt(secret),
        status="active",
        created_by_id=org.principal.user_id,
    )
    try:
        async with session.begin_nested():
            session.add(endpoint)
            await session.flush()
    except IntegrityError as exc:
        raise ConflictError("An endpoint with this name already exists.") from exc
    audit.record(
        session,
        action="integration.webhook_created",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="webhook_endpoint",
        resource_id=endpoint.id,
        details={"name": endpoint.name, "host": url.split("/")[2]},
    )
    await session.commit()
    return WebhookCreated(**WebhookOut.model_validate(endpoint).model_dump(), secret=secret)


async def _get_endpoint(session: OrgDbDep, endpoint_id: uuid.UUID) -> WebhookEndpoint:
    endpoint = await session.scalar(
        select(WebhookEndpoint).where(WebhookEndpoint.id == endpoint_id)
    )
    if endpoint is None:
        raise NotFoundError("Webhook endpoint not found.")
    return endpoint


@router.patch(
    "/integrations/webhooks/{endpoint_id}",
    response_model=WebhookOut,
    responses=error_responses(401, 403, 404),
)
async def update_webhook(
    endpoint_id: uuid.UUID,
    body: WebhookUpdate,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> WebhookOut:
    endpoint = await _get_endpoint(session, endpoint_id)
    changes: dict[str, Any] = {}
    if body.description is not None:
        endpoint.description = body.description
        changes["description"] = True
    if body.status is not None and body.status != endpoint.status:
        changes["status"] = {"from": endpoint.status, "to": body.status}
        endpoint.status = body.status
    if changes:
        audit.record(
            session,
            action="integration.webhook_updated",
            ctx=ctx,
            actor_user_id=org.principal.user_id,
            organization_id=org.organization_id,
            resource_type="webhook_endpoint",
            resource_id=endpoint.id,
            details={"name": endpoint.name, "changes": changes},
        )
        await session.commit()
    return WebhookOut.model_validate(endpoint)


@router.post(
    "/integrations/webhooks/{endpoint_id}/rotate-secret",
    response_model=WebhookCreated,
    responses=error_responses(401, 403, 404, 503),
)
async def rotate_webhook_secret(
    endpoint_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> WebhookCreated:
    endpoint = await _get_endpoint(session, endpoint_id)
    secret = generate_secret()
    endpoint.secret_encrypted = encrypt(secret)
    audit.record(
        session,
        action="integration.webhook_secret_rotated",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="webhook_endpoint",
        resource_id=endpoint.id,
        details={"name": endpoint.name},
    )
    await session.commit()
    return WebhookCreated(**WebhookOut.model_validate(endpoint).model_dump(), secret=secret)


@router.post(
    "/integrations/webhooks/{endpoint_id}/test",
    response_model=DeliveryOut,
    responses=error_responses(401, 403, 404, 503),
    summary="Send a signed test event (an admin action, not an agent action)",
)
async def test_webhook(
    endpoint_id: uuid.UUID,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> DeliveryOut:
    endpoint = await _get_endpoint(session, endpoint_id)
    test_id = f"test_{uuid.uuid4().hex}"
    try:
        result = await deliver(
            url=endpoint.url,
            secret=decrypt(endpoint.secret_encrypted),
            payload={
                "event": "test",
                "id": test_id,
                "organization": {"id": str(org.organization_id)},
            },
            idempotency_key=test_id,
            settings=settings,
        )
        out = DeliveryOut(
            delivered=True,
            status_code=result.status_code,
            duration_ms=result.duration_ms,
            error=None,
        )
    except (WebhookDeliveryError, Exception) as exc:
        out = DeliveryOut(
            delivered=False,
            status_code=None,
            duration_ms=None,
            error=getattr(exc, "message", None) or str(exc),
        )
    audit.record(
        session,
        action="integration.webhook_tested",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="webhook_endpoint",
        resource_id=endpoint.id,
        details={"delivered": out.delivered, "status_code": out.status_code},
    )
    await session.commit()
    return out


@router.get("/drafts", response_model=list[DraftOut], responses=error_responses(401, 404))
async def list_drafts(
    _org: OrgContextDep,
    session: OrgDbDep,
    status_filter: Annotated[
        str, Query(alias="status", pattern="^(draft|archived|all)$")
    ] = "draft",
    kind: str | None = None,
) -> list[DraftOut]:
    query = select(Draft).order_by(Draft.created_at.desc()).limit(200)
    if status_filter != "all":
        query = query.where(Draft.status == status_filter)
    if kind:
        query = query.where(Draft.kind == kind)
    return [DraftOut.model_validate(d) for d in (await session.scalars(query)).all()]


@router.patch(
    "/drafts/{draft_id}", response_model=DraftOut, responses=error_responses(401, 403, 404)
)
async def update_draft(
    draft_id: uuid.UUID, body: DraftUpdate, _org: MemberDep, session: OrgDbDep
) -> DraftOut:
    draft = await session.scalar(select(Draft).where(Draft.id == draft_id))
    if draft is None:
        raise NotFoundError("Draft not found.")
    for field in ("title", "body", "status"):
        value = getattr(body, field)
        if value is not None:
            setattr(draft, field, value)
    await session.commit()
    return DraftOut.model_validate(draft)
