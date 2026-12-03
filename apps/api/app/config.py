"""Application configuration loaded via Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for ReconX API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "ReconX"
    api_v1_prefix: str = "/api/v1"

    secret_key: str = Field(default="dev-only-change-me-32-byte-secret-key")
    totp_encryption_key: str = Field(
        default_factory=lambda: Fernet.generate_key().decode("ascii")
    )

    database_url: str = "postgresql+asyncpg://reconx:reconx_dev_password@localhost:5432/reconx"
    database_sync_url: str = "postgresql+psycopg://reconx:reconx_dev_password@localhost:5432/reconx"

    cookie_secure: bool = False
    cookie_domain: str | None = None
    session_cookie_name: str = "reconx_session"
    csrf_cookie_name: str = "reconx_csrf"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    session_ttl_minutes: int = 480
    invite_ttl_hours: int = 72
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    @model_validator(mode="after")
    def _normalize_db_urls(self) -> "Settings":
        raw = self.database_url.strip()
        if raw.startswith("postgres://"):
            raw = "postgresql://" + raw[len("postgres://") :]
        if raw.startswith("postgresql://"):
            self.database_url = "postgresql+asyncpg://" + raw[len("postgresql://") :]
            self.database_sync_url = "postgresql+psycopg://" + raw[len("postgresql://") :]
        elif raw.startswith("postgresql+asyncpg://") and self.database_sync_url.startswith(
            "postgresql+psycopg://reconx:reconx_dev_password@localhost"
        ):
            self.database_sync_url = "postgresql+psycopg://" + raw[len("postgresql+asyncpg://") :]
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
