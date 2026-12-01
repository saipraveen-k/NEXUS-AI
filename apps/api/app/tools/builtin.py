"""Built-in tools available today.

Only tools that actually work are registered. Integrations (email, calendar,
CRM, accounting) add their tools when they ship.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict

from app.services import organizations as org_service
from app.tools.registry import ActionLevel, ToolContext, ToolRegistry, ToolSpec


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
    return registry


TOOLS = build_registry()
