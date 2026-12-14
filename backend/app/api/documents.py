"""Document upload, listing, and deletion endpoints."""

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.api.deps import get_current_user
from app.models.schemas import (
    DocumentListResponse,
    DocumentUploadResponse,
    UserPublic,
)
from app.services.document_service import (
    delete_user_document,
    list_user_documents,
    upload_and_index_document,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: UserPublic = Depends(get_current_user),
) -> DocumentUploadResponse:
    doc = await upload_and_index_document(current_user.id, file)
    return DocumentUploadResponse(
        document=doc,
        message=f"Successfully indexed '{doc.filename}' ({doc.chunk_count} chunks across {doc.page_count} page(s)).",
    )


@router.get("", response_model=DocumentListResponse)
async def get_documents(
    current_user: UserPublic = Depends(get_current_user),
) -> DocumentListResponse:
    docs = await list_user_documents(current_user.id)
    return DocumentListResponse(documents=docs, total=len(docs))


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> dict:
    await delete_user_document(current_user.id, document_id)
    return {"message": "Document and its vector embeddings deleted successfully.", "document_id": document_id}
