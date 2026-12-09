import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    env_url = (
        os.environ.get("DATABASE_URL")
        or os.environ.get("POSTGRES_URL")
        or os.environ.get("POSTGRES_PRISMA_URL")
        or ""
    ).strip()
    if env_url:
        if env_url.startswith("postgres://"):
            return env_url.replace("postgres://", "postgresql+psycopg2://", 1)
        if env_url.startswith("postgresql://") and "+psycopg2" not in env_url:
            return env_url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return env_url
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/traceback_dev.db"
    return "sqlite:///./traceback_dev.db"


def _default_upload_dir() -> str:
    if os.environ.get("UPLOAD_DIR"):
        return os.environ["UPLOAD_DIR"]
    if os.environ.get("VERCEL"):
        return "/tmp/uploads"
    return "uploads"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TraceBack AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = _default_database_url()

    JWT_SECRET_KEY: str = "dev-secret-key-change-in-production-64-chars-minimum-recommended"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    FIELD_ENCRYPTION_KEY: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    ENABLE_LOCAL_CLIP: bool = False
    ENABLE_SENTENCE_TRANSFORMERS: bool = False

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    BLOB_READ_WRITE_TOKEN: str = ""

    USE_CELERY: bool = False
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@traceback.ai"

    MATCH_MIN_THRESHOLD: float = 40.0
    MATCH_VERY_HIGH_THRESHOLD: float = 85.0
    MATCH_HIGH_THRESHOLD: float = 70.0
    MATCH_POSSIBLE_THRESHOLD: float = 50.0

    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB
    UPLOAD_DIR: str = _default_upload_dir()
    RATE_LIMIT_PER_MINUTE: int = 120

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key)
            if host and f"https://{host}" not in origins:
                origins.append(f"https://{host}")
        return origins

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def has_gemini(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def has_cloudinary(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME
            and self.CLOUDINARY_API_KEY
            and self.CLOUDINARY_API_SECRET
        )

    @property
    def has_vercel_blob(self) -> bool:
        return bool(self.BLOB_READ_WRITE_TOKEN and self.BLOB_READ_WRITE_TOKEN.strip())


@lru_cache()
def get_settings() -> Settings:
    return Settings()
