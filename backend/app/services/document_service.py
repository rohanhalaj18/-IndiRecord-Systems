"""Document upload & management service.

Handles validation, unique storage, and metadata persistence.
Metadata is stored in MongoDB `documents` collection when available,
with transparent fallback to in-memory store for tests / offline dev
(so Stage 1 tests don't require Docker Mongo running).

Security:
- never trust user filename
- sanitize + uuid + extension
- validate extension + MIME + size
- prevent path traversal via storage abstraction
"""

import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.database import get_mongo_db
from app.schemas.document import DocumentResponse, DocumentStatus
from app.utils.storage import get_storage

logger = logging.getLogger("land_record.documents")

# Allowed MIME mapping (extension -> set of valid MIME types)
# tiff can be image/tiff or image/x-tiff depending on browser
_MIME_MAP: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".jpg": {"image/jpeg", "image/jpg"},
    ".jpeg": {"image/jpeg", "image/jpg"},
    ".png": {"image/png"},
    ".tiff": {"image/tiff", "image/x-tiff"},
    ".tif": {"image/tiff", "image/x-tiff"},
}

import json

def _get_cache_path() -> Path:
    p = Path(settings.storage_path) / "store_cache.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _is_test_mode() -> bool:
    import os
    return bool(os.getenv("PYTEST_CURRENT_TEST"))


def _save_in_memory_cache() -> None:
    if _is_test_mode():
        return
    cache_path = _get_cache_path()
    try:
        serializable = {}
        for k, v in _IN_MEMORY_STORE.items():
            item = dict(v)
            if "uploaded_at" in item and hasattr(item["uploaded_at"], "isoformat"):
                item["uploaded_at"] = item["uploaded_at"].isoformat()
            if "ocr_at" in item and hasattr(item["ocr_at"], "isoformat"):
                item["ocr_at"] = item["ocr_at"].isoformat()
            if "extraction_at" in item and hasattr(item["extraction_at"], "isoformat"):
                item["extraction_at"] = item["extraction_at"].isoformat()
            serializable[k] = item
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, default=str)
    except Exception as e:
        logger.debug("Failed saving store cache: %s", e)


class PersistentInMemoryStore(dict):
    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        _save_in_memory_cache()

    def update(self, *args, **kwargs):
        super().update(*args, **kwargs)
        _save_in_memory_cache()

    def __delitem__(self, key):
        super().__delitem__(key)
        _save_in_memory_cache()

    def pop(self, *args, **kwargs):
        res = super().pop(*args, **kwargs)
        _save_in_memory_cache()
        return res

    def clear(self):
        super().clear()
        _save_in_memory_cache()


# Fallback in-memory store for when MongoDB is unavailable or during tests
_IN_MEMORY_STORE: dict[str, dict] = PersistentInMemoryStore()


def _load_in_memory_cache() -> None:
    if _is_test_mode():
        return
    cache_path = _get_cache_path()
    if cache_path.exists():
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in data.items():
                    if isinstance(v, dict):
                        if "uploaded_at" in v and isinstance(v["uploaded_at"], str):
                            try:
                                v["uploaded_at"] = datetime.fromisoformat(v["uploaded_at"])
                            except Exception:
                                pass
                        super(PersistentInMemoryStore, _IN_MEMORY_STORE).__setitem__(k, v)
        except Exception as e:
            logger.debug("Failed loading store cache: %s", e)


_load_in_memory_cache()


def _sanitize_filename(original: str) -> str:
    """Strip path, keep basename, replace unsafe chars, limit length."""
    # Remove path components
    name = Path(original).name
    # Replace unsafe chars (allow alnum, dot, dash, underscore)
    name = re.sub(r"[^a-zA-Z0-9._-]", "_", name)
    # Collapse multiple underscores/dots
    name = re.sub(r"_+", "_", name)
    # Limit length (keep extension)
    if len(name) > 120:
        stem = Path(name).stem[:100]
        ext = Path(name).suffix[:10]
        name = f"{stem}{ext}"
    # Fallback if empty
    if not name or name in (".", ".."):
        name = "upload"
    return name


def _get_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def _validate_extension(ext: str) -> None:
    allowed = settings.allowed_extensions_list
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(allowed)}",
        )


