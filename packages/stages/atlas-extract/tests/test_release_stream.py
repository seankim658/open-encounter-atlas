from __future__ import annotations

import hashlib
import io
import tarfile
import tracemalloc
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from atlas_extract.release import ChunkReader, ReleaseMismatchError, open_release
from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.manifest import ReleaseAsset

TAG = "v2026.11.29-planes-readsb-prod-0"
MEMBERS = {
    "acas/acas.json.gz": b"advisories" * 50,
    "traces/a5/trace_full_a71aa5.json": b"track" * 2000,
    "traces/e6/trace_full_a8c6e8.json": b"other" * 3000,
}
PART_BYTES = 10_240


def tar_bytes(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        folder = tarfile.TarInfo("traces")
        folder.type = tarfile.DIRTYPE
        archive.addfile(folder)
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def split(data: bytes) -> dict[str, bytes]:
    parts = [data[start : start + PART_BYTES] for start in range(0, len(data), PART_BYTES)]
    return {f"{TAG}.tar.a{chr(ord('a') + index)}": part for index, part in enumerate(parts)}


def identity(parts: dict[str, bytes], with_digests: bool = True) -> ReleaseIdentity:
    assets = tuple(
        ReleaseAsset(
            name=name,
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest() if with_digests else None,
        )
        for name, data in parts.items()
    )
    return ReleaseIdentity(repository="adsblol/globe_history_2026", release_tag=TAG, assets=assets)


class FakeParts:
    """Serve each part in small chunks, recording which parts were opened and closed."""

    def __init__(self, parts: dict[str, bytes]) -> None:
        self.parts = parts
        self.opened: list[str] = []
        self.closed: list[str] = []

    @contextmanager
    def open_part(self, release: ReleaseIdentity, asset: ReleaseAsset) -> Iterator[Iterator[bytes]]:
        self.opened.append(asset.name)
        data = self.parts[asset.name]
        try:
            yield (data[start : start + 1000] for start in range(0, len(data), 1000))
        finally:
            self.closed.append(asset.name)


def read_all(release: ReleaseIdentity, source: FakeParts) -> dict[str, bytes]:
    found = {}
    with open_release(release, source) as files:
        for file in files:
            assert file.size == len(MEMBERS[file.name])
            found[file.name] = file.contents.read()
    return found


def read_nothing(release: ReleaseIdentity, source: FakeParts) -> None:
    with open_release(release, source):
        pass


def stop_after_one_member(release: ReleaseIdentity, source: FakeParts) -> None:
    with open_release(release, source) as files:
        next(files)
        raise RuntimeError("stop")


def test_split_release_reads_as_one_tar_in_stream_order_without_folders() -> None:
    parts = split(tar_bytes(MEMBERS))
    assert len(parts) > 2
    source = FakeParts(parts)
    found = read_all(identity(parts), source)
    assert found == MEMBERS
    assert list(found) == list(MEMBERS)
    assert source.opened == source.closed == list(parts)


def test_whole_tar_release_reads() -> None:
    parts = {f"{TAG}.tar": tar_bytes(MEMBERS)}
    assert read_all(identity(parts), FakeParts(parts)) == MEMBERS


def test_part_without_a_digest_is_checked_by_size_only() -> None:
    parts = split(tar_bytes(MEMBERS))
    assert read_all(identity(parts, with_digests=False), FakeParts(parts)) == MEMBERS


def test_release_is_checked_to_the_end_when_the_block_reads_nothing() -> None:
    parts = split(tar_bytes(MEMBERS))
    release = identity(parts)
    last = next(reversed(parts))
    parts[last] = parts[last][:-1] + b"\x01"
    with pytest.raises(ReleaseMismatchError, match=f"{last} has SHA-256"):
        read_nothing(release, FakeParts(parts))


def test_changed_part_fails_naming_both_digests() -> None:
    parts = split(tar_bytes(MEMBERS))
    release = identity(parts)
    first = next(iter(parts))
    parts[first] = b"\x00" * len(parts[first])
    expected = release.assets[0].sha256
    with pytest.raises(ReleaseMismatchError, match=f"but its source manifest records {expected}"):
        read_all(release, FakeParts(parts))


def test_short_part_fails_naming_both_sizes() -> None:
    parts = split(tar_bytes(MEMBERS))
    release = identity(parts)
    first = next(iter(parts))
    parts[first] = parts[first][:-24]
    with pytest.raises(ReleaseMismatchError, match=r"is 10,216 bytes, but .* records 10,240"):
        read_all(release, FakeParts(parts))


def test_long_part_fails_before_its_extra_bytes_are_read() -> None:
    parts = split(tar_bytes(MEMBERS))
    release = identity(parts)
    first = next(iter(parts))
    parts[first] += b"\x00" * 5000
    source = FakeParts(parts)
    with pytest.raises(ReleaseMismatchError, match="is longer than the 10,240 bytes"):
        read_all(release, source)
    assert source.opened == source.closed == [first]


def test_error_in_the_block_closes_the_open_part() -> None:
    parts = split(tar_bytes(MEMBERS))
    source = FakeParts(parts)
    with pytest.raises(RuntimeError, match="stop"):
        stop_after_one_member(identity(parts), source)
    assert source.opened == source.closed


def test_file_headers_do_not_pile_up_in_memory() -> None:
    many = {
        f"traces/{index % 256:02x}/trace_full_{index:06x}.json": b"x" for index in range(20_000)
    }
    parts = {f"{TAG}.tar": tar_bytes(many)}
    tracemalloc.start()
    try:
        with open_release(identity(parts), FakeParts(parts)) as files:
            count = sum(1 for _file in files)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert count == len(many)
    assert peak < 3_000_000


def test_chunk_reader_reads_across_chunk_edges() -> None:
    reader = ChunkReader(iter([b"ab", b"", b"cde", b"f"]))
    buffer = bytearray(4)
    assert reader.readinto(memoryview(buffer)) == 2
    assert reader.read(10) == b"cde"
    assert reader.read(10) == b"f"
    assert reader.read(10) == b""
