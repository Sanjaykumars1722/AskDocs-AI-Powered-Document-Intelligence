"""Text chunking with metadata preservation using LangChain RecursiveCharacterTextSplitter."""

from typing import Any, Dict, List

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings


def chunk_pages(
    pages: List[Dict[str, Any]],
    user_id: str,
    document_id: str,
    document_name: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> List[Dict[str, Any]]:
    """Split extracted pages into overlapping chunks while preserving page & doc metadata."""
    settings = get_settings()
    size = chunk_size or settings.CHUNK_SIZE
    overlap = chunk_overlap or settings.CHUNK_OVERLAP

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: List[Dict[str, Any]] = []
    global_chunk_idx = 0

    for page in pages:
        page_num = int(page["page_number"])
        page_text = page["text"]
        split_texts = splitter.split_text(page_text)
        for piece in split_texts:
            cleaned_piece = piece.strip()
            if not cleaned_piece:
                continue
            chunks.append(
                {
                    "user_id": user_id,
                    "document_id": document_id,
                    "document_name": document_name,
                    "page_number": page_num,
                    "chunk_index": global_chunk_idx,
                    "text": cleaned_piece,
                }
            )
            global_chunk_idx += 1

    return chunks
