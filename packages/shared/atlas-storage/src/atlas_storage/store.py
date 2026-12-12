"""The interface every stage uses to read and write stored objects."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

KEY_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._=-]*$")
MAX_KEY_BYTES = 1024


class StorageError(Exception):
    """A storage operation failed."""


class InvalidKeyError(StorageError, ValueError):
    """A key or prefix breaks the key rules."""


class ObjectNotFoundError(StorageError):
    """No object is stored at the key."""

    def __init__(self, key: str) -> None:
        super().__init__(f"no object is stored at {key}")
        self.key = key


@dataclass(frozen=True)
class ServingHeaders:
    """How a web server in front of a store labels an object and how long readers may cache it."""

    content_type: str
    cache_control: str


class ObjectStore(Protocol):
    """Whole-object storage addressed by slash-separated keys.

    A put replaces the whole object, so a reader sees the old object or the
    new one and never a mix. A store served over HTTP keeps the headers a
    put gives with the object. A store with nowhere to keep them ignores
    them.
    """

    def get(self, key: str) -> bytes: ...

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None: ...

    def exists(self, key: str) -> bool: ...

    def list_keys(self, prefix: str) -> list[str]:
        """Return every key that starts with PREFIX, sorted."""
        ...

    def delete(self, key: str) -> None:
        """Remove the object at KEY. Removing a missing object is not an error."""
        ...


def validate_key(key: str) -> str:
    """Return KEY when it is a valid key, otherwise raise InvalidKeyError.

    A key is one or more segments joined by "/". Each segment starts with a
    letter or digit and holds only letters, digits, ".", "_", "=" and "-",
    so a key maps safely to a file path and never names a hidden file.
    """
    if not key:
        raise InvalidKeyError("a key must not be empty")
    if len(key.encode("utf-8")) > MAX_KEY_BYTES:
        raise InvalidKeyError(f"a key must be at most {MAX_KEY_BYTES} bytes, got {key!r}")
    for segment in key.split("/"):
        if not KEY_SEGMENT.match(segment):
            raise InvalidKeyError(
                f"key segment {segment!r} in {key!r} must start with a letter or digit and "
                f"hold only letters, digits, '.', '_', '=' and '-'"
            )
    return key


def validate_prefix(prefix: str) -> str:
    """Return PREFIX when every whole segment in it is valid.

    The empty prefix matches every key. A prefix may end with "/" or part
    way through a segment.
    """
    if not prefix:
        return prefix
    body = prefix.removesuffix("/")
    try:
        validate_key(body)
    except InvalidKeyError as error:
        raise InvalidKeyError(f"prefix {prefix!r} is invalid: {error}") from error
    return prefix
