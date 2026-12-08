"""Storage backend factory.

Selects the configured storage adapter. For v1 the default is local disk; the MinIO/S3
adapter implements the same `StorageBackend` interface so switching is a config change.
"""
from functools import lru_cache

from app.core.config import settings
from app.storage.base import StorageBackend
from app.storage.local import LocalDiskStorage


@lru_cache
def get_storage() -> StorageBackend:
    backend = settings.storage_backend.lower()
    if backend == "local":
        return LocalDiskStorage(base_dir=settings.storage_local_dir)
    if backend == "minio":
        # Imported lazily so the minio dependency is only needed when selected.
        from app.storage.minio_backend import MinioStorage

        return MinioStorage()
    raise ValueError(f"Unknown storage_backend: {settings.storage_backend!r}")
