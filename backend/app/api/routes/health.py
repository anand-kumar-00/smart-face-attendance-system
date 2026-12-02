"""Health-check endpoint used to verify that the API and database are running."""

from datetime import datetime, timezone

from fastapi import APIRouter, Response

from app.core.config import settings
from app.core.database import mongo
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="API and database health")
async def health_check(response: Response) -> HealthResponse:
    database_connected = await mongo.ping()
    if not database_connected:
        response.status_code = 503
    return HealthResponse(
        status="ok" if database_connected else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database="connected" if database_connected else "disconnected",
        timestamp=datetime.now(timezone.utc),
    )
