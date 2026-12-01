"""Action policy engine: may this agent run this tool right now?

Decisions are deterministic and computed by the backend from the tool's
declared level, the agent version's allowlist and the organization's policy.
Nothing the model says can change the outcome.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.tools.registry import ActionLevel, ToolRegistry


class Decision(StrEnum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class OrganizationActionPolicy:
    # Level 1 (internal, reversible) runs automatically only when explicitly enabled.
    auto_execute_level_1: bool = False


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    decision: Decision
    reason: str
    level: ActionLevel | None


def evaluate_tool_call(
    *,
    tool_name: str,
    allowed_tools: list[str],
    registry: ToolRegistry,
    org_policy: OrganizationActionPolicy,
) -> PolicyDecision:
    spec = registry.get(tool_name)
    if spec is None:
        return PolicyDecision(Decision.DENY, "Unknown tool.", None)
    if tool_name not in allowed_tools:
        return PolicyDecision(Decision.DENY, "Tool is not on this agent's allowlist.", spec.level)
    if spec.level == ActionLevel.READ:
        return PolicyDecision(Decision.ALLOW, "Read-only tool on the allowlist.", spec.level)
    if spec.level == ActionLevel.INTERNAL:
        if org_policy.auto_execute_level_1:
            return PolicyDecision(
                Decision.ALLOW, "Organization allows internal actions to run.", spec.level
            )
        return PolicyDecision(
            Decision.REQUIRE_APPROVAL,
            "Internal actions need approval unless the organization enables auto-run.",
            spec.level,
        )
    return PolicyDecision(
        Decision.REQUIRE_APPROVAL, "External or sensitive actions always need approval.", spec.level
    )
