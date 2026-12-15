"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from scalar_fastapi import get_scalar_api_reference

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import db, close_db, init_db
from app.core.logging import get_logger, setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    settings = get_settings()

    # Setup logging
    setup_logging()
    logger = get_logger(__name__)

    logger.info("application_starting", version=settings.APP_VERSION, environment=settings.ENVIRONMENT)

    # Initialize database
    db.initialize()
    await init_db()

    logger.info("database_initialized")

    # Create MinIO bucket if not exists
    try:
        from minio import Minio
        minio_client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        if not minio_client.bucket_exists(settings.MINIO_BUCKET):
            minio_client.make_bucket(settings.MINIO_BUCKET)
            logger.info("minio_bucket_created", bucket=settings.MINIO_BUCKET)
    except Exception as e:
        logger.warning("minio_setup_failed", error=str(e))

    yield

    # Shutdown
    logger.info("application_shutting_down")
    await close_db()


def create_app() -> FastAPI:
    """Create FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="DevSnippet - Collaborative code snippet manager with semantic search",
        docs_url=settings.DOCS_URL if settings.ENVIRONMENT != "production" else None,
        redoc_url=settings.REDOC_URL if settings.ENVIRONMENT != "production" else None,
        openapi_url=settings.OPENAPI_URL if settings.ENVIRONMENT != "production" else None,
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=settings.CORS_ALLOW_METHODS,
        allow_headers=settings.CORS_ALLOW_HEADERS,
    )

    # Request ID middleware
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", uuid4().hex[:12])
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    # Structured logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        logger = get_logger("http")
        start_time = __import__("time").time()

        response = await call_next(request)

        duration_ms = (__import__("time").time() - start_time) * 1000
        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
            request_id=request.state.request_id,
        )

        return response

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger = get_logger("error")
        logger.exception(
            "unhandled_exception",
            path=request.url.path,
            method=request.method,
            request_id=request.state.request_id,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
                "request_id": request.state.request_id,
            },
        )

    # Include API router
    app.include_router(api_router, prefix="/api/v1")

    # Scalar API reference
    @app.get("/reference", include_in_schema=False)
    async def scalar_reference():
        return get_scalar_api_reference(
            openapi_url=app.openapi_url,
            title=f"{settings.APP_NAME} API Reference",
        )

    # Root endpoint
    @app.get("/", include_in_schema=False)
    async def root():
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "reference": "/reference",
            "health": "/api/v1/health",
        }

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level=settings.LOG_LEVEL.lower(),
    )