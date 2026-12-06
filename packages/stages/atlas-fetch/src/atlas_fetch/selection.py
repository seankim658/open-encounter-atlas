"""Choose which release serves a date, or say why none can.

The largest usable release wins, since a server that restarted during the
day writes a smaller archive. A release is passed over while it is still
uploading, which leaves the date missing until a later run finds it
finished. A release whose files do not form one clear archive is passed
over too, and when nothing else is left the date fails, naming it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from atlas_fetch.github import UpstreamRelease
from atlas_fetch.lookup import Candidate
from atlas_schemas.manifest import SourceStatus

PART_SIZE = 2_000_000_000
WHOLE_SUFFIX = ".tar"
PART_SUFFIX = re.compile(r"^\.tar\.([a-z]{2})$")
UPLOADED = "uploaded"
LETTERS = "abcdefghijklmnopqrstuvwxyz"


@dataclass(frozen=True)
class PassedOver:
    """A release that cannot be used, and whether it can never become usable as it stands."""

    tag: str
    reason: str
    malformed: bool


@dataclass(frozen=True)
class Selection:
    status: SourceStatus
    chosen: Candidate | None
    error: str | None
    passed_over: tuple[PassedOver, ...]


def select_release(candidates: Sequence[Candidate]) -> Selection:
    """Choose the largest usable candidate. On a tie the earlier candidate wins."""
    usable = []
    passed_over = []
    for candidate in candidates:
        problem = release_problem(candidate.release)
        if problem is None:
            usable.append(candidate)
        else:
            passed_over.append(problem)
    if usable:
        chosen = max(usable, key=lambda candidate: total_size(candidate.release))
        return Selection(SourceStatus.OK, chosen, None, tuple(passed_over))
    malformed = [problem for problem in passed_over if problem.malformed]
    if malformed:
        error = "; ".join(f"{problem.tag} {problem.reason}" for problem in malformed)
        return Selection(SourceStatus.FAILED, None, error, tuple(passed_over))
    return Selection(SourceStatus.MISSING, None, None, tuple(passed_over))


def total_size(release: UpstreamRelease) -> int:
    return sum(asset.size for asset in release.assets)


def release_problem(release: UpstreamRelease) -> PassedOver | None:
    """Say why RELEASE cannot be used, or None when it can."""
    if reason := shape_problem(release):
        return PassedOver(release.tag_name, reason, malformed=True)
    if reason := upload_problem(release):
        return PassedOver(release.tag_name, reason, malformed=False)
    return None


def shape_problem(release: UpstreamRelease) -> str | None:
    """Say why RELEASE's files do not form one whole .tar or one run of split parts."""
    tag = release.tag_name
    suffixes = sorted(asset.name.removeprefix(tag) for asset in release.assets)
    unexpected = [s for s in suffixes if s != WHOLE_SUFFIX and not PART_SUFFIX.match(s)]
    if unexpected:
        names = ", ".join(asset.name for asset in release.assets)
        return f"holds files other than {tag}.tar or its split parts: {names}"
    parts = [suffix for suffix in suffixes if suffix != WHOLE_SUFFIX]
    if parts and WHOLE_SUFFIX in suffixes:
        return "holds both a whole .tar and split parts, so its archive is unclear"
    expected = [f"{WHOLE_SUFFIX}.{part_letters(index)}" for index in range(len(parts))]
    if parts != expected:
        return f"has split parts {', '.join(parts)}, which do not run in order from .tar.aa"
    return None


def upload_problem(release: UpstreamRelease) -> str | None:
    """Say why RELEASE is still uploading, or None when every file is in place.

    Split parts are cut at PART_SIZE bytes and uploaded one at a time, so a
    last part of exactly that size means more parts are still to come. The
    release's shape must already have been checked.
    """
    if not release.assets:
        return "has no files yet"
    for asset in release.assets:
        if asset.state != UPLOADED:
            return f"is still uploading, {asset.name} is {asset.state}"
    last = max(release.assets, key=lambda asset: asset.name)
    is_split = last.name != release.tag_name + WHOLE_SUFFIX
    if is_split and last.size == PART_SIZE:
        return f"is still uploading, its last part {last.name} is a full {PART_SIZE:,} bytes"
    return None


def part_letters(index: int) -> str:
    """Name the split part at INDEX the way split does, aa, ab and on to zz."""
    return LETTERS[index // len(LETTERS)] + LETTERS[index % len(LETTERS)]
