import logging

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.health import HealthResponse

logger = logging.getLogger("land_record.api.health")

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Liveness probe. Returns service status, version and environment.",
)
async def health_check() -> HealthResponse:
    logger.debug("health check called")
    return HealthResponse(
        status="ok",
        service="land-record-digitization",
        version=settings.app_version,
        environment=settings.app_env,
    )
