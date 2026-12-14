"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from secrets import token_hex

import bcrypt
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.database import mongo
from app.api.routes.attendance import ensure_indexes
from app.services.face_recognition import face_recognition
from app.middleware.csrf import csrf_protection
from app.middleware.rate_limit import SensitiveRateLimitMiddleware, rate_limiter
from app.api.routes.locations import ensure_location_indexes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


async def _bootstrap_configured_admin() -> None:
    if not settings.admin_email or not settings.admin_password:
        return

    email = settings.admin_email.strip().lower()
    users = mongo.database["users"]
    existing = await users.find_one({"email": email})
    if existing is not None:
        if existing.get("role") != "admin":
            raise RuntimeError("ADMIN_EMAIL already belongs to a non-administrator account")
        return

    await users.insert_one({
        "id": token_hex(16),
        "name": settings.admin_name.strip(),
        "email": email,
        "role": "admin",
        "password_hash": bcrypt.hashpw(
            settings.admin_password.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("ascii"),
        "token_version": 0,
        "created_at": datetime.now(timezone.utc),
    })
    logging.getLogger(__name__).info("Bootstrapped configured MongoDB administrator")


async def _load_face_templates() -> None:
    templates = mongo.database["face_templates"]
    await templates.create_index("owner_id", name="face_templates_owner_id")
    await templates.create_index("created_at", name="face_templates_created_at")
    documents = await templates.find(
        {},
        {"student_id": 1, "owner_id": 1, "face": 1},
    ).to_list(length=None)
    face_recognition.load_templates(documents)
    template_student_ids = {template["student_id"] for template in documents}
    registered_students = await mongo.database["students"].find(
        {"faceRegistered": True},
        {"id": 1},
    ).to_list(length=None)
    stale_student_ids = [
        student["id"]
        for student in registered_students
        if student["id"] not in template_student_ids
    ]
    if stale_student_ids:
        await mongo.database["students"].update_many(
            {"id": {"$in": stale_student_ids}, "faceRegistered": True},
            {"$set": {"faceRegistered": False}, "$unset": {
                "faceConsentAt": "",
                "faceConsentVersion": "",
            }},
        )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await mongo.connect()
    try:
        await rate_limiter.connect()
        await ensure_indexes()
        await ensure_location_indexes()
        await _load_face_templates()
        await _bootstrap_configured_admin()
        yield
    finally:
        try:
            await rate_limiter.close()
        finally:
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

    application.add_middleware(SensitiveRateLimitMiddleware)

    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=(self)"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        return response

    application.middleware("http")(csrf_protection)
    # Register CORS last so it wraps CSRF and rate-limit rejections as well.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )
    application.include_router(api_router, prefix=settings.api_prefix)
    return application


app = create_app()
