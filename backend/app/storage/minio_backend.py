"""MinIO / S3-compatible storage adapter.

Implements the same `StorageBackend` interface as the local-disk adapter so switching is a
config change (`STORAGE_BACKEND=minio`). Kept as a thin, self-contained adapter; the
`minio` package is only required when this backend is selected.

To enable: add `minio` to requirements and set MINIO_* env vars in config.
"""
from io import BytesIO

from app.storage.base import StorageBackend


class MinioStorage(StorageBackend):  # pragma: no cover - exercised only when selected
    def __init__(self) -> None:
        try:
            from minio import Minio
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "STORAGE_BACKEND=minio requires the 'minio' package. "
                "Add it to requirements.txt and set MINIO_* env vars."
            ) from exc

        import os

        self._bucket = os.environ["MINIO_BUCKET"]
        self._client = Minio(
            endpoint=os.environ["MINIO_ENDPOINT"],
            access_key=os.environ["MINIO_ACCESS_KEY"],
            secret_key=os.environ["MINIO_SECRET_KEY"],
            secure=os.environ.get("MINIO_SECURE", "true").lower() == "true",
        )
        if not self._client.bucket_exists(self._bucket):
            self._client.make_bucket(self._bucket)

    def save(self, data: bytes, *, object_key: str, content_type: str = "image/jpeg") -> str:
        self._client.put_object(
            self._bucket,
            object_key,
            BytesIO(data),
            length=len(data),
            content_type=content_type,
        )
        return object_key

    def delete(self, object_key: str) -> None:
        self._client.remove_object(self._bucket, object_key)

    def exists(self, object_key: str) -> bool:
        from minio.error import S3Error

        try:
            self._client.stat_object(self._bucket, object_key)
            return True
        except S3Error:
            return False
