"""Embedding generation via OpenAI Embeddings API (with optional mock fallback)."""

import hashlib
import re
from typing import List, Tuple

import numpy as np

from app.core.config import get_settings
from app.utils.openai_client import get_openai_client

MOCK_EMBEDDING_DIM = 384


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize each row vector so inner product equals cosine similarity."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return (matrix / norms).astype("float32")


def _mock_embed_texts(texts: List[str]) -> np.ndarray:
    """
    Deterministic token-hashed embedding for offline/mock UI testing.
    Uses unigrams, bigrams, and character trigrams so keyword-relevant chunks
    rank meaningfully in FAISS similarity search without an API key.
    """
    vectors = np.zeros((len(texts), MOCK_EMBEDDING_DIM), dtype="float32")
    for row_idx, text in enumerate(texts):
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        features: List[Tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 2.0))
            if len(tok) >= 3:
                for i in range(len(tok) - 2):
                    features.append((f"c:{tok[i:i+3]}", 0.5))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.5))

        if not features:
            vectors[row_idx, 0] = 1.0
            continue

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % MOCK_EMBEDDING_DIM
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vectors[row_idx, bucket] += sign * weight

    return _normalize_rows(vectors)


def generate_embeddings(texts: List[str]) -> Tuple[np.ndarray, str]:
    """
    Generate normalized float32 embeddings for a list of strings.
    Returns (embeddings_matrix, mode) where mode is 'openai' or 'mock'.
    """
    if not texts:
        return np.empty((0, MOCK_EMBEDDING_DIM), dtype="float32"), "none"

    client = get_openai_client()
    if client is None:
        return _mock_embed_texts(texts), "mock"

    settings = get_settings()
    all_vectors: List[List[float]] = []
    batch_size = 64

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        response = client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=batch,
        )
        # Preserve exact input order
        ordered = sorted(response.data, key=lambda item: item.index)
        all_vectors.extend([item.embedding for item in ordered])

    matrix = np.array(all_vectors, dtype="float32")
    return _normalize_rows(matrix), "openai"
