"""Storage abstraction — local for prototype, S3-compatible later.

Usage:
    from app.utils.storage import get_storage
    storage = get_storage()
    path = storage.save(file_bytes, "uploads/doc1.pdf")
"""

import shutil
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageBackend(Protocol):
    def save(self, data: bytes, relative_path: str) -> str:
        """Save bytes to relative_path, return absolute path."""
        ...

    def get(self, relative_path: str) -> bytes:
        ...

    def delete(self, relative_path: str) -> None:
        ...

    def exists(self, relative_path: str) -> bool:
        ...


class LocalStorage:
    """Local filesystem storage rooted at settings.storage_path."""

    def __init__(self, base_path: str | None = None) -> None:
        self.base = Path(base_path or settings.storage_path).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _full(self, relative_path: str) -> Path:
        # Prevent path traversal
        full = (self.base / relative_path).resolve()
        if not str(full).startswith(str(self.base)):
            raise ValueError(f"Path traversal detected: {relative_path}")
        return full

    def save(self, data: bytes, relative_path: str) -> str:
        dest = self._full(relative_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    def get(self, relative_path: str) -> bytes:
        return self._full(relative_path).read_bytes()

    def delete(self, relative_path: str) -> None:
        p = self._full(relative_path)
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()

    def exists(self, relative_path: str) -> bool:
        return self._full(relative_path).exists()


# ---- factory ---------------------------------------------------------------

def get_storage() -> StorageBackend:
    backend = settings.storage_backend
    if backend == "local":
        return LocalStorage()
    elif backend == "s3":
        # Placeholder for future S3Storage
        raise NotImplementedError("S3 storage not yet implemented (planned Stage 1+)")
    else:
        raise ValueError(f"Unknown storage backend: {backend}")
