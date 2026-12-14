"""Per-user isolated FAISS vector store with metadata and clean deletion support."""

import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import faiss
import numpy as np


class VectorStoreDimensionError(ValueError):
    """Raised when incoming embeddings dimension differs from the stored FAISS index."""


class UserFaissStore:
    """Manages an isolated FAISS IndexFlatIP (cosine similarity) for a single user."""

    def __init__(self, index_dir: Path):
        self.index_dir = index_dir
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.index_dir / "index.faiss"
        self.vectors_path = self.index_dir / "vectors.npy"
        self.metadata_path = self.index_dir / "metadata.json"
        self._lock = threading.RLock()

    def _load_state(self) -> tuple[Optional[faiss.Index], Optional[np.ndarray], List[Dict[str, Any]]]:
        if not self.index_path.exists() or not self.metadata_path.exists():
            return None, None, []
        index = faiss.read_index(str(self.index_path))
        metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        vectors = np.load(str(self.vectors_path)) if self.vectors_path.exists() else None
        return index, vectors, metadata

    def _save_state(
        self,
        index: Optional[faiss.Index],
        vectors: Optional[np.ndarray],
        metadata: List[Dict[str, Any]],
    ) -> None:
        if index is None or vectors is None or len(metadata) == 0:
            for p in (self.index_path, self.vectors_path, self.metadata_path):
                if p.exists():
                    p.unlink()
            return

        faiss.write_index(index, str(self.index_path))
        np.save(str(self.vectors_path), vectors.astype("float32"))
        self.metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    def add_chunks(self, chunks: List[Dict[str, Any]], embeddings: np.ndarray) -> int:
        """Append chunks and normalized embeddings to the user's FAISS index."""
        if not chunks or embeddings.shape[0] == 0:
            return 0
        if len(chunks) != embeddings.shape[0]:
            raise ValueError("Chunks count must match embeddings row count.")

        with self._lock:
            index, existing_vectors, metadata = self._load_state()
            dim = embeddings.shape[1]

            if index is None:
                index = faiss.IndexFlatIP(dim)
                new_vectors = embeddings.astype("float32")
            else:
                if index.d != dim:
                    raise VectorStoreDimensionError(
                        f"Embedding dimension mismatch (index has {index.d}, got {dim}). "
                        "Delete existing documents before switching between Mock AI and OpenAI embeddings."
                    )
                new_vectors = (
                    np.vstack([existing_vectors, embeddings.astype("float32")])
                    if existing_vectors is not None
                    else embeddings.astype("float32")
                )

            index.add(embeddings.astype("float32"))
            metadata.extend(chunks)
            self._save_state(index, new_vectors, metadata)
            return len(chunks)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Search the user's FAISS index and return top-k chunks with similarity scores."""
        if query_embedding.ndim == 1:
            query_embedding = query_embedding.reshape(1, -1)

        with self._lock:
            index, _, metadata = self._load_state()
            if index is None or index.ntotal == 0 or not metadata:
                return []

            if index.d != query_embedding.shape[1]:
                raise VectorStoreDimensionError(
                    f"Query embedding dimension ({query_embedding.shape[1]}) does not match "
                    f"stored index dimension ({index.d}). Re-upload documents if you switched AI modes."
                )

            doc_filter = set(document_ids) if document_ids else None
            fetch_k = min(index.ntotal, top_k * 5 if doc_filter else top_k)
            scores, indices = index.search(query_embedding.astype("float32"), fetch_k)

            results: List[Dict[str, Any]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(metadata):
                    continue
                item = dict(metadata[idx])
                if doc_filter and item.get("document_id") not in doc_filter:
                    continue
                item["score"] = round(float(score), 4)
                results.append(item)
                if len(results) >= top_k:
                    break

            return results

    def delete_document(self, document_id: str) -> int:
        """Remove all chunks belonging to a document and rebuild the FAISS index."""
        with self._lock:
            index, vectors, metadata = self._load_state()
            if index is None or not metadata:
                return 0

            keep_indices = [
                i for i, item in enumerate(metadata) if item.get("document_id") != document_id
            ]
            removed_count = len(metadata) - len(keep_indices)
            if removed_count == 0:
                return 0

            if not keep_indices:
                self._save_state(None, None, [])
                return removed_count

            new_metadata = [metadata[i] for i in keep_indices]
            if vectors is not None and len(vectors) == len(metadata):
                new_vectors = vectors[keep_indices].astype("float32")
                new_index = faiss.IndexFlatIP(new_vectors.shape[1])
                new_index.add(new_vectors)
                self._save_state(new_index, new_vectors, new_metadata)
            else:
                self._save_state(None, None, [])

            return removed_count

    def total_chunks(self) -> int:
        with self._lock:
            _, _, metadata = self._load_state()
            return len(metadata)
