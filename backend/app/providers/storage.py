"""File storage abstraction. LocalStorage now; S3Storage (SSE-KMS) is the AWS target."""
import hashlib
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class StorageProvider(Protocol):
    def put(self, data: bytes, suffix: str) -> tuple[str, str]: ...  # (key, sha256)
    def get(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path | None = None):
        self.root = root or get_settings().storage_path
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:  # path traversal guard
            raise ValueError("Invalid storage key")
        return p

    def put(self, data: bytes, suffix: str) -> tuple[str, str]:
        key = f"{uuid.uuid4().hex}{suffix}"
        self._path(key).write_bytes(data)
        return key, hashlib.sha256(data).hexdigest()

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()


def get_storage() -> StorageProvider:
    # S3 implementation intentionally not built for the local POC (see LOCAL_TO_AWS_MIGRATION.md)
    return LocalStorage()
