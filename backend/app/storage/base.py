"""Storage backend interface.

Any adapter (local disk, MinIO/S3) implements `save` and `delete`. Callers hold the
returned object key on the attendance record and never depend on the concrete backend.
"""
from abc import ABC, abstractmethod


class StorageBackend(ABC):
    @abstractmethod
    def save(self, data: bytes, *, object_key: str, content_type: str = "image/jpeg") -> str:
        """Persist bytes under `object_key`. Returns the stored object key."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, object_key: str) -> None:
        """Remove the object. Idempotent: deleting a missing key is a no-op."""
        raise NotImplementedError

    @abstractmethod
    def exists(self, object_key: str) -> bool:
        """Return True if an object with `object_key` is stored."""
        raise NotImplementedError
