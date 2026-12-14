"""Database connection manager supporting MongoDB (Motor) with optional local JSON fallback."""

import copy
import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import get_settings

logger = logging.getLogger("askdocs.database")


def _matches_filter(doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
    """Evaluate a MongoDB-style filter dict against a document."""
    for key, expected in query.items():
        if key == "$or":
            if not any(_matches_filter(doc, sub) for sub in expected):
                return False
            continue
        val = doc.get(key)
        if isinstance(expected, dict):
            for op, target in expected.items():
                if op == "$in":
                    if val not in target:
                        return False
                elif op == "$ne":
                    if val == target:
                        return False
                elif op == "$gt":
                    if val is None or val <= target:
                        return False
                elif op == "$gte":
                    if val is None or val < target:
                        return False
                elif op == "$lt":
                    if val is None or val >= target:
                        return False
                elif op == "$lte":
                    if val is None or val > target:
                        return False
        else:
            if val != expected:
                return False
    return True


class _InsertOneResult:
    def __init__(self, inserted_id: Any):
        self.inserted_id = inserted_id


class _UpdateResult:
    def __init__(self, matched_count: int, modified_count: int):
        self.matched_count = matched_count
        self.modified_count = modified_count


class _DeleteResult:
    def __init__(self, deleted_count: int):
        self.deleted_count = deleted_count


class LocalCursor:
    """Async cursor mimicking Motor's cursor interface."""

    def __init__(self, items: List[Dict[str, Any]]):
        self._items = items
        self._sort_spec: Optional[Tuple[str, int]] = None
        self._limit_val: Optional[int] = None

    def sort(self, key_or_list: Any, direction: Optional[int] = None) -> "LocalCursor":
        if isinstance(key_or_list, list) and key_or_list:
            field, dir_val = key_or_list[0]
            self._sort_spec = (field, dir_val)
        elif isinstance(key_or_list, str):
            self._sort_spec = (key_or_list, direction if direction is not None else 1)
        return self

    def limit(self, count: int) -> "LocalCursor":
        self._limit_val = count
        return self

    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        results = [copy.deepcopy(d) for d in self._items]
        if self._sort_spec:
            field, dir_val = self._sort_spec
            results.sort(key=lambda x: str(x.get(field, "")), reverse=(dir_val < 0))
        effective_limit = self._limit_val if self._limit_val is not None else length
        if effective_limit is not None and effective_limit > 0:
            results = results[:effective_limit]
        return results


class LocalCollection:
    """Thread-safe JSON-backed collection mimicking Motor's AsyncIOMotorCollection."""

    def __init__(self, name: str, file_path: Path):
        self.name = name
        self.file_path = file_path
        self._lock = threading.RLock()
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._write_all([])

    def _read_all(self) -> List[Dict[str, Any]]:
        with self._lock:
            if not self.file_path.exists():
                return []
            try:
                raw = self.file_path.read_text(encoding="utf-8")
                data = json.loads(raw) if raw.strip() else []
                return data if isinstance(data, list) else []
            except Exception:
                return []

    def _write_all(self, docs: List[Dict[str, Any]]) -> None:
        with self._lock:
            tmp_path = self.file_path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(docs, indent=2, default=str), encoding="utf-8")
            tmp_path.replace(self.file_path)

    async def find_one(self, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._lock:
            for doc in self._read_all():
                if _matches_filter(doc, query):
                    return copy.deepcopy(doc)
        return None

    def find(self, query: Optional[Dict[str, Any]] = None) -> LocalCursor:
        q = query or {}
        with self._lock:
            matched = [doc for doc in self._read_all() if _matches_filter(doc, q)]
        return LocalCursor(matched)

    async def insert_one(self, document: Dict[str, Any]) -> _InsertOneResult:
        with self._lock:
            docs = self._read_all()
            doc_copy = copy.deepcopy(document)
            docs.append(doc_copy)
            self._write_all(docs)
            return _InsertOneResult(doc_copy.get("_id"))

    async def update_one(
        self, query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False
    ) -> _UpdateResult:
        with self._lock:
            docs = self._read_all()
            for idx, doc in enumerate(docs):
                if _matches_filter(doc, query):
                    if "$set" in update:
                        for k, v in update["$set"].items():
                            doc[k] = copy.deepcopy(v)
                    if "$push" in update:
                        for k, v in update["$push"].items():
                            existing = doc.get(k)
                            if not isinstance(existing, list):
                                existing = []
                            if isinstance(v, dict) and "$each" in v:
                                existing.extend(copy.deepcopy(v["$each"]))
                            else:
                                existing.append(copy.deepcopy(v))
                            doc[k] = existing
                    if "$inc" in update:
                        for k, v in update["$inc"].items():
                            doc[k] = (doc.get(k) or 0) + v
                    docs[idx] = doc
                    self._write_all(docs)
                    return _UpdateResult(1, 1)

            if upsert:
                new_doc = copy.deepcopy(query)
                if "$set" in update:
                    new_doc.update(copy.deepcopy(update["$set"]))
                docs.append(new_doc)
                self._write_all(docs)
                return _UpdateResult(0, 1)

        return _UpdateResult(0, 0)

    async def delete_one(self, query: Dict[str, Any]) -> _DeleteResult:
        with self._lock:
            docs = self._read_all()
            for idx, doc in enumerate(docs):
                if _matches_filter(doc, query):
                    docs.pop(idx)
                    self._write_all(docs)
                    return _DeleteResult(1)
        return _DeleteResult(0)

    async def delete_many(self, query: Dict[str, Any]) -> _DeleteResult:
        with self._lock:
            docs = self._read_all()
            remaining = [d for d in docs if not _matches_filter(d, query)]
            deleted = len(docs) - len(remaining)
            if deleted > 0:
                self._write_all(remaining)
            return _DeleteResult(deleted)

    async def count_documents(self, query: Optional[Dict[str, Any]] = None) -> int:
        q = query or {}
        with self._lock:
            return sum(1 for d in self._read_all() if _matches_filter(d, q))

    async def create_index(self, *args: Any, **kwargs: Any) -> str:
        return "local_index"


class LocalDatabase:
    """Local JSON-file database container."""

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._collections: Dict[str, LocalCollection] = {}
        self._lock = threading.RLock()

    def __getitem__(self, name: str) -> LocalCollection:
        with self._lock:
            if name not in self._collections:
                self._collections[name] = LocalCollection(name, self.base_dir / f"{name}.json")
            return self._collections[name]


class DatabaseManager:
    """Manages active database handle (MongoDB or local fallback)."""

    def __init__(self) -> None:
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Any = None
        self.backend_type: str = "uninitialized"

    async def connect(self) -> None:
        settings = get_settings()
        try:
            client = AsyncIOMotorClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=2000,
            )
            await client.admin.command("ping")
            self.client = client
            self.db = client[settings.MONGODB_DB_NAME]
            self.backend_type = "mongodb"
            await self._ensure_indexes()
            logger.info("Connected to MongoDB database '%s'.", settings.MONGODB_DB_NAME)
        except Exception as exc:
            if not settings.ALLOW_LOCAL_DB_FALLBACK:
                logger.error("MongoDB connection failed and fallback disabled: %s", exc)
                raise
            local_dir = settings.storage_path / "local_db"
            self.client = None
            self.db = LocalDatabase(local_dir)
            self.backend_type = "local_json"
            logger.warning(
                "MongoDB unreachable (%s). Using local JSON persistence at '%s'.",
                exc,
                local_dir,
            )

    async def _ensure_indexes(self) -> None:
        if self.db is None or self.backend_type != "mongodb":
            return
        await self.db["users"].create_index("email", unique=True)
        await self.db["documents"].create_index([("user_id", 1), ("created_at", -1)])
        await self.db["conversations"].create_index([("user_id", 1), ("updated_at", -1)])
        await self.db["interview_reports"].create_index([("user_id", 1), ("created_at", -1)])
        await self.db["media_files"].create_index([("user_id", 1), ("created_at", -1)])

    async def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
        self.db = None
        self.backend_type = "uninitialized"

    def collection(self, name: str) -> Any:
        if self.db is None:
            raise RuntimeError("Database is not initialized. Call connect() first.")
        return self.db[name]


db_manager = DatabaseManager()
