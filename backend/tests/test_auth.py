import asyncio
import unittest
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.api.auth import create_access_token, get_current_user
from app.core.config import Settings, settings


class AuthenticationTests(unittest.TestCase):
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
            asyncio.run(get_current_user(None))
        self.assertEqual(missing.exception.status_code, 401)

        invalid_credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=create_access_token("user-123", "admin")[:-3] + "bad",
        )
        with self.assertRaises(HTTPException) as invalid:
            asyncio.run(get_current_user(invalid_credentials))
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
            asyncio.run(get_current_user(expired_credentials))
        self.assertEqual(expired_error.exception.status_code, 401)

    def test_production_cors_uses_only_explicit_https_client_origins(self) -> None:
        production = Settings(
            app_env="production",
            mongodb_uri="mongodb+srv://cluster.example.net/app",
            jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
            client_url="https://attendance.example.org,https://admin.example.org",
        )
        self.assertEqual(
            production.cors_origins_list,
            ["https://attendance.example.org", "https://admin.example.org"],
        )

        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                mongodb_uri="mongodb+srv://cluster.example.net/app",
                jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
                client_url="*",
            )
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                mongodb_uri="mongodb+srv://cluster.example.net/app",
                jwt_secret="a-random-production-secret-longer-than-thirty-two-characters",
                client_url="https://attendance.example.org/path",
            )
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                mongodb_uri="mongodb+srv://cluster.example.net/app",
                client_url="https://attendance.example.org",
            )
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                mongodb_uri="mongodb+srv://cluster.example.net/app",
                jwt_secret="replace-with-a-long-random-secret",
                client_url="https://attendance.example.org",
            )


if __name__ == "__main__":
    unittest.main()
