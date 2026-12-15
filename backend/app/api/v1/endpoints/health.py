"""Health check endpoints."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import db, get_db
from app.core.logging import get_logger
from app.schemas.common import HealthCheckResponse

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health check",
    description="Check service health and dependencies",
)
async def health_check(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> HealthCheckResponse:
    """Comprehensive health check."""
    settings = get_settings()
    request_id = request.headers.get("X-Request-ID", uuid4().hex[:8])
    checks = {}
    overall_status = "healthy"

    # Database check
    try:
        result = await session.execute(text("SELECT 1"))
        result.scalar()
        checks["database"] = {"status": "healthy", "latency_ms": 0}
    except Exception as e:
        logger.error("health_check_db_failed", error=str(e), request_id=request_id)
        checks["database"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"

    # Redis check
    try:
        import redis.asyncio as redis
        redis_client = redis.from_url(str(settings.REDIS_URL))
        await redis_client.ping()
        await redis_client.close()
        checks["redis"] = {"status": "healthy"}
    except Exception as e:
        logger.error("health_check_redis_failed", error=str(e), request_id=request_id)
        checks["redis"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"

    # MinIO check
    try:
        from minio import Minio
        minio_client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        buckets = minio_client.list_buckets()
        checks["minio"] = {"status": "healthy", "buckets": len(buckets)}
    except Exception as e:
        logger.error("health_check_minio_failed", error=str(e), request_id=request_id)
        checks["minio"] = {"status": "unhealthy", "error": str(e)}
        overall_status = "degraded"

    return HealthCheckResponse(
        status=overall_status,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        checks=checks,
    )


@router.get(
    "/health/live",
    summary="Liveness probe",
    description="Kubernetes liveness probe endpoint",
)
async def liveness() -> dict:
    """Liveness probe - always returns OK if process is running."""
    return {"status": "alive"}


@router.get(
    "/health/ready",
    summary="Readiness probe",
    description="Kubernetes readiness probe endpoint",
)
async def readiness(
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Readiness probe - checks if service can handle requests."""
    try:
        await session.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        return {"status": "not ready"}