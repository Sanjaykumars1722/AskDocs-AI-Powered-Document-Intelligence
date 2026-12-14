"""Document upload, indexing, listing, and deletion service."""

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.database import db_manager
from app.models.schemas import DocumentOut
from app.rag.pipeline import get_user_vector_store, ingest_document_to_rag
from app.utils.file_utils import (
    ALLOWED_DOC_EXTENSIONS,
    get_user_storage_dir,
    validate_and_read_upload,
)

logger = logging.getLogger("askdocs.services.documents")


def _to_doc_out(doc: Dict[str, Any]) -> DocumentOut:
    return DocumentOut(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        filename=doc["filename"],
        file_type=doc["file_type"],
        file_size_bytes=int(doc["file_size_bytes"]),
        page_count=int(doc.get("page_count", 0)),
        chunk_count=int(doc.get("chunk_count", 0)),
        status=doc.get("status", "indexed"),
        created_at=doc["created_at"],
        error_message=doc.get("error_message"),
    )


async def upload_and_index_document(user_id: str, file: UploadFile) -> DocumentOut:
    settings = get_settings()
    safe_name, ext, content = await validate_and_read_upload(
        upload=file,
        allowed_extensions=ALLOWED_DOC_EXTENSIONS,
        max_bytes=settings.max_doc_size_bytes,
    )

    doc_id = str(uuid.uuid4())
    user_docs_dir = get_user_storage_dir(settings.storage_path, user_id, "documents")
    stored_path = user_docs_dir / f"{doc_id}_{safe_name}"
    stored_path.write_bytes(content)

    try:
        page_count, chunk_count, embed_mode = ingest_document_to_rag(
            file_path=stored_path,
            file_ext=ext,
            user_id=user_id,
            document_id=doc_id,
            document_name=safe_name,
        )
    except HTTPException:
        if stored_path.exists():
            stored_path.unlink()
        raise
    except Exception as exc:
        if stored_path.exists():
            stored_path.unlink()
        logger.exception("Failed to index document '%s': %s", safe_name, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document: {exc}",
        ) from exc

    doc_record = {
        "_id": doc_id,
        "user_id": user_id,
        "filename": safe_name,
        "file_type": ext.lstrip(".").upper(),
        "file_size_bytes": len(content),
        "storage_path": str(stored_path),
        "page_count": page_count,
        "chunk_count": chunk_count,
        "embedding_mode": embed_mode,
        "status": "indexed",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db_manager.collection("documents").insert_one(doc_record)
    logger.info("Indexed document %s (%d pages, %d chunks) for user %s", safe_name, page_count, chunk_count, user_id)
    return _to_doc_out(doc_record)


async def list_user_documents(user_id: str) -> List[DocumentOut]:
    cursor = db_manager.collection("documents").find({"user_id": user_id}).sort("created_at", -1)
    docs = await cursor.to_list(length=200)
    return [_to_doc_out(d) for d in docs]


async def delete_user_document(user_id: str, document_id: str) -> None:
    col = db_manager.collection("documents")
    doc = await col.find_one({"_id": document_id, "user_id": user_id})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Remove vectors from user's isolated FAISS index
    store = get_user_vector_store(user_id)
    store.delete_document(document_id)

    # Remove file on disk
    raw_path = doc.get("storage_path")
    if raw_path:
        p = Path(raw_path)
        if p.exists():
            p.unlink()

    await col.delete_one({"_id": document_id, "user_id": user_id})
    logger.info("Deleted document %s for user %s", document_id, user_id)
