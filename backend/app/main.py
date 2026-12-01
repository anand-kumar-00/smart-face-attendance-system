"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.database import mongo
from app.api.routes.attendance import ensure_indexes
from app.middleware.rate_limit import SensitiveRateLimitMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    template_dir = settings.resolved_face_template_dir
    template_dir.mkdir(parents=True, exist_ok=True)
    try:
        template_dir.chmod(0o700)
    except OSError:
        # Windows deployment permissions are controlled by filesystem ACLs.
        pass
    await mongo.connect()
    if await mongo.ping():
        await ensure_indexes()
    yield
    await mongo.close()


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url=f"{settings.api_prefix}/docs" if settings.app_env != "production" or settings.enable_api_docs else None,
        redoc_url=f"{settings.api_prefix}/redoc" if settings.app_env != "production" or settings.enable_api_docs else None,
        openapi_url=f"{settings.api_prefix}/openapi.json" if settings.app_env != "production" or settings.enable_api_docs else None,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.add_middleware(SensitiveRateLimitMiddleware)

    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        return response
    application.include_router(api_router, prefix=settings.api_prefix)
    return application


app = create_app()
