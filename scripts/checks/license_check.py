"""Check that every runtime dependency carries an allowed license.

Reads pinned requirements (name==version, one per line) from standard input, as
uv export prints them. Each package's license comes from the License-Expression
field of its installed metadata. A package without that field needs a reviewed
entry in [tool.atlas.licenses.reviewed], keyed by its exact pin, so an upgrade
forces another review. A reviewed entry that matches no pin is refused too.

A pin limited by an environment marker, such as sys_platform == 'emscripten',
is skipped when it is not installed. The environment is synced from the lock
first, so every pin whose marker holds on this platform is installed, and one
that is missing only ships on platforms the project does not run on.

Usage: uv export ... | python scripts/checks/license_check.py
"""

from __future__ import annotations

import re
import sys
import tomllib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;]+)\s*(;.*)?$")
EXPRESSION_TOKEN = re.compile(r"\(|\)|[^\s()]+")
OPERATORS = {"AND", "OR"}


@dataclass(frozen=True)
class Pin:
    name: str
    version: str
    has_marker: bool = False

    @property
    def key(self) -> str:
        return f"{self.name}=={self.version}"


@dataclass(frozen=True)
class Installed:
    version: str
    expression: str | None


@dataclass(frozen=True)
class Policy:
    allowed: frozenset[str]
    allowed_exceptions: frozenset[str]
    reviewed: dict[str, str]


Lookup = Callable[[str], Installed | None]


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pins(lines: Iterable[str]) -> tuple[list[Pin], list[str]]:
    pins: list[Pin] = []
    problems: list[str] = []
    for line in lines:
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        match = PIN.match(text)
        if match is None:
            problems.append(f"input line {text!r} is not a pinned requirement name==version")
            continue
        pins.append(Pin(normalize(match.group(1)), match.group(2), match.group(3) is not None))
    return pins, problems


def load_policy(pyproject: Path) -> Policy:
    with pyproject.open("rb") as file:
        section = tomllib.load(file).get("tool", {}).get("atlas", {}).get("licenses", {})
    return Policy(
        allowed=frozenset(section.get("allowed", [])),
        allowed_exceptions=frozenset(section.get("allowed-exceptions", [])),
        reviewed={normalize_key(key): value for key, value in section.get("reviewed", {}).items()},
    )


def normalize_key(key: str) -> str:
    name, _, version = key.partition("==")
    return f"{normalize(name)}=={version}"


def expression_problems(expression: str, policy: Policy) -> list[str]:
    problems: list[str] = []
    parts = [part for part in EXPRESSION_TOKEN.findall(expression) if part not in ("(", ")")]
    index = 0
    while index < len(parts):
        part = parts[index]
        if part == "WITH" and index + 1 < len(parts):
            exception = parts[index + 1]
            if exception not in policy.allowed_exceptions:
                problems.append(f"exception {exception} is not in allowed-exceptions")
            index += 2
            continue
        if part not in OPERATORS and part not in policy.allowed:
            problems.append(f"license {part} is not allowed")
        index += 1
    return problems


def pin_problems(pin: Pin, policy: Policy, lookup: Lookup) -> list[str]:
    installed = lookup(pin.name)
    if installed is None:
        return [f"{pin.key} is not installed, so its license cannot be read"]
    if installed.version != pin.version:
        return [f"{pin.key} is pinned but {installed.version} is installed"]
    expression = installed.expression or policy.reviewed.get(pin.key)
    if expression is None:
        return [
            f"{pin.key} gives no SPDX License-Expression, add a reviewed entry for it "
            f"under [tool.atlas.licenses.reviewed]"
        ]
    return [
        f"{pin.key} ({expression}): {problem}"
        for problem in expression_problems(expression, policy)
    ]


def stale_reviews(pins: list[Pin], policy: Policy) -> list[str]:
    pinned = {pin.key for pin in pins}
    return [
        f"reviewed entry {key} matches no pinned dependency, remove or update it"
        for key in sorted(policy.reviewed)
        if key not in pinned
    ]


@dataclass(frozen=True)
class Report:
    checked: int
    skipped: list[str]
    problems: list[str]


def check(lines: Iterable[str], policy: Policy, lookup: Lookup) -> Report:
    pins, problems = parse_pins(lines)
    checked = 0
    skipped: list[str] = []
    for pin in pins:
        if pin.has_marker and lookup(pin.name) is None:
            skipped.append(pin.key)
            continue
        checked += 1
        problems += pin_problems(pin, policy, lookup)
    problems += stale_reviews(pins, policy)
    return Report(checked, skipped, problems)


def installed_metadata(name: str) -> Installed | None:
    try:
        found = metadata.metadata(name)
    except metadata.PackageNotFoundError:
        return None
    return Installed(version=found["Version"], expression=found.get("License-Expression"))


def main() -> int:
    policy = load_policy(Path("pyproject.toml"))
    report = check(sys.stdin, policy, installed_metadata)
    if report.problems:
        print("\n".join(report.problems), file=sys.stderr)
        return 1
    print(f"{report.checked} runtime dependencies carry allowed licenses")
    if report.skipped:
        print(f"Skipped as not used on this platform: {', '.join(report.skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
