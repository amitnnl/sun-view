"""Environment-driven application settings using Pydantic v2."""

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Hotel & Restaurant Management ERP"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "https://hotelsunplaza.in",
            "https://www.hotelsunplaza.in",
            "https://erp.hotelsunplaza.in",
            "https://sun-view.netlify.app",
        ]
    )

    # Database (no hardcoded credentials; supply via environment)
    DATABASE_URL: str = ""
    DATABASE_URL_SYNC: str = ""
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_USE_NULL_POOL: bool = False
    DB_ECHO: bool = False

    # Redis
    REDIS_URL: str = ""
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    # Authentication & Security (supplied via environment)
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "erp_refresh_token"
    REFRESH_COOKIE_SECURE: bool = False
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 15
    LOGIN_RATE_LIMIT_PER_MINUTE: int = 30
    PII_ENCRYPTION_KEY: str = ""
    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_PASSWORD: str = ""

    # Storage
    STORAGE_BACKEND: str = "local"
    UPLOAD_DIR: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_DOCUMENT_MIME_TYPES: str = "image/jpeg,image/png,image/webp,application/pdf"

    # Business Rule Defaults
    INVENTORY_DEDUCTION_TRIGGER: str = "ON_KOT_CONFIRM"
    ALLOW_NEGATIVE_STOCK_DEFAULT: bool = False
    KDS_DELAY_WARNING_MINUTES: int = 15

    def validate_security_settings(self) -> None:
        """Fail fast at startup if mandatory security/database settings are missing."""
        missing: list[str] = []
        if not self.DATABASE_URL:
            missing.append("DATABASE_URL")
        if not self.JWT_SECRET_KEY or len(self.JWT_SECRET_KEY) < 32:
            missing.append("JWT_SECRET_KEY (min 32 chars)")
        if missing:
            raise RuntimeError(f"Missing required environment configuration: {', '.join(missing)}")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
