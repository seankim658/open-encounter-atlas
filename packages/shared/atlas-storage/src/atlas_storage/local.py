"""An object store kept in a local directory, for development, tests and single hosts."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from atlas_storage.store import (
    ObjectNotFoundError,
    ServingHeaders,
    StorageError,
    validate_key,
    validate_prefix,
)

FILE_MODE = 0o644


class LocalStore:
    """Store each object as a file under ROOT, at the path its key names.

    A put writes a temporary file beside the target and renames it into
    place, so a reader never sees a half-written object. Temporary files
    start with a dot, which no key segment may, so listing never returns one.
    """

    def __init__(self, root: Path) -> None:
        self._root = root

    def get(self, key: str) -> bytes:
        path = self._path(key)
        try:
            return path.read_bytes()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as error:
            raise ObjectNotFoundError(key) from error

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None:
        """Write DATA at KEY. A file keeps no headers, so HEADERS are ignored."""
        path = self._path(key)
        try:
            write_atomically(path, data)
        except OSError as error:
            raise StorageError(f"cannot write {key} to {path}: {error}") from error

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def list_keys(self, prefix: str) -> list[str]:
        validate_prefix(prefix)
        start = self._root.joinpath(*prefix.split("/")[:-1])
        if not start.is_dir():
            return []
        keys = []
        for path in start.rglob("*"):
            key = path.relative_to(self._root).as_posix()
            if path.is_file() and key.startswith(prefix) and not self._is_hidden(key):
                keys.append(key)
        return sorted(keys)

    def delete(self, key: str) -> None:
        path = self._path(key)
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            raise StorageError(f"cannot delete {key} at {path}: {error}") from error

    def _path(self, key: str) -> Path:
        return self._root.joinpath(*validate_key(key).split("/"))

    @staticmethod
    def _is_hidden(key: str) -> bool:
        return any(segment.startswith(".") for segment in key.split("/"))


def write_atomically(path: Path, data: bytes) -> None:
    """Replace PATH with DATA through a temporary file renamed into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fchmod(file.fileno(), FILE_MODE)
            os.fsync(file.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
