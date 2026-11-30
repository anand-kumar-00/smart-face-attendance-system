"""Collects every route module into a single router mounted under /api."""

from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.routes import attendance, faces, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(faces.router)
api_router.include_router(auth_router)
api_router.include_router(attendance.router)