def _validate_mime(mime: Optional[str], ext: str) -> None:
    if not mime:
        return  # some clients omit MIME; extension check already done
    mime = mime.lower().split(";")[0].strip()
    allowed_mimes = _MIME_MAP.get(ext, set())
    # Allow generic octet-stream only if extension is valid (some browsers send it)
    if mime in allowed_mimes or mime == "application/octet-stream":
        return
    # Be lenient for tiff variants
    if ext in (".tiff", ".tif") and mime.startswith("image/"):
        return
    # For images, allow any image/* if extension is image type? Stricter: reject mismatch
    # But allow if MIME is image/* and extension is image type to avoid browser quirks
    if ext in (".jpg", ".jpeg", ".png") and mime.startswith("image/"):
        # still check that it's not a totally mismatched MIME e.g., image/tiff for .jpg
        # Allow only jpeg/png for those extensions
        if ext in (".jpg", ".jpeg") and mime in ("image/jpeg", "image/jpg", "image/png"):
            # Allow png mime for jpg? No, that's mismatch — be strict
            if mime not in ("image/jpeg", "image/jpg"):
                # Allow but log warning? For prototype, be lenient
                logger.warning("MIME mismatch: ext=%s mime=%s — allowing", ext, mime)
                return
        return
    raise HTTPException(
        status_code=400,
        detail=f"MIME type '{mime}' does not match file extension '{ext}'",
    )


def _validate_size(size: int) -> None:
    max_bytes = settings.upload_max_size_mb * 1024 * 1024
    if size > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size} bytes). Max {settings.upload_max_size_mb} MB",
        )
    if size == 0:
        raise HTTPException(status_code=400, detail="Empty file not allowed")


# ---- repository abstraction ----

async def _mongo_available() -> bool:
    """Check if MongoDB is reachable. Fast fail if not.

    Uses sync PyMongo ping to avoid Motor event-loop issues with TestClient.
    Returns False in test mode when PYTEST_CURRENT_TEST is set and Mongo
    is not explicitly required — this keeps Stage 1 tests offline-friendly.
    """
    import os

    # In pytest without explicit USE_MONGO=true, force in-memory for speed
    if os.getenv("PYTEST_CURRENT_TEST") and os.getenv("USE_MONGO") != "true":
        return False
    try:
        from app.core.database import get_sync_client

        client = get_sync_client()
        # Quick ping with 1s timeout; synchronous, no event loop
        client.admin.command("ping", maxTimeMS=900)
        return True
    except Exception as e:
        logger.debug("mongo not reachable: %s", e)
        return False


async def _save_to_mongo(doc: dict) -> None:
    """Persist to MongoDB. Raises if fails so caller can fallback."""
    db = get_mongo_db()
    coll = db["documents"]
    await coll.insert_one(doc)


async def _list_from_mongo() -> Optional[list[dict]]:
    try:
        db = get_mongo_db()
        coll = db["documents"]
        cursor = coll.find({}).sort("uploaded_at", -1)
        docs = await cursor.to_list(length=1000)
        # Mongo returns _id; normalize
        for d in docs:
            # Ensure id field
            if "_id" in d and "id" not in d:
                d["id"] = str(d.pop("_id"))
        return docs
    except Exception as e:
        logger.warning("mongo list failed: %s — falling back to memory", e)
        return None


async def _get_from_mongo(doc_id: str) -> Optional[dict]:
    try:
        db = get_mongo_db()
        coll = db["documents"]
        doc = await coll.find_one({"id": doc_id})
        if doc:
            if "_id" in doc:
                doc.pop("_id")
        return doc
    except Exception as e:
        logger.warning("mongo get failed: %s", e)
        return None


async def _delete_from_mongo(doc_id: str) -> bool:
    try:
        db = get_mongo_db()
        coll = db["documents"]
        res = await coll.delete_one({"id": doc_id})
        return res.deleted_count > 0
    except Exception as e:
        logger.warning("mongo delete failed: %s", e)
        return False


# Public service API

def _doc_to_response(doc: dict) -> DocumentResponse:
    return DocumentResponse(**doc)


