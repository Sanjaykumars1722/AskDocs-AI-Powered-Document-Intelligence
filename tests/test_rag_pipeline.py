"""Tests for document extraction (PDF, DOCX, TXT), chunking, embeddings, and FAISS search."""

from pathlib import Path

import numpy as np
from docx import Document as DocxDocument

from app.rag.chunker import chunk_pages
from app.rag.embeddings import generate_embeddings
from app.rag.extractor import extract_document_pages
from app.rag.vector_store import UserFaissStore


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF containing the given ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_data = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode("latin-1")
    objs = []
    objs.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objs.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    objs.append(
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    )
    objs.append(
        f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
        + stream_data
        + b"\nendstream\nendobj\n"
    )
    objs.append(
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    body = b"%PDF-1.4\n"
    offsets = [0]
    for obj in objs:
        offsets.append(len(body))
        body += obj

    xref_pos = len(body)
    xref = [f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets[1:]:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))

    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("latin-1")
    return body + b"".join(xref) + trailer


def test_pdf_text_extraction(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(_build_minimal_pdf("AskDocs uses FAISS vector similarity search."))

    pages = extract_document_pages(pdf_path, ".pdf")
    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "FAISS vector similarity search" in pages[0]["text"]


def test_docx_and_txt_extraction(tmp_path: Path):
    docx_path = tmp_path / "notes.docx"
    doc = DocxDocument()
    doc.add_paragraph("Retrieval-Augmented Generation grounds LLM answers in uploaded files.")
    doc.save(str(docx_path))

    docx_pages = extract_document_pages(docx_path, ".docx")
    assert len(docx_pages) >= 1
    assert "Retrieval-Augmented Generation" in docx_pages[0]["text"]

    txt_path = tmp_path / "guide.txt"
    txt_path.write_text("FastAPI powers the REST API backend.\n\nMongoDB stores metadata.", encoding="utf-8")
    txt_pages = extract_document_pages(txt_path, ".txt")
    assert len(txt_pages) == 1
    assert "FastAPI powers" in txt_pages[0]["text"]


def test_text_chunking_preserves_metadata():
    long_text = " ".join(["Sentence about neural retrieval and document indexing."] * 60)
    pages = [{"page_number": 3, "text": long_text}]

    chunks = chunk_pages(
        pages=pages,
        user_id="user-1",
        document_id="doc-99",
        document_name="architecture.pdf",
        chunk_size=300,
        chunk_overlap=50,
    )
    assert len(chunks) > 2
    for idx, ch in enumerate(chunks):
        assert ch["user_id"] == "user-1"
        assert ch["document_id"] == "doc-99"
        assert ch["document_name"] == "architecture.pdf"
        assert ch["page_number"] == 3
        assert ch["chunk_index"] == idx
        assert len(ch["text"]) <= 300


def test_embedding_generation_and_faiss_search_and_delete(isolated_env: Path):
    texts = [
        "Kubernetes orchestrates containerized microservices across clusters.",
        "FAISS performs fast dense vector similarity search for embeddings.",
        "Bananas and apples are popular fruits in grocery stores.",
    ]
    embeddings, mode = generate_embeddings(texts)
    assert mode == "mock"
    assert embeddings.shape[0] == 3
    # Normalized vectors should have ~1.0 L2 norm
    norms = np.linalg.norm(embeddings, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-4)

    store = UserFaissStore(isolated_env / "faiss_test")
    chunks = [
        {"document_id": "d1", "document_name": "k8s.txt", "page_number": 1, "chunk_index": 0, "text": texts[0]},
        {"document_id": "d2", "document_name": "rag.txt", "page_number": 1, "chunk_index": 0, "text": texts[1]},
        {"document_id": "d3", "document_name": "food.txt", "page_number": 1, "chunk_index": 0, "text": texts[2]},
    ]
    store.add_chunks(chunks, embeddings)
    assert store.total_chunks() == 3

    q_vec, _ = generate_embeddings(["How does FAISS vector similarity search work?"])
    results = store.search(q_vec[0], top_k=2)
    assert len(results) == 2
    assert results[0]["document_id"] == "d2"

    # Delete d2 and confirm FAISS index rebuilds cleanly
    removed = store.delete_document("d2")
    assert removed == 1
    assert store.total_chunks() == 2
    after_delete = store.search(q_vec[0], top_k=3)
    assert all(r["document_id"] != "d2" for r in after_delete)
