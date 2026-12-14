"""Safe file validation, sanitization, and per-user storage helpers."""

import re
import uuid
from pathlib import Path
from typing import Set, Tuple

from fastapi import HTTPException, UploadFile, status

ALLOWED_DOC_EXTENSIONS: Set[str] = {".pdf", ".docx", ".txt"}
ALLOWED_AUDIO_EXTENSIONS: Set[str] = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac"}
ALLOWED_VIDEO_EXTENSIONS: Set[str] = {".mp4", ".webm", ".mov", ".avi", ".mkv"}


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters from an uploaded filename."""
    base = Path(filename or "unnamed").name
    cleaned = re.sub(r"[^a-zA-Z0-9._\- ]+", "_", base).strip()
    return cleaned or f"file_{uuid.uuid4().hex[:8]}"


def get_user_storage_dir(base_storage: Path, user_id: str, category: str) -> Path:
    """Return an isolated per-user directory for documents, media, or faiss indexes."""
    safe_user = re.sub(r"[^a-zA-Z0-9_-]", "", user_id)
    if not safe_user:
        raise ValueError("Invalid user identifier for storage path.")
    target = base_storage / "users" / safe_user / category
    target.mkdir(parents=True, exist_ok=True)
    return target


async def validate_and_read_upload(
    upload: UploadFile,
    allowed_extensions: Set[str],
    max_bytes: int,
) -> Tuple[str, str, bytes]:
    """Validate uploaded file extension, non-empty content, and max byte size."""
    safe_name = sanitize_filename(upload.filename or "")
    ext = Path(safe_name).suffix.lower()
    if ext not in allowed_extensions:
        allowed_list = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed types: {allowed_list}",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB.",
        )

    return safe_name, ext, content
