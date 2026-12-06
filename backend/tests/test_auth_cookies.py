import asyncio
import unittest
from http.cookies import SimpleCookie
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bcrypt
import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.api.auth import create_access_token, get_current_user, login, logout
from app.core.config import settings
from app.main import create_app
from app.middleware.csrf import (
    AUTH_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    csrf_protection,
    set_csrf_cookie,
)
from app.schemas.auth import LoginRequest


def make_request(path="/api/attendance/students", method="POST", cookies=None, headers=None):
    values = []
    if cookies:
        values.append((b"cookie", "; ".join(f"{key}={value}" for key, value in cookies.items()).encode()))
    for key, value in (headers or {}).items():
        values.append((key.lower().encode(), value.encode()))
    return Request({
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": values,
        "client": ("127.0.0.1", 50000),
        "server": ("api.example.org", 443),
    })


class CookieAuthenticationTests(unittest.TestCase):
    def test_successful_login_sets_http_only_cookie_without_returning_jwt(self):
        password = "Secure-Login-123!"
        stored_user = {
            "id": "staff-1",
            "name": "Staff User",
            "email": "staff@example.org",
            "role": "staff",
            "token_version": 2,
            "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        }

        class Users:
            async def find_one(self, query):
                return stored_user if query == {"email": "staff@example.org"} else None

        route_response = Response()
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": Users()})):
            result = asyncio.run(login(
                LoginRequest(email="staff@example.org", password=password),
                route_response,
            ))

        cookies = SimpleCookie()
        cookies.load(route_response.headers["set-cookie"])
        session = cookies[AUTH_COOKIE_NAME]
        self.assertTrue(session["httponly"])
        self.assertFalse(session["secure"])
        self.assertEqual(session["samesite"].lower(), "lax")
        self.assertEqual(session["path"], "/api")
        self.assertEqual(int(session["max-age"]), settings.jwt_access_token_minutes * 60)
        self.assertEqual(result.user.role, "staff")
        self.assertEqual(set(result.model_dump()), {"user"})
        payload = jwt.decode(session.value, settings.jwt_signing_secret, algorithms=["HS256"])
        self.assertEqual(payload["sub"], "staff-1")
        self.assertEqual(payload["ver"], 2)

    def test_production_cookie_is_secure_and_expiration_tracks_jwt_lifetime(self):
        from app.api.auth import set_access_cookie

        original_environment = settings.app_env
        original_lifetime = settings.jwt_access_token_minutes
        try:
            settings.app_env = "production"
            settings.jwt_access_token_minutes = 37
            response = Response()
            set_access_cookie(response, "sample.signed.jwt")
            csrf_response = Response()
            set_csrf_cookie(csrf_response)
        finally:
            settings.app_env = original_environment
            settings.jwt_access_token_minutes = original_lifetime

        cookies = SimpleCookie()
        cookies.load(response.headers["set-cookie"])
        session = cookies[AUTH_COOKIE_NAME]
        self.assertTrue(session["secure"])
        self.assertTrue(session["httponly"])
        self.assertEqual(session["samesite"].lower(), "lax")
        self.assertEqual(session["path"], "/api")
        self.assertEqual(int(session["max-age"]), 37 * 60)
        csrf_cookie = SimpleCookie()
        csrf_cookie.load(csrf_response.headers["set-cookie"])
        self.assertTrue(csrf_cookie[CSRF_COOKIE_NAME]["secure"])

    def test_invalid_credentials_do_not_issue_cookie_and_keep_generic_error(self):
        class Users:
            async def find_one(self, _query):
                return None

        route_response = Response()
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": Users()})):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(login(
                    LoginRequest(email="unknown@example.org", password="wrong"),
                    route_response,
                ))
        self.assertEqual(error.exception.status_code, 401)
        self.assertEqual(error.exception.detail, "Invalid email or password")
        self.assertNotIn("set-cookie", route_response.headers)

    def test_logout_expires_the_same_cookie_path(self):
        response = Response()
        returned = asyncio.run(logout(response))
        self.assertEqual(returned.status_code, 204)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn(f"{AUTH_COOKIE_NAME}=", cookie)
        self.assertIn("max-age=0", cookie)
        self.assertIn("path=/api", cookie)
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)

    def test_missing_expired_invalid_and_role_mismatched_jwts_are_rejected(self):
        from datetime import datetime, timedelta, timezone

        request = make_request("/api/auth/me", "GET")
        with self.assertRaises(HTTPException) as missing:
            asyncio.run(get_current_user(request, None))
        self.assertEqual(missing.exception.status_code, 401)

        expired = jwt.encode({
            "sub": "staff-1", "role": "staff", "ver": 0,
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        }, settings.jwt_signing_secret, algorithm="HS256")
        invalid = jwt.encode({
            "sub": "staff-1", "role": "staff", "ver": 0,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        }, "different-signing-secret-that-is-over-thirty-two-bytes", algorithm="HS256")

        class Users:
            async def find_one(self, _query):
                return {"id": "staff-1", "role": "staff", "token_version": 0}

        users = Users()
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": users})):
            for token in (expired, invalid):
                with self.subTest(token=token[:8]), self.assertRaises(HTTPException) as rejected:
                    asyncio.run(get_current_user(
                        make_request("/api/auth/me", "GET", {AUTH_COOKIE_NAME: token}),
                        None,
                    ))
                self.assertEqual(rejected.exception.status_code, 401)

            role_changed = create_access_token("staff-1", "admin", 0)
            with self.assertRaises(HTTPException) as rejected_role:
                asyncio.run(get_current_user(
                    make_request("/api/auth/me", "GET", {AUTH_COOKIE_NAME: role_changed}),
                    None,
                ))
        self.assertEqual(rejected_role.exception.status_code, 401)

    def test_admin_and_staff_claims_are_checked_against_database_role(self):
        class Users:
            current = None

            async def find_one(self, _query):
                return self.current

        users = Users()
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": users})):
            for role in ("admin", "staff"):
                users.current = {"id": "user-1", "role": role, "token_version": 4}
                token = create_access_token("user-1", role, 4)
                current_user = asyncio.run(get_current_user(
                    make_request("/api/auth/me", "GET", {AUTH_COOKIE_NAME: token}),
                    None,
                ))
                self.assertEqual(current_user["role"], role)

    def test_explicit_bearer_token_takes_precedence_over_a_session_cookie(self):
        class Users:
            async def find_one(self, query):
                return {"id": query["id"], "role": "staff", "token_version": 0}

        bearer_token = create_access_token("bearer-user", "staff", 0)
        session_token = create_access_token("cookie-user", "staff", 0)
        request = make_request(
            "/api/auth/me",
            "GET",
            {AUTH_COOKIE_NAME: session_token},
        )
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": Users()})):
            current_user = asyncio.run(get_current_user(
                request,
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=bearer_token),
            ))
            with self.assertRaises(HTTPException) as invalid_bearer:
                asyncio.run(get_current_user(
                    request,
                    HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid-token"),
                ))
        self.assertEqual(current_user["id"], "bearer-user")
        self.assertEqual(invalid_bearer.exception.status_code, 401)

    def test_csrf_rejects_missing_invalid_and_cross_origin_tokens(self):
        response = Response()
        csrf = set_csrf_cookie(response)

        async def next_response(_request):
            return Response("ok", status_code=200)

        missing = asyncio.run(csrf_protection(
            make_request("/api/attendance/students", cookies={AUTH_COOKIE_NAME: "session"}),
            next_response,
        ))
        self.assertEqual(missing.status_code, 403)

        invalid = asyncio.run(csrf_protection(
            make_request(
                "/api/attendance/students",
                cookies={AUTH_COOKIE_NAME: "session", CSRF_COOKIE_NAME: csrf},
                headers={CSRF_HEADER_NAME: "forged"},
            ),
            next_response,
        ))
        self.assertEqual(invalid.status_code, 403)

        cross_origin = asyncio.run(csrf_protection(
            make_request(
                "/api/attendance/students",
                cookies={AUTH_COOKIE_NAME: "session", CSRF_COOKIE_NAME: csrf},
                headers={CSRF_HEADER_NAME: csrf, "Origin": "https://attacker.example"},
            ),
            next_response,
        ))
        self.assertEqual(cross_origin.status_code, 403)

        allowed = asyncio.run(csrf_protection(
            make_request(
                "/api/attendance/students",
                cookies={AUTH_COOKIE_NAME: "session", CSRF_COOKIE_NAME: csrf},
                headers={CSRF_HEADER_NAME: csrf, "Origin": settings.cors_origins_list[0]},
            ),
            next_response,
        ))
        self.assertEqual(allowed.status_code, 200)

    def test_csrf_token_route_sets_readable_cookie_and_auth_mutations_require_it(self):
        response = Response()
        token = set_csrf_cookie(response)
        cookie = SimpleCookie()
        cookie.load(response.headers["set-cookie"])
        csrf_cookie = cookie[CSRF_COOKIE_NAME]
        self.assertFalse(csrf_cookie["httponly"])
        self.assertEqual(csrf_cookie["samesite"].lower(), "lax")
        self.assertEqual(csrf_cookie["path"], "/")

        async def next_response(_request):
            return Response("ok", status_code=200)

        login_without_csrf = asyncio.run(csrf_protection(
            make_request("/api/auth/login", "POST"),
            next_response,
        ))
        self.assertEqual(login_without_csrf.status_code, 403)

        login_with_csrf = asyncio.run(csrf_protection(
            make_request(
                "/api/auth/login", "POST", {CSRF_COOKIE_NAME: token},
                {CSRF_HEADER_NAME: token},
            ),
            next_response,
        ))
        self.assertEqual(login_with_csrf.status_code, 200)

    def test_cors_allows_credentials_for_configured_origins_and_csrf_header(self):
        application = create_app()
        cors = next(item for item in application.user_middleware if item.cls is CORSMiddleware)
        self.assertTrue(cors.kwargs["allow_credentials"])
        self.assertEqual(cors.kwargs["allow_origins"], settings.cors_origins_list)
        self.assertIn("X-CSRF-Token", cors.kwargs["allow_headers"])
        self.assertNotIn("*", cors.kwargs["allow_origins"])

    def test_cors_preflight_allows_credentials_only_for_configured_origin(self):
        async def endpoint(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        cors = CORSMiddleware(
            endpoint,
            allow_origins=settings.cors_origins_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
        )

        async def request_preflight(origin):
            scope = {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": "OPTIONS", "scheme": "http", "path": "/api/auth/login",
                "raw_path": b"/api/auth/login", "query_string": b"",
                "headers": [
                    (b"origin", origin.encode()),
                    (b"access-control-request-method", b"POST"),
                    (b"access-control-request-headers", b"x-csrf-token,content-type"),
                ],
                "client": ("127.0.0.1", 50000), "server": ("testserver", 80),
            }
            sent = []

            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False}

            async def send(message):
                sent.append(message)

            await cors(scope, receive, send)
            start = next(message for message in sent if message["type"] == "http.response.start")
            return start["status"], dict(start["headers"])

        allowed_origin = settings.cors_origins_list[0]
        status_code, headers = asyncio.run(request_preflight(allowed_origin))
        self.assertEqual(status_code, 200)
        self.assertEqual(headers[b"access-control-allow-origin"].decode(), allowed_origin)
        self.assertEqual(headers[b"access-control-allow-credentials"], b"true")
        self.assertIn(b"X-CSRF-Token", headers[b"access-control-allow-headers"])

        rejected_status, rejected_headers = asyncio.run(request_preflight("https://attacker.example"))
        self.assertEqual(rejected_status, 400)
        self.assertNotIn(b"access-control-allow-origin", rejected_headers)


if __name__ == "__main__":
    unittest.main()
