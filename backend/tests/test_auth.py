import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bcrypt
import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request
from starlette.responses import Response

from app.api.auth import create_access_token, get_current_user, login
from app.core.config import Settings, settings


class AuthenticationTests(unittest.TestCase):
    @staticmethod
    def request_with_headers(headers=()):
        return Request({
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/auth/me",
            "raw_path": b"/api/auth/me",
            "query_string": b"",
            "headers": list(headers),
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        })

    def test_password_hash_is_verified_and_never_compared_as_plaintext(self) -> None:
        password = "Secur3-Passphrase!"
        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")

        self.assertTrue(bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii")))
        self.assertFalse(bcrypt.checkpw(b"wrong-password", password_hash.encode("ascii")))

    def test_access_token_contains_subject_and_role(self) -> None:
        token = create_access_token("user-123", "admin")
        payload = jwt.decode(token, settings.jwt_signing_secret, algorithms=["HS256"])

        self.assertEqual(payload["sub"], "user-123")
        self.assertEqual(payload["role"], "admin")

    def test_invalid_and_expired_tokens_are_rejected(self) -> None:
        expired = jwt.encode(
            {
                "sub": "user-123",
                "role": "admin",
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            settings.jwt_signing_secret,
            algorithm="HS256",
        )
        with self.assertRaises(jwt.ExpiredSignatureError):
            jwt.decode(expired, settings.jwt_signing_secret, algorithms=["HS256"])

        header, payload, signature = create_access_token("user-123", "admin").split(".")
        changed_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
        modified = f"{header}.{payload}.{changed_signature}"
        with self.assertRaises(jwt.InvalidTokenError):
            jwt.decode(modified, settings.jwt_signing_secret, algorithms=["HS256"])

    def test_auth_dependency_rejects_missing_invalid_and_expired_tokens(self) -> None:
        with self.assertRaises(HTTPException) as missing:
            asyncio.run(get_current_user(self.request_with_headers(), None))
        self.assertEqual(missing.exception.status_code, 401)

        invalid_credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=create_access_token("user-123", "admin")[:-3] + "bad",
        )
        with self.assertRaises(HTTPException) as invalid:
            asyncio.run(get_current_user(self.request_with_headers(), invalid_credentials))
        self.assertEqual(invalid.exception.status_code, 401)

        expired_credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=jwt.encode(
                {"sub": "user-123", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                settings.jwt_signing_secret,
                algorithm="HS256",
            ),
        )
        with self.assertRaises(HTTPException) as expired_error:
            asyncio.run(get_current_user(self.request_with_headers(), expired_credentials))
        self.assertEqual(expired_error.exception.status_code, 401)

    def test_production_cors_uses_only_explicit_https_client_origins(self) -> None:
        production = Settings(
            app_env="production",
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            admin_email="admin@example.org",
            admin_password="Long-enough-admin-password!",
            client_url="https://attendance.example.org",
            face_template_dir="/private/face-templates",
            mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
            rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
        )
        self.assertEqual(
            production.cors_origins_list,
            ["https://attendance.example.org"],
        )

        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
                admin_email="admin@example.org",
                admin_password="Long-enough-admin-password!",
                client_url="*",
                face_template_dir="/private/face-templates",
                mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
                rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
            )
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
                admin_email="admin@example.org",
                admin_password="Long-enough-admin-password!",
                client_url="https://attendance.example.org/path",
                face_template_dir="/private/face-templates",
                mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
                rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
            )

        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                client_url="https://attendance.example.org",
                face_template_dir="/private/face-templates",
                mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
                rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
            )
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                jwt_secret="replace-with-a-long-random-secret",
                admin_email="admin@example.org",
                admin_password="Long-enough-admin-password!",
                client_url="https://attendance.example.org",
                face_template_dir="/private/face-templates",
                mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
                rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
            )

    def test_credentialed_cors_rejects_wildcards_and_jwt_lifetime_must_be_positive(self) -> None:
        with self.assertRaisesRegex(ValueError, "CORS_ORIGINS"):
            Settings(app_env="development", cors_origins="*")
        with self.assertRaisesRegex(ValueError, "CORS_ORIGINS"):
            Settings(app_env="testing", cors_origins="https://example.org/path")
        with self.assertRaisesRegex(ValueError, "CORS_ORIGINS"):
            Settings(app_env="testing", cors_origins="https://example.org:bad")
        with self.assertRaisesRegex(ValueError, "JWT_ACCESS_TOKEN_MINUTES"):
            Settings(app_env="testing", jwt_access_token_minutes=0)

    def test_production_configuration_requires_https_origin_no_trailing_slash_and_face_dir(self) -> None:
        base = {
            "app_env": "production",
            "jwt_secret": "a-random-production-secret-longer-than-thirty-two-characters",
            "admin_email": "admin@example.org",
            "admin_password": "Long-enough-admin-password!",
            "client_url": "https://attendance.example.org",
            "face_template_dir": "/private/face-templates",
            "mongodb_uri": "mongodb+srv://test:test@example.mongodb.net/",
            "rate_limit_redis_url": "rediss://user:password@redis.example.org:6380/0",
        }
        for key, value in (("client_url", "http://attendance.example.org"),
                           ("client_url", ""),
                           ("client_url", "*"),
                           ("client_url", "https://attendance.example.org/"),
                           ("jwt_secret", None),
                           ("jwt_secret", "short"),
                           ("jwt_secret", "placeholder-secret-value-that-is-long-enough"),
                           ("admin_email", None),
                           ("admin_password", "short"),
                           ("face_template_dir", None),
                           ("mongodb_uri", None),
                           ("rate_limit_redis_url", None),
                           ("rate_limit_redis_url", "redis://redis.example.org:6379/0")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                Settings(**{**base, key: value})

    def test_production_docs_are_disabled_by_default(self) -> None:
        import app.main as main_module

        previous = main_module.settings
        try:
            main_module.settings = Settings(
                app_env="production",
                jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
                admin_email="admin@example.org", admin_password="Long-enough-admin-password!",
                client_url="https://attendance.example.org", face_template_dir="/private/face-templates",
                mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
                rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
            )
            application = main_module.create_app()
            self.assertIsNone(application.docs_url)
            self.assertIsNone(application.redoc_url)
            self.assertIsNone(application.openapi_url)
        finally:
            main_module.settings = previous

    def test_face_enrollment_is_disabled_by_default_in_production(self) -> None:
        production = Settings(
            app_env="production",
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            admin_email="admin@example.org",
            admin_password="Long-enough-admin-password!",
            client_url="https://attendance.example.org",
            face_template_dir="/private/face-templates",
            mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
            rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
        )
        self.assertFalse(production.face_enrollment_enabled)
        self.assertTrue(Settings(app_env="development").face_enrollment_enabled)
        explicitly_enabled = Settings(
            app_env="production",
            enable_face_enrollment=True,
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            admin_email="admin@example.org",
            admin_password="Long-enough-admin-password!",
            client_url="https://attendance.example.org",
            face_template_dir="/private/face-templates",
            mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
            rate_limit_redis_url="rediss://user:password@redis.example.org:6380/0",
        )
        self.assertTrue(explicitly_enabled.face_enrollment_enabled)

    def test_public_signup_creates_staff_not_an_admin(self) -> None:
        from app.api.auth import register
        from app.schemas.auth import RegisterRequest
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        collection = SimpleNamespace(insert_one=AsyncMock())
        request = RegisterRequest(name="New Staff", email="staff@example.org", password="Secur3-Passphrase!")
        route_response = Response()
        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": collection})):
            response = asyncio.run(register(request, route_response))
        stored = collection.insert_one.await_args.args[0]
        self.assertEqual(stored["role"], "staff")
        self.assertNotEqual(stored["password_hash"], request.password)
        self.assertEqual(response.user.role, "staff")
        self.assertNotIn("access_token", response.model_dump())
        self.assertIn("attendance_session=", route_response.headers["set-cookie"])

    def test_duplicate_signup_returns_conflict(self) -> None:
        from app.api.auth import register
        from app.schemas.auth import RegisterRequest
        from pymongo.errors import DuplicateKeyError

        request = RegisterRequest(name="Duplicate Staff", email="staff@example.org", password="Secur3-Passphrase!")
        collection = SimpleNamespace(insert_one=AsyncMock(side_effect=DuplicateKeyError("duplicate")))

        with patch("app.api.auth.mongo", SimpleNamespace(database={"users": collection})):
            with self.assertRaises(HTTPException) as conflict:
                asyncio.run(register(request, Response()))

        self.assertEqual(conflict.exception.status_code, 409)
        self.assertEqual(conflict.exception.detail, "An account with this email already exists")

    def test_login_failure_does_not_disclose_account_existence(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        from app.schemas.auth import LoginRequest

        class Users:
            record = None
            async def find_one(self, _query):
                return self.record

        users = Users()
        fake_mongo = SimpleNamespace(database={"users": users})
        request = LoginRequest(email="admin@example.org", password="wrong-password")
        route_response = Response()
        with patch("app.api.auth.mongo", fake_mongo):
            with self.assertRaises(HTTPException) as missing:
                asyncio.run(login(request, route_response))
            users.record = {
                "id": "u1", "role": "admin", "name": "Admin", "email": "admin@example.org",
                "password_hash": bcrypt.hashpw(b"different-password", bcrypt.gensalt()).decode(),
            }
            with self.assertRaises(HTTPException) as wrong_password:
                asyncio.run(login(request, route_response))
        self.assertEqual(missing.exception.status_code, wrong_password.exception.status_code)
        self.assertEqual(missing.exception.detail, wrong_password.exception.detail)


if __name__ == "__main__":
    unittest.main()
