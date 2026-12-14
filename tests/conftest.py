"""Pytest configuration and isolated test fixtures for AskDocs AI Platform."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Configure an isolated temporary storage directory and local JSON DB for each test."""
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("ENABLE_MOCK_AI", "true")
    monkeypatch.setenv("ALLOW_LOCAL_DB_FALLBACK", "true")
    monkeypatch.setenv("MONGODB_URI", "mongodb://127.0.0.1:29999")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-12345")

    from app.core.config import get_settings
    get_settings.cache_clear()
    yield storage_dir
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env: Path):
    """Return a FastAPI TestClient wired to isolated storage & database."""
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
