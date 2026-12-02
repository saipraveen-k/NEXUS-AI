from fastapi import APIRouter

from app.api.v1.routes import (
    agents,
    ai,
    approvals,
    audit_logs,
    auth,
    health,
    integrations,
    organizations,
    tasks,
    team,
    users,
)

API_V1_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_V1_PREFIX)
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(audit_logs.router)
api_router.include_router(ai.router)
api_router.include_router(agents.router)
api_router.include_router(tasks.router)
api_router.include_router(approvals.router)
api_router.include_router(integrations.router)
api_router.include_router(team.router)
