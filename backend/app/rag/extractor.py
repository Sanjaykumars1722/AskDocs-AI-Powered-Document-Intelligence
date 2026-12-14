"""Document text extraction and cleaning for PDF, DOCX, and TXT files."""

import re
from pathlib import Path
from typing import Any, Dict, List

from docx import Document as DocxDocument
from pypdf import PdfReader


def clean_text(raw_text: str) -> str:
    """Normalize whitespace, strip control characters, and keep readable paragraphs."""
    if not raw_text:
        return ""
    text = raw_text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    # Collapse multiple spaces/tabs on a line
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse 3+ newlines into double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_pages(file_path: Path) -> List[Dict[str, Any]]:
    """Extract cleaned text per page from a PDF file."""
    reader = PdfReader(str(file_path))
    pages: List[Dict[str, Any]] = []
    for idx, page in enumerate(reader.pages):
        extracted = clean_text(page.extract_text() or "")
        if extracted:
            pages.append({"page_number": idx + 1, "text": extracted})
    return pages


def extract_docx_pages(file_path: Path) -> List[Dict[str, Any]]:
    """Extract text from a DOCX file, grouping paragraphs into logical pages."""
    doc = DocxDocument(str(file_path))
    blocks: List[str] = []

    for para in doc.paragraphs:
        txt = clean_text(para.text)
        if txt:
            blocks.append(txt)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [clean_text(cell.text) for cell in row.cells]
            row_line = " | ".join(c for c in row_cells if c)
            if row_line:
                blocks.append(row_line)

    if not blocks:
        return []

    # Group roughly every ~2500 characters into a logical page number for citation clarity
    pages: List[Dict[str, Any]] = []
    current_blocks: List[str] = []
    current_len = 0
    page_num = 1

    for block in blocks:
        current_blocks.append(block)
        current_len += len(block)
        if current_len >= 2500:
            pages.append({"page_number": page_num, "text": "\n\n".join(current_blocks)})
            current_blocks = []
            current_len = 0
            page_num += 1

    if current_blocks:
        pages.append({"page_number": page_num, "text": "\n\n".join(current_blocks)})

    return pages


def extract_txt_pages(file_path: Path) -> List[Dict[str, Any]]:
    """Extract text from a plain-text file with encoding fallback."""
    raw_bytes = file_path.read_bytes()
    decoded = None
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            decoded = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        decoded = raw_bytes.decode("utf-8", errors="ignore")

    cleaned = clean_text(decoded)
    if not cleaned:
        return []

    # Split large text files into logical ~3000-char pages
    pages: List[Dict[str, Any]] = []
    paragraphs = cleaned.split("\n\n")
    current: List[str] = []
    curr_len = 0
    page_num = 1

    for para in paragraphs:
        current.append(para)
        curr_len += len(para)
        if curr_len >= 3000:
            pages.append({"page_number": page_num, "text": "\n\n".join(current)})
            current = []
            curr_len = 0
            page_num += 1

    if current:
        pages.append({"page_number": page_num, "text": "\n\n".join(current)})

    return pages


def extract_document_pages(file_path: Path, file_ext: str) -> List[Dict[str, Any]]:
    """Dispatch document extraction based on normalized file extension."""
    ext = file_ext.lower()
    if ext == ".pdf":
        return extract_pdf_pages(file_path)
    if ext == ".docx":
        return extract_docx_pages(file_path)
    if ext == ".txt":
        return extract_txt_pages(file_path)
    raise ValueError(f"Unsupported document extension: {ext}")
