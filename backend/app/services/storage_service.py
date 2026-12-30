"""Private local file storage with randomized UUID keys and path-traversal protection."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError


def _storage_root() -> Path:
    root = Path(get_settings().storage_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_private_bytes(data: bytes, extension: str) -> tuple[str, str]:
    """Save bytes under a randomized UUID filename. Returns (storage_key, sha256)."""
    safe_ext = extension.lower().strip()
    if safe_ext not in (".pdf", ".docx"):
        raise AppError(400, "unsupported_extension", "Only .pdf and .docx files are permitted.")
    key = f"{uuid.uuid4().hex}{safe_ext}"
    root = _storage_root()
    target = (root / key).resolve()
    if target.parent != root:
        raise AppError(400, "invalid_path", "Invalid storage path.")
    target.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    return key, digest


def read_private_bytes(storage_key: str) -> bytes:
    if not storage_key or "/" in storage_key or "\\" in storage_key or ".." in storage_key:
        raise AppError(400, "invalid_key", "Invalid storage key.")
    root = _storage_root()
    target = (root / storage_key).resolve()
    if target.parent != root or not target.is_file():
        raise AppError(404, "file_not_found", "Stored file could not be found.")
    return target.read_bytes()


def delete_private_file(storage_key: str) -> None:
    if not storage_key or "/" in storage_key or "\\" in storage_key or ".." in storage_key:
        return
    root = _storage_root()
    target = (root / storage_key).resolve()
    if target.parent == root and target.is_file():
        try:
            target.unlink()
        except OSError:
            pass
