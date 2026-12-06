"""Find the release each allowed instance published for a date.

adsb.lol publishes each year's releases in its own repository, and a year's
repository can also hold copies of the last days of the year before. Those
copies have the same tag but different bytes, so the date's own year is
searched first, and the next year only for a December date it lacks.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from atlas_fetch.github import UpstreamRelease

REPOSITORY_OWNER = "adsblol"
DECEMBER = 12


class ReleaseSource(Protocol):
    def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None: ...


@dataclass(frozen=True)
class Candidate:
    """A release one allowed instance published for a date, and the repository holding it."""

    instance: str
    repository: str
    release: UpstreamRelease


def repository_for(year: int) -> str:
    return f"{REPOSITORY_OWNER}/globe_history_{year}"


def release_tag(date: dt.date, instance: str) -> str:
    """Name the tag of INSTANCE's release for DATE, such as v2026.11.29-planes-readsb-prod-0."""
    return f"v{date:%Y.%m.%d}-planes-{instance}"


def repositories_to_search(date: dt.date) -> list[str]:
    """List the repositories that can hold DATE's releases, in the order to search them."""
    repositories = [repository_for(date.year)]
    if date.month == DECEMBER:
        repositories.append(repository_for(date.year + 1))
    return repositories


def find_candidates(
    source: ReleaseSource, date: dt.date, instances: Sequence[str]
) -> list[Candidate]:
    """Return the release of each instance that published one, in the order of INSTANCES."""
    candidates = []
    for instance in instances:
        candidate = find_candidate(source, date, instance)
        if candidate is not None:
            candidates.append(candidate)
    return candidates


def find_candidate(source: ReleaseSource, date: dt.date, instance: str) -> Candidate | None:
    tag = release_tag(date, instance)
    for repository in repositories_to_search(date):
        release = source.release_by_tag(repository, tag)
        if release is not None:
            return Candidate(instance, repository, release)
    return None
