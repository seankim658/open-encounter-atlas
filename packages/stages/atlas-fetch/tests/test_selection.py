from __future__ import annotations

import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from atlas_fetch.github import UpstreamAsset, UpstreamRelease
from atlas_fetch.lookup import Candidate
from atlas_fetch.selection import Selection, part_letters, select_release
from atlas_schemas.manifest import SourceStatus

RECORDINGS = Path(__file__).parent / "recordings"
REPOSITORY = "adsblol/globe_history_2026"
INSTANCES = ("readsb-prod-0", "readsb-staging-0")
TAG = re.compile(r"^v(\d{4})\.(\d{2})\.(\d{2})-planes-(readsb-[a-z0-9]+-\d+)$")


def release_from(name: str) -> UpstreamRelease:
    body = json.loads((RECORDINGS / f"{name}.json").read_text())["body"]
    return UpstreamRelease.model_validate(body)


def candidate(release: UpstreamRelease) -> Candidate:
    match = TAG.match(release.tag_name)
    assert match is not None
    return Candidate(match[4], REPOSITORY, release)


def made_up(tag: str, *assets: tuple[str, int, str]) -> UpstreamRelease:
    return UpstreamRelease(
        tag_name=tag,
        assets=tuple(
            UpstreamAsset(name=tag + suffix, size=size, state=state)
            for suffix, size, state in assets
        ),
    )


PROD_TAG = "v2026.11.29-planes-readsb-prod-0"
STAGING_TAG = "v2026.11.29-planes-readsb-staging-0"


def test_larger_release_is_chosen() -> None:
    prod = candidate(release_from("release-2026-11-29-prod-0"))
    staging = candidate(release_from("release-2026-11-29-staging-0"))

    selection = select_release([prod, staging])

    assert selection.status is SourceStatus.OK
    assert selection.chosen == prod
    assert (selection.error, selection.passed_over) == (None, ())
    assert select_release([staging, prod]).chosen == prod


def test_tie_goes_to_the_earlier_candidate() -> None:
    prod = candidate(made_up(PROD_TAG, (".tar", 1000, "uploaded")))
    staging = candidate(made_up(STAGING_TAG, (".tar", 1000, "uploaded")))
    assert select_release([prod, staging]).chosen == prod
    assert select_release([staging, prod]).chosen == staging


def test_release_with_both_a_whole_tar_and_parts_is_passed_over_for_the_other() -> None:
    prod = candidate(release_from("release-2026-06-06-prod-0"))
    mixed = candidate(release_from("release-2026-06-06-staging-0"))

    selection = select_release([prod, mixed])

    assert selection.chosen == prod
    [passed] = selection.passed_over
    assert passed.tag == "v2026.06.06-planes-readsb-staging-0"
    assert passed.malformed
    assert "both a whole .tar and split parts" in passed.reason


def test_release_with_both_a_whole_tar_and_parts_fails_the_date_when_alone() -> None:
    selection = select_release([candidate(release_from("release-2026-06-06-staging-0"))])
    assert selection.status is SourceStatus.FAILED
    assert selection.chosen is None
    assert selection.error is not None
    assert selection.error.startswith("v2026.06.06-planes-readsb-staging-0 holds both")


def test_unfinished_file_passes_the_release_over_and_leaves_the_date_missing() -> None:
    uploading = candidate(
        made_up(STAGING_TAG, (".tar.aa", 2000000000, "uploaded"), (".tar.ab", 5, "starter"))
    )
    selection = select_release([uploading])
    assert (selection.status, selection.chosen, selection.error) == (
        SourceStatus.MISSING,
        None,
        None,
    )
    [passed] = selection.passed_over
    assert not passed.malformed
    assert passed.reason == f"is still uploading, {STAGING_TAG}.tar.ab is starter"


def test_full_size_last_part_means_more_parts_are_coming() -> None:
    tag = "v2025.12.20-planes-readsb-staging-0"
    first_part_only = candidate(made_up(tag, (".tar.aa", 2000000000, "uploaded")))
    selection = select_release([first_part_only])
    assert selection.status is SourceStatus.MISSING
    assert selection.passed_over[0].reason == (
        f"is still uploading, its last part {tag}.tar.aa is a full 2,000,000,000 bytes"
    )


