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
        if bool(self.admin_email) != bool(self.admin_password):
            raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be configured together")
        if self.admin_email is not None and not self.admin_email.strip():
            raise ValueError("ADMIN_EMAIL cannot be empty")
        if self.admin_email and not self.admin_name.strip():
            raise ValueError("ADMIN_NAME cannot be empty")
        if self.admin_password and len(self.admin_password) < 10:
            raise ValueError("ADMIN_PASSWORD must contain at least 10 characters")
        if self.app_env == "production":
            secret = (self.jwt_secret or "").strip().lower()
            known_placeholders = {"secret", "secret-key", "jwt-secret", "changeme", "change-me", "test-secret"}
            if not secret or secret in known_placeholders or secret.startswith(
                ("replace-with-", "change-me", "your-", "placeholder")
            ):
                raise ValueError("JWT_SECRET must be explicitly configured for production")
            if len(self.jwt_secret.encode("utf-8")) < 32:
                raise ValueError("JWT_SECRET must contain at least 32 characters")
            if not self.admin_email or not self.admin_password:
                raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be configured for production RAM storage")
            if not self.client_url:
                raise ValueError("CLIENT_URL must be an explicit production frontend origin")
            parsed = urlsplit(self.client_url)
            if (parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.query
                    or parsed.fragment or parsed.username or parsed.password or "*" in self.client_url):
                raise ValueError("Production CLIENT_URL must be one explicit HTTPS origin with no trailing slash")
            if self.face_template_dir is None:
                raise ValueError("FACE_TEMPLATE_DIR must be explicitly configured in production")
        return self


settings = Settings()
