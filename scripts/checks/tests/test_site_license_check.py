from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from checks.license_check import Policy
from checks.site_license_check import (
    Package,
    SitePolicy,
    check,
    load_site_policy,
    parse_report,
    read_report,
)

POLICY = SitePolicy(
    code=Policy(
        allowed=frozenset({"MIT", "BSD-3-Clause", "ISC"}),
        allowed_exceptions=frozenset(),
        reviewed={},
    ),
    font_licenses=frozenset({"OFL-1.1"}),
    font_packages=("@fontsource/*", "@fontsource-variable/*"),
    reviewed={},
)
REVIEWED = replace(POLICY, reviewed={"old-lib@1.0.0": "MIT"})


def report(*entries: tuple[str, str, list[str]]) -> dict[str, Any]:
    grouped: dict[str, Any] = {}
    for license_name, name, versions in entries:
        grouped.setdefault(license_name, []).append({"name": name, "versions": versions})
    return grouped


def test_every_version_of_each_package_is_listed() -> None:
    packages = parse_report(report(("MIT", "hyparquet", ["1.35.1", "1.36.0"])))
    assert [package.key for package in packages] == ["hyparquet@1.35.1", "hyparquet@1.36.0"]


def test_allowed_code_licenses_pass() -> None:
    packages = [
        Package("maplibre-gl", "5.0.0", "BSD-3-Clause"),
        Package("hyparquet", "1.35.1", "MIT OR ISC"),
    ]
    assert check(packages, POLICY) == []


def test_a_review_covers_a_package_without_a_readable_license() -> None:
    assert check([Package("old-lib", "1.0.0", "UNKNOWN")], REVIEWED) == []


def test_a_font_license_is_allowed_for_a_font_package() -> None:
    assert check([Package("@fontsource/ibm-plex-sans", "5.2.0", "OFL-1.1")], POLICY) == []


def test_a_font_license_on_code_is_refused() -> None:
    assert check([Package("some-lib", "2.0.0", "OFL-1.1")], POLICY) == [
        "some-lib@2.0.0 (OFL-1.1): license OFL-1.1 is not allowed"
    ]


def test_a_disallowed_license_is_refused() -> None:
    assert check([Package("copyleft", "1.0.0", "GPL-3.0-only")], POLICY) == [
        "copyleft@1.0.0 (GPL-3.0-only): license GPL-3.0-only is not allowed"
    ]


def test_an_unreadable_license_needs_a_review() -> None:
    problems = check([Package("mystery", "0.1.0", "UNKNOWN")], POLICY)
    assert problems[0].startswith("mystery@0.1.0 gives no license pnpm can read")


def test_a_license_allowed_for_the_site_covers_its_code(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.atlas.licenses]\nallowed = ["MIT"]\n\n'
        '[tool.atlas.licenses.site]\nallowed = ["0BSD"]\n'
    )
    packages = [Package("tslib", "2.9.1", "0BSD"), Package("hyparquet", "1.35.1", "MIT")]
    assert check(packages, load_site_policy(pyproject)) == []


def test_without_a_site_allowance_only_the_shared_list_applies(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[tool.atlas.licenses]\nallowed = ["MIT"]\n')
    assert check([Package("tslib", "2.9.1", "0BSD")], load_site_policy(pyproject)) == [
        "tslib@2.9.1 (0BSD): license 0BSD is not allowed"
    ]


def test_a_review_matching_no_package_is_refused() -> None:
    assert check([], REVIEWED) == [
        "reviewed entry old-lib@1.0.0 matches no package the site ships, remove or update it"
    ]


def test_a_report_that_is_not_an_object_is_refused() -> None:
    with pytest.raises(ValueError, match="must be a JSON object, got list"):
        parse_report([])


def test_a_site_shipping_no_packages_reads_as_none() -> None:
    assert read_report("No licenses in packages found\n") == []


def test_a_json_report_is_read() -> None:
    assert read_report('{"MIT": [{"name": "hyparquet", "versions": ["1.35.1"]}]}') == [
        Package("hyparquet", "1.35.1", "MIT")
    ]
