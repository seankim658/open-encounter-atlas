"""Read a release as one tar stream, checking each part against the source manifest.

A release's parts join in name order into one tar. Each part is checked
against the size and SHA-256 its manifest records while it streams, and
nothing is kept on disk. A release that no longer matches its manifest,
such as one replaced upstream, fails rather than being read as the release
the manifest names.
"""

from __future__ import annotations

import hashlib
import io
import tarfile
from collections.abc import Generator, Iterator
from contextlib import AbstractContextManager, closing, contextmanager
from dataclasses import dataclass
from typing import IO, Protocol

from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.manifest import ReleaseAsset

DRAIN_BYTES = 1024 * 1024


class ReleaseMismatchError(Exception):
    """A release part differs from what its source manifest records."""


class PartSource(Protocol):
    """Somewhere a release's parts can be streamed from, one part at a time."""

    def open_part(
        self, release: ReleaseIdentity, asset: ReleaseAsset
    ) -> AbstractContextManager[Iterator[bytes]]: ...


@dataclass(frozen=True)
class ReleaseFile:
    """One file of a release. Its contents can be read only until the next file is taken."""

    name: str
    size: int
    contents: IO[bytes]


@contextmanager
def open_release(release: ReleaseIdentity, source: PartSource) -> Iterator[Iterator[ReleaseFile]]:
    """Yield RELEASE's files in the order the tar holds them, read front to back.

    When the block ends without an error, the rest of the release is read
    and discarded, so every part has been checked before the block's
    results are stored. A part that differs raises ReleaseMismatchError,
    either while the block reads or as it ends.
    """
    chunks = verified_chunks(release, source)
    with closing(chunks):
        reader = io.BufferedReader(ChunkReader(chunks), buffer_size=DRAIN_BYTES)
        with tarfile.open(fileobj=reader, mode="r|") as archive:
            yield regular_files(archive)
        while reader.read(DRAIN_BYTES):
            pass


def regular_files(archive: tarfile.TarFile) -> Iterator[ReleaseFile]:
    """Yield ARCHIVE's regular files, skipping folders and links.

    TarFile keeps every header it reads in an attribute its stubs leave out.
    A day's track files would grow that list by tens of megabytes, so each
    header is dropped once it is read.
    """
    while (member := archive.next()) is not None:
        archive.members.clear()  # type: ignore[attr-defined]
        contents = archive.extractfile(member) if member.isfile() else None
        if contents is not None:
            yield ReleaseFile(member.name, member.size, contents)


def verified_chunks(release: ReleaseIdentity, source: PartSource) -> Generator[bytes, None, None]:
    """Yield RELEASE's bytes part after part, raising once a part differs from its manifest."""
    for asset in release.assets:
        with source.open_part(release, asset) as chunks:
            yield from checked_part(asset, chunks)


def checked_part(asset: ReleaseAsset, chunks: Iterator[bytes]) -> Iterator[bytes]:
    """Yield ASSET's chunks, refusing it when its size or SHA-256 differs from the manifest."""
    digest = hashlib.sha256()
    received = 0
    for chunk in chunks:
        received += len(chunk)
        if received > asset.size:
            raise ReleaseMismatchError(
                f"{asset.name} is longer than the {asset.size:,} bytes its source manifest records"
            )
        digest.update(chunk)
        yield chunk
    if received != asset.size:
        raise ReleaseMismatchError(
            f"{asset.name} is {received:,} bytes, but its source manifest records {asset.size:,}"
        )
    if asset.sha256 is not None and digest.hexdigest() != asset.sha256:
        raise ReleaseMismatchError(
            f"{asset.name} has SHA-256 {digest.hexdigest()}, "
            f"but its source manifest records {asset.sha256}"
        )


class ChunkReader(io.RawIOBase):
    """Read an iterator of byte chunks as a file, front to back."""

    def __init__(self, chunks: Iterator[bytes]) -> None:
        super().__init__()
        self._chunks = chunks
        self._pending = memoryview(b"")

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: memoryview) -> int:  # type: ignore[override]
        while not self._pending:
            chunk = next(self._chunks, None)
            if chunk is None:
                return 0
            self._pending = memoryview(chunk)
        count = min(len(buffer), len(self._pending))
        buffer[:count] = self._pending[:count]
        self._pending = self._pending[count:]
        return count
