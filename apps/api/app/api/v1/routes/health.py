from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings, get_settings
from app.schemas.errors import ErrorResponse
from app.schemas.health import LivenessResponse, ReadinessResponse
from app.services.health import DependencyHealthChecker, HealthChecker

router = APIRouter(prefix="/health", tags=["health"])


def get_health_checker(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> HealthChecker:
    return DependencyHealthChecker(
        request.app.state.db_engine,
        request.app.state.redis,
        timeout_seconds=settings.health_check_timeout_seconds,
    )


@router.get(
    "",
    response_model=LivenessResponse,
    summary="Liveness probe",
    description="Returns 200 while the API process is running. Does not touch dependencies.",
)
async def liveness(settings: Annotated[Settings, Depends(get_settings)]) -> LivenessResponse:
    return LivenessResponse(
        service=settings.app_name,
        version=settings.version,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description=(
        "Checks PostgreSQL, the pgvector extension and Redis. "
        "Returns 200 when every component is healthy, otherwise 503 with per-component detail."
    ),
    responses={503: {"model": ReadinessResponse}, 500: {"model": ErrorResponse}},
)
async def readiness(
    response: Response, checker: Annotated[HealthChecker, Depends(get_health_checker)]
) -> ReadinessResponse:
    components = await checker.check()
    ready = all(c.status == "ok" for c in components)
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    response.headers["Cache-Control"] = "no-store"
    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        checked_at=datetime.now(UTC),
        components=components,
    )