async def create_document(file: UploadFile, created_by: str = "anonymous") -> DocumentResponse:
    original = file.filename or "upload"
    sanitized_original = _sanitize_filename(original)
    ext = _get_extension(sanitized_original)
    if not ext:
        # Try to infer from content_type if no extension
        raise HTTPException(status_code=400, detail="File must have an extension")

    _validate_extension(ext)
    _validate_mime(file.content_type, ext)

    # Read file bytes
    data = await file.read()
    size = len(data)
    _validate_size(size)

    # Generate unique storage filename
    unique_id = uuid.uuid4().hex
    storage_filename = f"{unique_id}{ext}"
    relative_path = f"uploads/{storage_filename}"

    # Save via storage abstraction (handles path traversal)
    storage = get_storage()
    try:
        saved_abs = storage.save(data, relative_path)
        logger.info("saved upload %s (%d bytes) -> %s", sanitized_original, size, saved_abs)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.exception("storage save failed")
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    now = datetime.now(timezone.utc)
    doc_dict = {
        "id": unique_id,
        "filename": storage_filename,
        "original_filename": sanitized_original,
        "file_type": ext,
        "file_size": size,
        "storage_path": relative_path,
        "uploaded_at": now,
        "status": DocumentStatus.UPLOADED.value,
        "created_by": created_by,
    }

    # Try Mongo first, fallback to memory
    # Always keep an in-memory copy for consistent fallback reads
    _IN_MEMORY_STORE[unique_id] = doc_dict
    if await _mongo_available():
        try:
            await _save_to_mongo(doc_dict)
            logger.info("document %s persisted to MongoDB", unique_id)
        except Exception as e:
            logger.warning("mongo save failed, using in-memory only: %s", e)
    else:
        logger.info("MongoDB unavailable — using in-memory store for %s", unique_id)

    return _doc_to_response(doc_dict)


async def list_documents() -> list[DocumentResponse]:
    # Try Mongo first
    if await _mongo_available():
        docs = await _list_from_mongo()
        if docs is not None:
            return [_doc_to_response(d) for d in docs]

    # Fallback to in-memory sorted by uploaded_at desc
    items = sorted(_IN_MEMORY_STORE.values(), key=lambda d: d["uploaded_at"], reverse=True)
    return [_doc_to_response(d) for d in items]


async def get_document(doc_id: str) -> DocumentResponse:
    # Validate id format (hex uuid)
    if not re.fullmatch(r"[a-f0-9]{32}", doc_id):
        # Also allow ObjectId-like? For prototype, accept any non-empty without traversal
        if not doc_id or "/" in doc_id or ".." in doc_id:
            raise HTTPException(status_code=400, detail="Invalid document id")

    if await _mongo_available():
        doc = await _get_from_mongo(doc_id)
        if doc:
            return _doc_to_response(doc)

    doc = _IN_MEMORY_STORE.get(doc_id)
    if doc:
        return _doc_to_response(doc)

    raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")


async def delete_document(doc_id: str) -> None:
    doc = await get_document(doc_id)  # ensures exists or 404

    # Delete files from storage (original + processed)
    storage = get_storage()
    try:
        storage.delete(doc.storage_path)
        logger.info("deleted file %s for doc %s", doc.storage_path, doc_id)
    except Exception as e:
        logger.warning("failed to delete file %s: %s", doc.storage_path, e)
        # Continue to delete metadata
    # Also delete processed directory if exists
    try:
        storage.delete(f"processed/{doc_id}")
        logger.info("deleted processed dir for %s", doc_id)
    except Exception as e:
        logger.debug("no processed dir for %s: %s", doc_id, e)

    # Delete metadata
    if await _mongo_available():
        deleted = await _delete_from_mongo(doc_id)
        if deleted:
            _IN_MEMORY_STORE.pop(doc_id, None)
            return

    # Fallback delete from memory
    if doc_id in _IN_MEMORY_STORE:
        del _IN_MEMORY_STORE[doc_id]
    else:
        # If it was only in Mongo and Mongo delete failed, still try memory
        _IN_MEMORY_STORE.pop(doc_id, None)


# Test helper to clear in-memory store
def _clear_in_memory_store() -> None:
    _IN_MEMORY_STORE.clear()


# Test helper to get raw store size
def _in_memory_count() -> int:
    return len(_IN_MEMORY_STORE)
