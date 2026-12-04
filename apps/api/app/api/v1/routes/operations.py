"""Operations Intelligence: measured health of tasks, approvals and workflows, and backlog.

Organization: X-Organization-ID. Everyone in the organization reads; nothing here writes.
Row-level security scopes every query to the organization.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import OrgContextDep, OrgDbDep
from app.schemas.errors import error_responses
from app.schemas.operations import OperationsOverview
from app.services import operations

router = APIRouter(prefix="/operations", tags=["operations"])


@router.get(
    "/overview",
    response_model=OperationsOverview,
    responses=error_responses(401, 404, 422),
    summary="Task, approval and workflow health, open backlog and rule-based findings",
)
async def read_overview(
    _org: OrgContextDep,
    session: OrgDbDep,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> OperationsOverview:
    return await operations.overview(session, days=days)
