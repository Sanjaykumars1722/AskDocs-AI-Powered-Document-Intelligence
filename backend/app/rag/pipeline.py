"""End-to-end RAG pipeline combining extraction, chunking, FAISS retrieval, and LLM answering."""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.rag.chunker import chunk_pages
from app.rag.embeddings import generate_embeddings
from app.rag.extractor import extract_document_pages
from app.rag.vector_store import UserFaissStore, VectorStoreDimensionError
from app.utils.file_utils import get_user_storage_dir
from app.utils.openai_client import get_openai_client

NOT_FOUND_MESSAGE = (
    "I could not find the answer to that question in your uploaded documents. "
    "Please upload a relevant document or rephrase your question."
)

SYSTEM_PROMPT = """You are AskDocs AI, a precise document question-answering assistant.
Answer the user's question ONLY using the provided document excerpts below.
Rules:
1. Do NOT use outside knowledge or invent facts not supported by the excerpts.
2. Cite sources inline using the format [Source: <document_name>, Page <page_number>].
3. If the provided excerpts do not contain enough information to answer the question, respond clearly that the answer was not found in the uploaded documents.
4. Keep your response clear, structured, and concise."""


def get_user_vector_store(user_id: str) -> UserFaissStore:
    settings = get_settings()
    faiss_dir = get_user_storage_dir(settings.storage_path, user_id, "faiss")
    return UserFaissStore(faiss_dir)


def ingest_document_to_rag(
    file_path: Path,
    file_ext: str,
    user_id: str,
    document_id: str,
    document_name: str,
) -> Tuple[int, int, str]:
    """
    Extract pages, chunk text, generate embeddings, and store vectors in user's FAISS index.
    Returns (page_count, chunk_count, embedding_mode).
    """
    pages = extract_document_pages(file_path, file_ext)
    if not pages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No readable text could be extracted from the uploaded document.",
        )

    chunks = chunk_pages(
        pages=pages,
        user_id=user_id,
        document_id=document_id,
        document_name=document_name,
    )
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document contained no indexable text chunks.",
        )

    texts = [c["text"] for c in chunks]
    embeddings, mode = generate_embeddings(texts)
    store = get_user_vector_store(user_id)

    try:
        store.add_chunks(chunks, embeddings)
    except VectorStoreDimensionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return len(pages), len(chunks), mode


def _build_mock_grounded_answer(question: str, retrieved: List[Dict[str, Any]]) -> Tuple[str, bool]:
    """Build a strictly grounded extractive answer when running in mock mode."""
    query_terms = {
        t for t in re.findall(r"[a-z0-9]{3,}", question.lower())
        if t not in {"what", "when", "where", "which", "that", "this", "with", "from", "about", "does", "have", "your"}
    }
    best_score = max((r.get("score", 0.0) for r in retrieved), default=0.0)
    # Check either embedding similarity or lexical overlap
    has_overlap = any(
        any(term in r["text"].lower() for term in query_terms) for r in retrieved
    ) if query_terms else True

    if best_score < 0.05 and not has_overlap:
        return NOT_FOUND_MESSAGE, False

    bullets: List[str] = []
    for item in retrieved[:3]:
        snippet = item["text"].replace("\n", " ").strip()
        if len(snippet) > 320:
            snippet = snippet[:317].rsplit(" ", 1)[0] + "..."
        bullets.append(
            f"- {snippet} [Source: {item['document_name']}, Page {item['page_number']}]"
        )

    answer = (
        "Based on your uploaded documents (Mock AI mode — connect OPENAI_API_KEY for full LLM synthesis):\n\n"
        + "\n".join(bullets)
    )
    return answer, True


def answer_question_with_rag(
    user_id: str,
    question: str,
    document_ids: Optional[List[str]] = None,
    top_k: Optional[int] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Retrieve relevant chunks from FAISS and generate a grounded answer."""
    settings = get_settings()
    k = top_k or settings.TOP_K_CHUNKS

    store = get_user_vector_store(user_id)
    if store.total_chunks() == 0:
        return {
            "answer": (
                "No documents have been indexed yet. Please upload a PDF, DOCX, or TXT "
                "document first so I can answer questions from your files."
            ),
            "sources": [],
            "grounded": False,
            "mode": "none",
        }

    query_vecs, embed_mode = generate_embeddings([question])
    try:
        retrieved = store.search(query_vecs[0], top_k=k, document_ids=document_ids)
    except VectorStoreDimensionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    if not retrieved:
        return {
            "answer": NOT_FOUND_MESSAGE,
            "sources": [],
            "grounded": False,
            "mode": embed_mode,
        }

    sources = [
        {
            "document_id": r["document_id"],
            "document_name": r["document_name"],
            "page_number": r["page_number"],
            "chunk_index": r["chunk_index"],
            "score": r["score"],
            "snippet": r["text"][:300] + ("..." if len(r["text"]) > 300 else ""),
        }
        for r in retrieved
    ]

    client = get_openai_client()
    if client is None:
        mock_answer, grounded = _build_mock_grounded_answer(question, retrieved)
        return {
            "answer": mock_answer,
            "sources": sources if grounded else [],
            "grounded": grounded,
            "mode": "mock",
        }

    context_blocks = []
    for idx, item in enumerate(retrieved, start=1):
        context_blocks.append(
            f"[Excerpt {idx} | Document: {item['document_name']} | Page: {item['page_number']} | Score: {item['score']}]\n"
            f"{item['text']}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    messages: List[Dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if chat_history:
        for msg in chat_history[-6:]:
            if msg.get("role") in ("user", "assistant") and msg.get("content"):
                messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append(
        {
            "role": "user",
            "content": (
                f"Document Excerpts:\n{context_text}\n\n"
                f"User Question: {question}"
            ),
        }
    )

    completion = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=messages,
        temperature=0.2,
        max_tokens=900,
    )
    answer_text = (completion.choices[0].message.content or "").strip()
    not_found_phrases = (
        "not found in the uploaded documents",
        "could not find",
        "do not contain",
        "no information about",
    )
    grounded = not any(phrase in answer_text.lower() for phrase in not_found_phrases)

    return {
        "answer": answer_text or NOT_FOUND_MESSAGE,
        "sources": sources if grounded else [],
        "grounded": grounded,
        "mode": "openai",
    }
