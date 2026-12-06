"""Application settings loaded from environment variables and backend/.env."""

from pathlib import Path
from secrets import token_urlsafe
from typing import Literal
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEVELOPMENT_JWT_SECRET = token_urlsafe(48)


class Settings(BaseSettings):
    """Typed settings. Field names map to upper-case environment variables."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "AI-Powered Smart Face Attendance System"
    app_version: str = "0.1.0"
    app_env: Literal["development", "testing", "production"] = "development"
    api_prefix: str = "/api"
    face_template_dir: Path | None = None
    enable_face_enrollment: bool | None = None
    enable_api_docs: bool = False
    rate_limit_login: str = "5/minute"
    rate_limit_sensitive: str = "10/minute"
    rate_limit_redis_url: str | None = None
    face_retention_days: int = 365
    face_consent_version: str = "2026-12-01"

    admin_email: str | None = None
    admin_name: str = "Administrator"
    admin_password: str | None = None
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5500,http://127.0.0.1:5500"
    )
    client_url: str = ""
    jwt_secret: str | None = None
    jwt_access_token_minutes: int = 480
    mongodb_uri: str | None = None
    mongodb_database: str = "smart_face_attendance"

    @property
    def cors_origins_list(self) -> list[str]:
        if self.app_env == "production":
            return [self.client_url]
        combined = f"{self.cors_origins},{self.client_url}"
        origins = [origin.strip().rstrip("/") for origin in combined.split(",") if origin.strip()]
        return list(dict.fromkeys(origins))

    @property
    def resolved_face_template_dir(self) -> Path:
        return self.face_template_dir or BACKEND_DIR / "uploads" / "face_templates"

    @property
    def face_enrollment_enabled(self) -> bool:
        if self.enable_face_enrollment is not None:
            return self.enable_face_enrollment
        return self.app_env != "production"

    @property
    def jwt_signing_secret(self) -> str:
        return self.jwt_secret or DEVELOPMENT_JWT_SECRET

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env != "production":
            for origin in self.cors_origins_list:
                parsed_origin = urlsplit(origin)
                try:
                    parsed_origin.port
                except ValueError:
                    raise ValueError("CORS_ORIGINS must contain valid HTTP(S) origins") from None
                if (
                    "*" in origin
                    or parsed_origin.scheme not in {"http", "https"}
                    or not parsed_origin.netloc
                    or not parsed_origin.hostname
                    or parsed_origin.path
                    or parsed_origin.query
                    or parsed_origin.fragment
                    or parsed_origin.username
                    or parsed_origin.password
                ):
                    raise ValueError("CORS_ORIGINS must contain explicit HTTP(S) origins without paths")

        for name, value in (
            ("RATE_LIMIT_LOGIN", self.rate_limit_login),
            ("RATE_LIMIT_SENSITIVE", self.rate_limit_sensitive),
        ):
            try:
                count, period = value.split("/", 1)
                if int(count) < 1 or period.rstrip("s") not in {"second", "minute", "hour"}:
                    raise ValueError
            except (AttributeError, TypeError, ValueError):
                raise ValueError(f"{name} must use a positive count and second, minute, or hour period")

        if self.jwt_access_token_minutes < 1:
            raise ValueError("JWT_ACCESS_TOKEN_MINUTES must be at least 1")

        redis_url = (self.rate_limit_redis_url or "").strip()
        if redis_url:
            parsed_redis = urlsplit(redis_url)
            database_path = parsed_redis.path.strip("/")
            if (
                parsed_redis.scheme not in {"redis", "rediss"}
                or not parsed_redis.hostname
                or (database_path and not database_path.isdigit())
                or parsed_redis.query
                or parsed_redis.fragment
            ):
                raise ValueError("RATE_LIMIT_REDIS_URL must be a valid Redis URL")

        if bool(self.admin_email) != bool(self.admin_password):
            raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be configured together")
        if self.admin_email is not None and not self.admin_email.strip():
            raise ValueError("ADMIN_EMAIL cannot be empty")
        if self.admin_email and not self.admin_name.strip():
            raise ValueError("ADMIN_NAME cannot be empty")
        if self.admin_password and len(self.admin_password) < 10:
            raise ValueError("ADMIN_PASSWORD must contain at least 10 characters")
        if self.app_env == "production":
            if not redis_url:
                raise ValueError("RATE_LIMIT_REDIS_URL must be configured for production")
            if not redis_url.startswith("rediss://"):
                raise ValueError("RATE_LIMIT_REDIS_URL must use TLS (rediss://) in production")
            secret = (self.jwt_secret or "").strip().lower()
            known_placeholders = {"secret", "secret-key", "jwt-secret", "changeme", "change-me", "test-secret"}
            if not secret or secret in known_placeholders or secret.startswith(
                ("replace-with-", "change-me", "your-", "placeholder")
            ):
                raise ValueError("JWT_SECRET must be explicitly configured for production")
            mongodb_uri = (self.mongodb_uri or "").strip()
            known_mongodb_placeholders = {
                "",
                "mongodb-uri",
                "mongodb://",
                "mongodb+srv://username:password@cluster.mongodb.net/",
                "mongodb+srv://YOUR-USERNAME:YOUR-PASSWORD@YOUR-CLUSTER.mongodb.net/",
            }
            if not mongodb_uri or mongodb_uri.lower() in known_mongodb_placeholders:
                raise ValueError("MONGODB_URI must be explicitly configured for production")
            if not (mongodb_uri.startswith("mongodb://") or mongodb_uri.startswith("mongodb+srv://")):
                raise ValueError("MONGODB_URI must be a valid MongoDB URI")
            if not self.mongodb_database.strip():
                raise ValueError("MONGODB_DATABASE cannot be empty")
            if len(self.jwt_secret.encode("utf-8")) < 32:
                raise ValueError("JWT_SECRET must contain at least 32 characters")
            if not self.admin_email or not self.admin_password:
                raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be configured for production")
            if not self.client_url:
                raise ValueError("CLIENT_URL must be an explicit production frontend origin")
            parsed = urlsplit(self.client_url)
            try:
                parsed.port
            except ValueError:
                raise ValueError("Production CLIENT_URL must contain a valid HTTPS origin") from None
            if (parsed.scheme != "https" or not parsed.netloc or not parsed.hostname or parsed.path or parsed.query
                    or parsed.fragment or parsed.username or parsed.password or "*" in self.client_url):
                raise ValueError("Production CLIENT_URL must be one explicit HTTPS origin with no trailing slash")
            if self.face_template_dir is None:
                raise ValueError("FACE_TEMPLATE_DIR must be explicitly configured in production")
        return self


settings = Settings()