def test_whole_tar_of_exactly_part_size_is_usable() -> None:
    whole = candidate(made_up(PROD_TAG, (".tar", 2000000000, "uploaded")))
    assert select_release([whole]).status is SourceStatus.OK


def test_still_uploading_release_loses_to_a_smaller_finished_one() -> None:
    prod = candidate(release_from("release-2026-11-29-prod-0"))
    bigger_but_uploading = candidate(
        made_up(STAGING_TAG, (".tar.aa", 2000000000, "uploaded"), (".tar.ab", 2000000000, "new"))
    )
    assert select_release([prod, bigger_but_uploading]).chosen == prod


def test_release_without_files_is_still_uploading() -> None:
    selection = select_release([candidate(made_up(PROD_TAG))])
    assert selection.status is SourceStatus.MISSING
    assert selection.passed_over[0].reason == "has no files yet"


def test_no_release_at_all_is_missing() -> None:
    assert select_release([]) == Selection(SourceStatus.MISSING, None, None, ())


def test_unexpected_file_fails_the_date() -> None:
    odd = candidate(made_up(PROD_TAG, (".tar", 10, "uploaded"), (".zip", 5, "uploaded")))
    selection = select_release([odd])
    assert selection.status is SourceStatus.FAILED
    assert selection.error is not None
    assert "holds files other than" in selection.error
    assert f"{PROD_TAG}.zip" in selection.error


def test_gap_in_split_parts_fails_the_date() -> None:
    gap = candidate(
        made_up(PROD_TAG, (".tar.aa", 2000000000, "uploaded"), (".tar.ac", 5, "uploaded"))
    )
    selection = select_release([gap])
    assert selection.status is SourceStatus.FAILED
    assert selection.error == (
        f"{PROD_TAG} has split parts .tar.aa, .tar.ac, which do not run in order from .tar.aa"
    )


def test_split_part_names_run_like_split() -> None:
    assert [part_letters(index) for index in (0, 1, 25, 26, 27)] == ["aa", "ab", "az", "ba", "bb"]


def listing_candidates() -> dict[dt.date, list[Candidate]]:
    """Group the 1,000 newest releases listed on 2026-12-06 by date, prod-0 first."""
    rows: list[dict[str, Any]] = json.loads((RECORDINGS / "releases-2026-listing.json").read_text())
    by_date: dict[dt.date, list[Candidate]] = defaultdict(list)
    for row in sorted(rows, key=lambda row: str(row["tag"])):
        match = TAG.match(row["tag"])
        assert match is not None
        if match[4] not in INSTANCES:
            continue
        assets = [(suffix, size, state) for suffix, size, state in row["assets"]]
        date = dt.date(int(match[1]), int(match[2]), int(match[3]))
        by_date[date].append(candidate(made_up(row["tag"], *assets)))
    return by_date


def preferred_tags() -> dict[dt.date, str]:
    preferred = {}
    for tag in (RECORDINGS / "preferred-releases-2026.txt").read_text().split():
        match = TAG.match(tag)
        assert match is not None
        preferred[dt.date(int(match[1]), int(match[2]), int(match[3]))] = tag
    return preferred


def test_choices_match_adsb_lol_preferred_list_except_where_explained() -> None:
    listing = listing_candidates()
    disagreements = {}
    for date, preferred in preferred_tags().items():
        if "mlatonly" in preferred or date not in listing:
            continue
        chosen = select_release(listing[date]).chosen
        chosen_tag = chosen.release.tag_name if chosen else None
        if chosen_tag != preferred:
            disagreements[date.isoformat()] = chosen_tag

    # The listing stops at 1,000 releases, which leaves out prod-0 for five
    # late-December dates. On 2026-06-06 the preferred list counts a staging-0
    # release holding both a whole .tar and split parts, which is passed over.
    assert disagreements == {
        "2025-12-20": None,
        "2025-12-21": "v2025.12.21-planes-readsb-staging-0",
        "2025-12-24": "v2025.12.24-planes-readsb-staging-0",
        "2025-12-25": "v2025.12.25-planes-readsb-staging-0",
        "2025-12-28": "v2025.12.28-planes-readsb-staging-0",
        "2026-06-06": "v2026.06.06-planes-readsb-prod-0",
    }
    assert len(listing) == 351
