from pydantic import BaseModel

from app.agents.templates import AgentType


class PackAgentOut(BaseModel):
    type: AgentType
    name: str


class PackWorkflowOut(BaseModel):
    name: str
    description: str
    steps: int


class IndustryPackOut(BaseModel):
    key: str
    name: str
    description: str
    agents: list[PackAgentOut]
    workflows: list[PackWorkflowOut]


class PackApplied(BaseModel):
    """What applying a pack did. Existing agents with the same name are reused, and
    workflows whose name is already taken are left alone."""

    agents_created: list[str]
    agents_reused: list[str]
    workflows_created: list[str]
    workflows_skipped: list[str]
