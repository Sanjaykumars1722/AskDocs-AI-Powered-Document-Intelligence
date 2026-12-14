"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AskDocs AI Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    # Authentication & Security
    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # OpenAI Configuration
    OPENAI_API_KEY: str = ""
    OPENAI_CHAT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_WHISPER_MODEL: str = "whisper-1"

    # Optional Mock AI mode for UI testing without an API key
    ENABLE_MOCK_AI: bool = False

    # MongoDB Configuration
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "askdocs_ai"
    ALLOW_LOCAL_DB_FALLBACK: bool = True

    # Storage & Limits
    STORAGE_DIR: str = str(BACKEND_DIR / "storage")
    MAX_DOC_SIZE_MB: int = 25
    MAX_MEDIA_SIZE_MB: int = 50

    # RAG Configuration
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 150
    TOP_K_CHUNKS: int = 5

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        return p.resolve()

    @property
    def max_doc_size_bytes(self) -> int:
        return self.MAX_DOC_SIZE_MB * 1024 * 1024

    @property
    def max_media_size_bytes(self) -> int:
        return self.MAX_MEDIA_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
