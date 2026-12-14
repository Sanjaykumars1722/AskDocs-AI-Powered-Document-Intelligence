"""Centralized OpenAI client factory and availability checks."""

from typing import Optional

from fastapi import HTTPException, status
from openai import OpenAI

from app.core.config import get_settings


class OpenAIConfigError(RuntimeError):
    """Raised when OpenAI API key is missing and mock mode is disabled."""


def has_openai_key() -> bool:
    settings = get_settings()
    key = (settings.OPENAI_API_KEY or "").strip()
    return bool(key) and not key.startswith("your-") and key != "sk-..."


def is_mock_mode() -> bool:
    settings = get_settings()
    return bool(settings.ENABLE_MOCK_AI)


def get_openai_client() -> Optional[OpenAI]:
    """Return an OpenAI client when configured, or None if mock mode is enabled."""
    if has_openai_key():
        settings = get_settings()
        return OpenAI(api_key=settings.OPENAI_API_KEY.strip())
    if is_mock_mode():
        return None
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "OPENAI_API_KEY is not configured. Set OPENAI_API_KEY in backend/.env "
            "for live AI responses, or set ENABLE_MOCK_AI=true for local UI testing."
        ),
    )
