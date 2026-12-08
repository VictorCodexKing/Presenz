"""Local-disk storage adapter.

Writes selfie binaries to a base directory on the VPS volume. Object keys are treated as
relative paths; path traversal is blocked so a malicious key cannot escape the base dir.
"""
import os
from pathlib import Path

from app.storage.base import StorageBackend


class LocalDiskStorage(StorageBackend):
    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, object_key: str) -> Path:
        # Normalize and ensure the resolved path stays within base_dir.
        candidate = (self.base_dir / object_key).resolve()
        if os.path.commonpath([candidate, self.base_dir]) != str(self.base_dir):
            raise ValueError(f"Invalid object key (path traversal): {object_key!r}")
        return candidate

    def save(self, data: bytes, *, object_key: str, content_type: str = "image/jpeg") -> str:
        path = self._resolve(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return object_key

    def delete(self, object_key: str) -> None:
        path = self._resolve(object_key)
        try:
            path.unlink()
        except FileNotFoundError:
            pass  # idempotent

    def exists(self, object_key: str) -> bool:
        return self._resolve(object_key).is_file()
