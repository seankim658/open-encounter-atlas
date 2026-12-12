"""Copy staging from the private store to a local folder, in the published layout.

The site can then be run against the copy, so a maintainer can replay files
before they are released. Storage is named by the same environment
variables the stages read, such as ATLAS_STORAGE_URL.

The copy is built in a folder beside the output and checked against the
staged index before it replaces the output, so a copy that fails, or that
catches staging partway through a rebuild, leaves the earlier copy in
place. Files already in the earlier copy are reused when their bytes still
match the staged index, so the copy always holds the files that index
describes.

uv run python scripts/copy_staging.py [OUTPUT_DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from atlas_schemas.publish_index import PublishedFile, PublishIndexError, parse_index
from atlas_schemas.published import INDEX_PATH, STAGING_PREFIX
from atlas_storage.settings import open_storage, settings_from_environment
from atlas_storage.store import ObjectStore, StorageError

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data" / "staging"


class StagingCopyError(Exception):
    """Staging could not be copied, or the copy would not match it."""


@dataclass(frozen=True)
class CopyReport:
    downloaded: int
    reused: int
    bytes_downloaded: int


def copy_staging(store: ObjectStore, output: Path) -> CopyReport:
    """Replace OUTPUT with a checked copy of the staged files in STORE."""
    check_output(output)
    keys = store.list_keys(STAGING_PREFIX)
    if STAGING_PREFIX + INDEX_PATH not in keys:
        raise StagingCopyError(f"staging must hold {INDEX_PATH}, but it holds none")
    partial = output.with_name(f"{output.name}.partial")
    if partial.exists():
        shutil.rmtree(partial)
    try:
        report = download(store, keys, output, partial)
        check_copy(partial)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    replace_folder(partial, output)
    return report


def check_output(output: Path) -> None:
    """Fail unless OUTPUT is absent, empty, or an earlier copy, so nothing else is replaced."""
    if not output.exists():
        return
    if not output.is_dir():
        raise StagingCopyError(f"{output} must be a folder, but it is a file")
    if any(output.iterdir()) and not (output / INDEX_PATH).is_file():
        raise StagingCopyError(
            f"{output} must be empty or an earlier staging copy holding {INDEX_PATH}, "
            "so the copy never replaces anything else"
        )


def download(store: ObjectStore, keys: list[str], earlier: Path, partial: Path) -> CopyReport:
    """Write every key's object into PARTIAL, reusing EARLIER's files that still match."""
    listed = listed_files(store.get(STAGING_PREFIX + INDEX_PATH))
    downloaded = reused = bytes_downloaded = 0
    for key in keys:
        path = key.removeprefix(STAGING_PREFIX)
        target = partial / path
        target.parent.mkdir(parents=True, exist_ok=True)
        expected = listed.get(path)
        if expected is not None and matches(earlier / path, expected):
            shutil.copyfile(earlier / path, target)
            reused += 1
            continue
        data = store.get(key)
        target.write_bytes(data)
        downloaded += 1
        bytes_downloaded += len(data)
    return CopyReport(downloaded, reused, bytes_downloaded)


def check_copy(copy: Path) -> None:
    """Fail unless every file COPY's index lists is there with the listed size and SHA-256."""
    for path, expected in listed_files((copy / INDEX_PATH).read_bytes()).items():
        if not matches(copy / path, expected):
            raise StagingCopyError(
                f"{path} must have the size and SHA-256 the staged index lists, but the "
                "copy differs, so staging probably changed during the copy; run it again"
            )


def listed_files(index: bytes) -> dict[str, PublishedFile]:
    """Return the files INDEX lists, by published path."""
    parsed = parse_index(index, STAGING_PREFIX + INDEX_PATH)
    return {file.path: file for entry in parsed.entries for file in entry.files}


def matches(path: Path, expected: PublishedFile) -> bool:
    if not path.is_file() or path.stat().st_size != expected.bytes:
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected.sha256


def replace_folder(new: Path, output: Path) -> None:
    """Put NEW in OUTPUT's place, removing the folder it replaces."""
    if not output.exists():
        new.replace(output)
        return
    retired = output.with_name(f"{output.name}.old")
    if retired.exists():
        shutil.rmtree(retired)
    output.replace(retired)
    new.replace(output)
    shutil.rmtree(retired)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT)
    output = parser.parse_args().output.resolve()
    try:
        store = open_storage(settings_from_environment(os.environ))
        report = copy_staging(store, output)
    except (StorageError, StagingCopyError, PublishIndexError) as error:
        raise SystemExit(f"cannot copy staging: {error}") from error
    print(
        f"staging copied to {output}: {report.downloaded} files downloaded "
        f"({report.bytes_downloaded:,} bytes), {report.reused} reused"
    )


if __name__ == "__main__":
    main()
