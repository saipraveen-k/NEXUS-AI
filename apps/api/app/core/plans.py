"""Plans and their limits.

Limits are enforced by the API (never only in the browser). Counts come from the database at
the moment of the action; model usage is the sum of recorded provider token counts for the
current calendar month (UTC). Online billing isn't connected: an operator changes an
organization's plan with ``python -m app.cli set-plan``.
"""

import enum
from dataclasses import asdict, dataclass


class Plan(enum.StrEnum):
    FREE = "free"
    TEAM = "team"
    BUSINESS = "business"


@dataclass(frozen=True, slots=True)
class PlanLimits:
    members: int  # members plus pending invitations
    agents: int
    workflows: int
    documents: int
    monthly_tokens: int  # model input + output tokens per calendar month (UTC)

    def as_dict(self) -> dict[str, int]:
        return asdict(self)


PLAN_LABELS: dict[Plan, str] = {Plan.FREE: "Free", Plan.TEAM: "Team", Plan.BUSINESS: "Business"}

PLAN_LIMITS: dict[Plan, PlanLimits] = {
    Plan.FREE: PlanLimits(
        members=5, agents=10, workflows=10, documents=100, monthly_tokens=1_000_000
    ),
    Plan.TEAM: PlanLimits(
        members=50, agents=100, workflows=200, documents=5_000, monthly_tokens=25_000_000
    ),
    Plan.BUSINESS: PlanLimits(
        members=500, agents=1_000, workflows=2_000, documents=50_000, monthly_tokens=250_000_000
    ),
}
