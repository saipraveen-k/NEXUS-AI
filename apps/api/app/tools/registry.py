"""Tool specifications and the registry.

Every tool declares an action level:

* Level 0 READ      - reads authorized data. Runs automatically when allowlisted.
* Level 1 INTERNAL  - internal, reversible changes. Runs automatically only if the
                      organization explicitly enabled it; otherwise needs approval.
* Level 2 EXTERNAL  - external or sensitive effects. Always needs human approval.

Agents never get tools implicitly: a tool is usable only if it is on the
agent version's allowlist (see ``policy.py``).
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from app.core.config import Settings


class ActionLevel(IntEnum):
    READ = 0
    INTERNAL = 1
    EXTERNAL = 2


ToolKind = Literal["client", "server"]


@dataclass(frozen=True, slots=True)
class ToolContext:
    """What a client tool may touch: a tenant (RLS-scoped) session for one organization."""

    session: AsyncSession
    organization_id: uuid.UUID
    user_id: uuid.UUID
    settings: "Settings | None" = None
    # Set when executing an approved action: receivers use it to de-duplicate.
    idempotency_key: str | None = None
    task_id: uuid.UUID | None = None
    agent_name: str | None = None


ToolHandler = Callable[[ToolContext, Any], Awaitable[dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    title: str
    description: str
    category: str
    level: ActionLevel
    kind: ToolKind
    # Client tools: validated input model and handler executed by NEXUS AI.
    input_model: type[BaseModel] | None = None
    handler: ToolHandler | None = None
    # Server tools: the provider-side tool definition (executed by the model provider).
    server_definition: dict[str, Any] | None = None
    # One-line, human-readable description of a call, shown to approvers.
    summarize: Callable[[Any], str] | None = None

    def provider_definition(self) -> dict[str, Any]:
        """Definition sent to the model provider."""
        if self.kind == "server":
            assert self.server_definition is not None  # noqa: S101 - enforced in register()
            return dict(self.server_definition)
        assert self.input_model is not None  # noqa: S101
        schema = self.input_model.model_json_schema()
        schema.pop("title", None)
        # Strict tool use requires a closed schema with an explicit required list.
        schema["additionalProperties"] = False
        schema.setdefault("properties", {})
        schema["required"] = list(schema["properties"])
        return {
            "name": provider_tool_name(self.name),
            "description": self.description,
            "input_schema": schema,
            "strict": True,
        }


def provider_tool_name(name: str) -> str:
    """Tool names sent to providers cannot contain dots."""
    return name.replace(".", "__")


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> ToolSpec:
        if spec.name in self._tools:
            raise ValueError(f"Duplicate tool name: {spec.name}")
        if spec.kind == "client" and (spec.input_model is None or spec.handler is None):
            raise ValueError(f"Client tool {spec.name} needs an input model and a handler")
        if spec.kind == "server" and spec.server_definition is None:
            raise ValueError(f"Server tool {spec.name} needs a provider definition")
        self._tools[spec.name] = spec
        return spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def all(self) -> list[ToolSpec]:
        return sorted(self._tools.values(), key=lambda t: (t.category, t.level, t.name))

    def names(self) -> set[str]:
        return set(self._tools)

    def by_provider_name(self, provider_name: str) -> ToolSpec | None:
        return next(
            (t for t in self._tools.values() if provider_tool_name(t.name) == provider_name),
            None,
        )
