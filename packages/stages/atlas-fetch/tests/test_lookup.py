from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from atlas_fetch.github import UpstreamRelease
from atlas_fetch.lookup import (
    find_candidate,
    find_candidates,
    release_tag,
    repositories_to_search,
)

RECORDINGS = Path(__file__).parent / "recordings"
INSTANCES = ("readsb-prod-0", "readsb-staging-0")
HISTORY_2025 = "adsblol/globe_history_2025"
HISTORY_2026 = "adsblol/globe_history_2026"
HISTORY_2027 = "adsblol/globe_history_2027"


def release_from(name: str) -> UpstreamRelease:
    body = json.loads((RECORDINGS / f"{name}.json").read_text())["body"]
    return UpstreamRelease.model_validate(body)


class FakeSource:
    """Hold releases by repository and tag, and keep every lookup asked of it."""

    def __init__(self, releases: dict[tuple[str, str], UpstreamRelease]) -> None:
        self.releases = releases
        self.asked: list[tuple[str, str]] = []

    def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None:
        self.asked.append((repository, tag))
        return self.releases.get((repository, tag))


def test_tag_names_the_date_and_instance() -> None:
    assert release_tag(dt.date(2026, 11, 29), "readsb-prod-0") == (
        "v2026.11.29-planes-readsb-prod-0"
    )
    assert release_tag(dt.date(2026, 1, 2), "readsb-staging-0") == (
        "v2026.01.02-planes-readsb-staging-0"
    )


def test_only_december_dates_reach_into_the_next_year() -> None:
    assert repositories_to_search(dt.date(2026, 11, 30)) == [HISTORY_2026]
    assert repositories_to_search(dt.date(2026, 12, 1)) == [HISTORY_2026, HISTORY_2027]
    assert repositories_to_search(dt.date(2027, 1, 1)) == ["adsblol/globe_history_2027"]


def test_copy_in_the_dates_own_year_wins_over_the_next_years_copy() -> None:
    tag = "v2025.12.20-planes-readsb-prod-0"
    own_year = release_from("release-2025-12-20-prod-0-in-2025")
    next_year = release_from("release-2025-12-20-prod-0-in-2026")
    assert own_year.assets[0].digest != next_year.assets[0].digest
    source = FakeSource({(HISTORY_2025, tag): own_year, (HISTORY_2026, tag): next_year})

    candidate = find_candidate(source, dt.date(2025, 12, 20), "readsb-prod-0")

    assert candidate is not None
    assert (candidate.repository, candidate.release) == (HISTORY_2025, own_year)
    assert source.asked == [(HISTORY_2025, tag)]


def test_december_release_missing_from_its_own_year_is_found_in_the_next() -> None:
    tag = "v2025.12.20-planes-readsb-prod-0"
    next_year = release_from("release-2025-12-20-prod-0-in-2026")
    source = FakeSource({(HISTORY_2026, tag): next_year})

    candidate = find_candidate(source, dt.date(2025, 12, 20), "readsb-prod-0")

    assert candidate is not None
    assert candidate.repository == HISTORY_2026
    assert source.asked == [(HISTORY_2025, tag), (HISTORY_2026, tag)]


def test_missing_november_release_is_looked_for_once() -> None:
    source = FakeSource({})
    assert find_candidate(source, dt.date(2026, 11, 29), "readsb-prod-0") is None
    assert source.asked == [(HISTORY_2026, "v2026.11.29-planes-readsb-prod-0")]


def test_candidates_follow_the_instance_order_and_skip_instances_without_one() -> None:
    staging_tag = "v2026.11.29-planes-readsb-staging-0"
    staging = release_from("release-2026-11-29-staging-0")
    source = FakeSource({(HISTORY_2026, staging_tag): staging})

    candidates = find_candidates(source, dt.date(2026, 11, 29), INSTANCES)

    assert [(c.instance, c.release.tag_name) for c in candidates] == [
        ("readsb-staging-0", staging_tag)
    ]
    assert [tag for _, tag in source.asked] == [
        "v2026.11.29-planes-readsb-prod-0",
        staging_tag,
    ]
