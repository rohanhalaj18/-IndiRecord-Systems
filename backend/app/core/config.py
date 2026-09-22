from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = Field(default="land-record-digitization", alias="APP_NAME")
    app_env: Literal["development", "staging", "production"] = Field(
        default="development", alias="APP_ENV"
    )
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # API
    api_v1_prefix: str = Field(default="/api", alias="API_V1_PREFIX")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000", alias="CORS_ORIGINS"
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    # Database - MongoDB
    mongodb_url: str = Field(
        default="mongodb://localhost:27017", alias="MONGODB_URL"
    )
    mongodb_db: str = Field(default="land_records", alias="MONGODB_DB")
    mongodb_host: str = Field(default="mongo", alias="MONGODB_HOST")
    mongodb_port: int = Field(default=27017, alias="MONGODB_PORT")
    mongo_initdb_root_username: str = Field(default="admin", alias="MONGO_INITDB_ROOT_USERNAME")
    mongo_initdb_root_password: str = Field(default="admin", alias="MONGO_INITDB_ROOT_PASSWORD")

    # Legacy alias support - if DATABASE_URL is set, prefer MONGODB_URL
    # Kept for backward compat during migration
    database_url: str | None = Field(default=None, alias="DATABASE_URL")

    @property
    def effective_mongodb_url(self) -> str:
        # Allow DATABASE_URL override if it looks like mongodb
        if self.database_url and self.database_url.startswith("mongodb"):
            return self.database_url
        return self.mongodb_url

    # Storage
    storage_backend: Literal["local", "s3"] = Field(default="local", alias="STORAGE_BACKEND")
    storage_path: str = Field(default="./data", alias="STORAGE_PATH")
    upload_max_size_mb: int = Field(default=20, alias="UPLOAD_MAX_SIZE_MB")
    allowed_upload_extensions: str = Field(
        default=".pdf,.png,.jpg,.jpeg,.tiff,.tif", alias="ALLOWED_UPLOAD_EXTENSIONS"
    )

    @property
    def allowed_extensions_list(self) -> list[str]:
        return [e.strip().lower() for e in self.allowed_upload_extensions.split(",") if e.strip()]

    # Security
    jwt_secret_key: str = Field(default="change-me-in-production", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=60, alias="JWT_EXPIRE_MINUTES")

    # OCR / AI placeholders
    ocr_engine: str = Field(default="paddleocr", alias="OCR_ENGINE")
    default_language: str = Field(default="en", alias="DEFAULT_LANGUAGE")
    supported_languages: str = Field(
        default="en,hi,mr,kn,ta,te,gu,bn,ml,pa", alias="SUPPORTED_LANGUAGES"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
