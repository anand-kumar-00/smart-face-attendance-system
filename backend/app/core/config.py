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

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "smart_face_attendance"
    mongodb_timeout_ms: int = 5000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    client_url: str = ""
    jwt_secret: str | None = None
    jwt_access_token_minutes: int = 480

    @property
    def cors_origins_list(self) -> list[str]:
        combined = self.client_url if self.app_env == "production" else f"{self.cors_origins},{self.client_url}"
        return list(dict.fromkeys(origin.strip().rstrip("/") for origin in combined.split(",") if origin.strip()))

    @property
    def jwt_signing_secret(self) -> str:
        return self.jwt_secret or DEVELOPMENT_JWT_SECRET

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            if not self.jwt_secret or self.jwt_secret.startswith(("replace-with-", "change-me", "your-")):
                raise ValueError("JWT_SECRET must be explicitly configured for production")
            if len(self.jwt_secret.encode("utf-8")) < 32:
                raise ValueError("JWT_SECRET must contain at least 32 characters")
            if self.mongodb_uri.startswith(("mongodb://localhost", "mongodb://127.0.0.1")):
                raise ValueError("Production must use a production MongoDB URI")
            if not self.client_url.strip():
                raise ValueError("CLIENT_URL must contain the production frontend origin allowlist")
            origins = [origin.strip() for origin in self.client_url.split(",") if origin.strip()]
            for origin in origins:
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https"
                    or not parsed.netloc
                    or parsed.path not in ("", "/")
                    or parsed.query
                    or parsed.fragment
                    or parsed.username
                    or parsed.password
                    or "*" in origin
                ):
                    raise ValueError("Production CLIENT_URL entries must be explicit HTTPS origins")
        return self


settings = Settings()
