"""Signed double-submit CSRF protection for browser cookie authentication."""

import hashlib
import hmac
from secrets import token_urlsafe

from fastapi import Request
from starlette.responses import JSONResponse

from app.core.config import settings

AUTH_COOKIE_NAME = "attendance_session"
CSRF_COOKIE_NAME = "attendance_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


def cookie_secure() -> bool:
    return settings.app_env == "production"


def csrf_cookie_options() -> dict:
    return {
        "key": CSRF_COOKIE_NAME,
        "httponly": False,
        "secure": cookie_secure(),
        "samesite": "lax",
        "path": "/",
    }


def set_csrf_cookie(response) -> str:
    nonce = token_urlsafe(32)
    signature = hmac.new(
        settings.jwt_signing_secret.encode("utf-8"),
        nonce.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    token = f"{nonce}.{signature}"
    response.set_cookie(value=token, **csrf_cookie_options())
    return token


def csrf_signature_is_valid(token: str) -> bool:
    try:
        nonce, supplied_signature = token.rsplit(".", 1)
        nonce.encode("ascii")
    except (UnicodeEncodeError, ValueError):
        return False
    expected_signature = hmac.new(
        settings.jwt_signing_secret.encode("utf-8"),
        nonce.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(supplied_signature, expected_signature)


def _valid_csrf_token(cookie_token: str, header_token: str) -> bool:
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        return False
    return csrf_signature_is_valid(cookie_token)


async def csrf_protection(request: Request, call_next):
    prefix = settings.api_prefix.rstrip("/")
    path = request.url.path
    is_auth_mutation = path in {
        f"{prefix}/auth/login",
        f"{prefix}/auth/register",
        f"{prefix}/auth/logout",
    }
    is_api_mutation = (
        path.startswith(f"{prefix}/")
        and request.method not in {"GET", "HEAD", "OPTIONS"}
    )
    requires_csrf = is_api_mutation and (
        is_auth_mutation or bool(request.cookies.get(AUTH_COOKIE_NAME))
    )

    if requires_csrf:
        cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
        header_token = request.headers.get(CSRF_HEADER_NAME, "")
        origin = request.headers.get("origin")
        allowed_origins = set(settings.cors_origins_list)
        origin_allowed = origin is None or origin.rstrip("/") in allowed_origins
        if not _valid_csrf_token(cookie_token, header_token) or not origin_allowed:
            return JSONResponse({"detail": "CSRF validation failed"}, status_code=403)

    return await call_next(request)
