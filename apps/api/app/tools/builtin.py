"""Built-in tools available today.

Only tools that actually work are registered. CRM and knowledge tools live in
``business.py``; Google Workspace, Microsoft 365 and Slack tools in ``google.py``,
``microsoft.py`` and ``slack.py``
(they need an admin to connect the account first).
"""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.crypto import decrypt
from app.integrations.webhooks import WebhookDeliveryError, deliver
from app.models.governance import Draft, WebhookEndpoint
from app.models.organization import Organization
from app.services import organizations as org_service
from app.tools.business import register_business_tools
from app.tools.executive import register_executive_tools
from app.tools.finance import register_finance_tools
from app.tools.google import register_google_tools
from app.tools.marketing import register_marketing_tools
from app.tools.microsoft import register_microsoft_tools
from app.tools.operations import register_operations_tools
from app.tools.registry import ActionLevel, ToolContext, ToolRegistry, ToolSpec
from app.tools.slack import register_slack_tools


class ToolExecutionError(Exception):
    """A tool could not complete; the message is safe to show to users and models."""


class _NoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


async def _get_organization(ctx: ToolContext, _args: _NoInput) -> dict[str, Any]:
    org = await org_service.get_organization(ctx.session, ctx.organization_id)
    return {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "created_at": org.created_at.isoformat(),
    }


async def _list_members(ctx: ToolContext, _args: _NoInput) -> dict[str, Any]:
    members = await org_service.list_members(ctx.session, ctx.organization_id)
    return {
        "members": [{"name": m.full_name, "email": m.email, "role": m.role.value} for m in members]
    }


class _DraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["email", "social_post", "note", "report"]
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20_000)


async def _create_draft(ctx: ToolContext, args: _DraftInput) -> dict[str, Any]:
    draft = Draft(
        organization_id=ctx.organization_id,
        kind=args.kind,
        title=args.title,
        body=args.body,
        status="draft",
        task_id=ctx.task_id,
        agent_name=ctx.agent_name,
        created_by_id=ctx.user_id,
    )
    ctx.session.add(draft)
    await ctx.session.commit()
    return {"draft_id": str(draft.id), "title": draft.title, "status": "saved as draft"}


class _WebhookInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(min_length=1, max_length=60, description="Name of a configured endpoint.")
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=10_000)


async def _send_webhook(ctx: ToolContext, args: _WebhookInput) -> dict[str, Any]:
    # Level 2: only ever executed from an approved request, which supplies the key.
    if ctx.idempotency_key is None or ctx.settings is None:
        raise ToolExecutionError("External messages can only be sent from an approved request.")
    endpoint = await ctx.session.scalar(
        select(WebhookEndpoint).where(
            WebhookEndpoint.name == args.endpoint, WebhookEndpoint.status == "active"
        )
    )
    if endpoint is None:
        raise ToolExecutionError(f"No active webhook endpoint named {args.endpoint!r}.")
    org_name = await ctx.session.scalar(
        select(Organization.name).where(Organization.id == ctx.organization_id)
    )
    try:
        result = await deliver(
            url=endpoint.url,
            secret=decrypt(endpoint.secret_encrypted),
            payload={
                "event": "agent.message",
                "id": ctx.idempotency_key,
                "organization": {"id": str(ctx.organization_id), "name": org_name},
                "subject": args.subject,
                "message": args.message,
                "sent_at": datetime.now(UTC).isoformat(),
            },
            idempotency_key=ctx.idempotency_key,
            settings=ctx.settings,
        )
    except WebhookDeliveryError as exc:
        endpoint.last_delivery_at = datetime.now(UTC)
        endpoint.last_delivery_status = None
        await ctx.session.commit()
        raise ToolExecutionError(str(exc)) from exc
    endpoint.last_delivery_at = datetime.now(UTC)
    endpoint.last_delivery_status = result.status_code
    await ctx.session.commit()
    return {
        "delivered": True,
        "endpoint": endpoint.name,
        "status_code": result.status_code,
        "duration_ms": result.duration_ms,
    }


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="workspace.get_organization",
            title="Read organization profile",
            description="Returns the organization's name, URL slug and creation date.",
            category="Workspace",
            level=ActionLevel.READ,
            kind="client",
            input_model=_NoInput,
            handler=_get_organization,
        )
    )
    registry.register(
        ToolSpec(
            name="workspace.list_members",
            title="List team members",
            description="Returns the organization's members with their names, emails and roles.",
            category="Workspace",
            level=ActionLevel.READ,
            kind="client",
            input_model=_NoInput,
            handler=_list_members,
        )
    )
    registry.register(
        ToolSpec(
            name="web.search",
            title="Web search",
            description="Searches the public web and returns results with sources. Run by Claude.",
            category="Research",
            level=ActionLevel.READ,
            kind="server",
            server_definition={"type": "web_search_20260209", "name": "web_search", "max_uses": 5},
        )
    )
    registry.register(
        ToolSpec(
            name="web.fetch",
            title="Read web page",
            description=(
                "Fetches the content of a public URL that already appears in the conversation. "
                "Run by Claude."
            ),
            category="Research",
            level=ActionLevel.READ,
            kind="server",
            server_definition={"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 5},
        )
    )
    registry.register(
        ToolSpec(
            name="drafts.create",
            title="Save a draft",
            description=(
                "Saves an internal draft (email, social post, note or report) for a person to "
                "review. Nothing is sent or published."
            ),
            category="Workspace",
            level=ActionLevel.INTERNAL,
            kind="client",
            input_model=_DraftInput,
            handler=_create_draft,
            summarize=lambda a: f"Save {a.kind.replace('_', ' ')} draft: {a.title}",
        )
    )
    registry.register(
        ToolSpec(
            name="webhook.send",
            title="Send to webhook",
            description=(
                "Sends a message to one of the organization's configured webhook endpoints "
                "(for example a Slack or Zapier hook). Always requires human approval."
            ),
            category="Integrations",
            level=ActionLevel.EXTERNAL,
            kind="client",
            input_model=_WebhookInput,
            handler=_send_webhook,
            summarize=lambda a: f'Send "{a.subject}" to webhook {a.endpoint}',
        )
    )
    register_business_tools(registry)
    register_finance_tools(registry)
    register_marketing_tools(registry)
    register_operations_tools(registry)
    register_executive_tools(registry)
    register_google_tools(registry)
    register_microsoft_tools(registry)
    register_slack_tools(registry)
    return registry


TOOLS = build_registry()
