from fastapi import APIRouter

from app.api.v1.routes import (
    agents,
    ai,
    approvals,
    audit_logs,
    auth,
    connections,
    crm,
    executive,
    finance,
    health,
    integrations,
    intelligence,
    knowledge,
    marketing,
    operations,
    organizations,
    tasks,
    team,
    users,
    workflows,
)

API_V1_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_V1_PREFIX)
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(audit_logs.router)
api_router.include_router(ai.router)
api_router.include_router(intelligence.router)
api_router.include_router(agents.router)
api_router.include_router(tasks.router)
api_router.include_router(approvals.router)
api_router.include_router(integrations.router)
api_router.include_router(connections.router)
api_router.include_router(team.router)
api_router.include_router(workflows.router)
api_router.include_router(crm.router)
api_router.include_router(knowledge.router)
api_router.include_router(finance.router)
api_router.include_router(marketing.router)
api_router.include_router(operations.router)
api_router.include_router(executive.router)
