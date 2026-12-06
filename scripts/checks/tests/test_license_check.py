from __future__ import annotations

from checks.license_check import Installed, Policy, check, expression_problems

POLICY = Policy(
    allowed=frozenset({"MIT", "Apache-2.0", "BSD-3-Clause"}),
    allowed_exceptions=frozenset({"LLVM-exception"}),
    reviewed={"legacy==1.0": "MIT"},
)

INSTALLED = {
    "modern": Installed("2.0", "MIT OR Apache-2.0"),
    "legacy": Installed("1.0", None),
    "copyleft": Installed("3.0", "MIT OR GPL-3.0-only"),
}


def lookup(name: str) -> Installed | None:
    return INSTALLED.get(name)


def test_allowed_expression_passes() -> None:
    assert expression_problems("(MIT OR Apache-2.0) AND BSD-3-Clause", POLICY) == []


def test_any_disallowed_license_in_an_or_expression_fails() -> None:
    assert expression_problems("MIT OR GPL-3.0-only", POLICY) == [
        "license GPL-3.0-only is not allowed"
    ]


def test_exception_needs_its_own_allow_list() -> None:
    assert expression_problems("Apache-2.0 WITH LLVM-exception", POLICY) == []
    assert expression_problems("Apache-2.0 WITH Classpath-exception-2.0", POLICY) == [
        "exception Classpath-exception-2.0 is not in allowed-exceptions"
    ]


def test_reviewed_entry_covers_package_without_expression() -> None:
    report = check(["modern==2.0", "legacy==1.0"], POLICY, lookup)
    assert (report.checked, report.problems) == (2, [])


def test_upgraded_package_needs_a_new_review() -> None:
    upgraded = {**INSTALLED, "legacy": Installed("1.1", None)}
    problems = check(["legacy==1.1"], POLICY, upgraded.get).problems
    assert problems == [
        "legacy==1.1 gives no SPDX License-Expression, add a reviewed entry for it "
        "under [tool.atlas.licenses.reviewed]",
        "reviewed entry legacy==1.0 matches no pinned dependency, remove or update it",
    ]


def test_disallowed_license_names_the_pin() -> None:
    problems = check(["copyleft==3.0", "legacy==1.0"], POLICY, lookup).problems
    assert problems == ["copyleft==3.0 (MIT OR GPL-3.0-only): license GPL-3.0-only is not allowed"]


def test_version_mismatch_and_missing_package_fail() -> None:
    problems = check(["modern==1.9", "absent==1.0", "legacy==1.0"], POLICY, lookup).problems
    assert problems == [
        "modern==1.9 is pinned but 2.0 is installed",
        "absent==1.0 is not installed, so its license cannot be read",
    ]


def test_unpinned_input_line_is_refused() -> None:
    problems = check(["modern>=2.0", "legacy==1.0"], POLICY, lookup).problems
    assert problems == ["input line 'modern>=2.0' is not a pinned requirement name==version"]


def test_names_and_markers_are_normalized() -> None:
    report = check(["# comment", "", "Legacy==1.0 ; python_version >= '3.12'"], POLICY, lookup)
    assert (report.checked, report.skipped, report.problems) == (1, [], [])


def test_missing_package_for_another_platform_is_skipped() -> None:
    lines = ["modern==2.0", "browser-only==1.0 ; sys_platform == 'emscripten'", "legacy==1.0"]
    report = check(lines, POLICY, lookup)
    assert (report.checked, report.skipped, report.problems) == (2, ["browser-only==1.0"], [])


def test_installed_package_with_a_marker_is_still_checked() -> None:
    report = check(["copyleft==3.0 ; python_version < '3.13'", "legacy==1.0"], POLICY, lookup)
    assert report.problems == [
        "copyleft==3.0 (MIT OR GPL-3.0-only): license GPL-3.0-only is not allowed"
    ]
