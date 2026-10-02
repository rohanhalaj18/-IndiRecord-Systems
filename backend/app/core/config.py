from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "../../.env"),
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

    # Preprocessing (Stage 2) - Adaptive (reworked) — 200 DPI for speed (300 is slower, used for high-res fallback)
    preprocess_dpi: int = Field(default=200, alias="PREPROCESS_DPI")
    preprocess_orientation_enabled: bool = Field(default=True, alias="PREPROCESS_ORIENTATION_ENABLED")
    preprocess_deskew_enabled: bool = Field(default=True, alias="PREPROCESS_DESKEW_ENABLED")
    preprocess_deskew_threshold: float = Field(default=0.5, alias="PREPROCESS_DESKEW_THRESHOLD")
    preprocess_denoise_enabled: bool = Field(default=True, alias="PREPROCESS_DENOISE_ENABLED")
    preprocess_denoise_h: int = Field(default=10, alias="PREPROCESS_DENOISE_H")
    preprocess_clahe_enabled: bool = Field(default=True, alias="PREPROCESS_CLAHE_ENABLED")
    preprocess_clahe_clip_limit: float = Field(default=2.0, alias="PREPROCESS_CLAHE_CLIP_LIMIT")
    preprocess_clahe_tile_grid: int = Field(default=8, alias="PREPROCESS_CLAHE_TILE_GRID")
    preprocess_binarization_enabled: bool = Field(default=True, alias="PREPROCESS_BINARIZATION_ENABLED")
    preprocess_binarization_method: str = Field(default="adaptive", alias="PREPROCESS_BINARIZATION_METHOD")  # adaptive | otsu
    preprocess_binarization_block_size: int = Field(default=11, alias="PREPROCESS_BINARIZATION_BLOCK_SIZE")
    preprocess_binarization_c: int = Field(default=2, alias="PREPROCESS_BINARIZATION_C")
    # Adaptive thresholds (conservative)
    preprocess_noise_threshold: float = Field(default=0.08, alias="PREPROCESS_NOISE_THRESHOLD")
    preprocess_contrast_threshold: float = Field(default=40, alias="PREPROCESS_CONTRAST_THRESHOLD")
    preprocess_background_var_threshold: float = Field(default=12, alias="PREPROCESS_BG_VAR_THRESHOLD")

    # OCR — SARVAM only (stage spec: OCR = Sarvam, extraction = Gemini)
    ocr_engine: str = Field(default="sarvam", alias="OCR_ENGINE")
    ocr_fallback_enabled: bool = Field(default=True, alias="OCR_FALLBACK_ENABLED")
    ocr_confidence_threshold: float = Field(default=0.5, alias="OCR_CONFIDENCE_THRESHOLD")
    ocr_max_pages: int = Field(default=30, alias="OCR_MAX_PAGES")
    ocr_tesseract_cmd: str | None = Field(default=None, alias="OCR_TESSERACT_CMD")
    ocr_paddle_lang_map: str = Field(
        default="en:en,hi:hi,kn:kn,ta:ta,te:te,gu:gu,bn:bn,ml:ml,mr:mr,pa:pa",
        alias="OCR_PADDLE_LANG_MAP",
    )
    # Sarvam OCR - Document AI (correct endpoint per docs.sarvam.ai)
    sarvam_api_key: str | None = Field(default=None, alias="SARVAM_API_KEY")
    sarvam_api_url: str = Field(default="https://api.sarvam.ai/doc-ai/v1/job/digitise", alias="SARVAM_API_URL")
    sarvam_status_url: str = Field(default="https://api.sarvam.ai/doc-ai/v1/job", alias="SARVAM_STATUS_URL")
    sarvam_timeout_seconds: int = Field(default=180, alias="SARVAM_TIMEOUT_SECONDS")
    sarvam_model: str | None = Field(default=None, alias="SARVAM_MODEL")
    sarvam_use_mock: bool = Field(default=False, alias="SARVAM_USE_MOCK")  # only true for tests/offline
    # Gemini extraction
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-flash-latest", alias="GEMINI_MODEL")
    gemini_timeout_seconds: int = Field(default=90, alias="GEMINI_TIMEOUT_SECONDS")
    gemini_max_output_tokens: int = Field(default=4096, alias="GEMINI_MAX_OUTPUT_TOKENS")
    # Confidence weights
    extraction_ocr_weight: float = Field(default=0.4, alias="EXTRACTION_OCR_WEIGHT")
    extraction_gemini_weight: float = Field(default=0.6, alias="EXTRACTION_GEMINI_WEIGHT")
    # Handwriting OCR - TrOCR (legacy, kept for compat but not used)
    trocr_model_name: str = Field(
        default="microsoft/trocr-base-handwritten", alias="TROCR_MODEL_NAME"
    )
    trocr_device: str = Field(default="auto", alias="TROCR_DEVICE")  # auto | cpu | cuda
    trocr_max_length: int = Field(default=64, alias="TROCR_MAX_LENGTH")
    trocr_batch_size: int = Field(default=4, alias="TROCR_BATCH_SIZE")
    handwriting_line_min_height: int = Field(default=18, alias="HANDWRITING_LINE_MIN_HEIGHT")
    handwriting_line_min_width: int = Field(default=40, alias="HANDWRITING_LINE_MIN_WIDTH")
    default_language: str = Field(default="en", alias="DEFAULT_LANGUAGE")
    supported_languages: str = Field(
        default="en,hi,mr,kn,ta,te,gu,bn,ml,pa", alias="SUPPORTED_LANGUAGES"
    )

    # Pipeline — auto orchestration (upload → preprocess → ocr → extract)
    auto_pipeline: bool = Field(default=True, alias="AUTO_PIPELINE")
    pipeline_poll_interval_seconds: int = Field(default=3, alias="PIPELINE_POLL_INTERVAL_SECONDS")
    preprocess_max_workers: int = Field(default=4, alias="PREPROCESS_MAX_WORKERS")
    sarvam_per_page_parallel: bool = Field(default=False, alias="SARVAM_PER_PAGE_PARALLEL")  # V1 false (whole PDF), V2 true
    gemini_max_retries: int = Field(default=1, alias="GEMINI_MAX_RETRIES")

    # GIS / Cadastral validation (Stage 10)
    area_tolerance_percent: float = Field(default=5.0, alias="AREA_TOLERANCE_PERCENT")
    gis_default_srid: int = Field(default=4326, alias="GIS_DEFAULT_SRID")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
