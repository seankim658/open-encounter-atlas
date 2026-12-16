"""Check that every package the site ships carries an allowed license.

Reads the JSON report `pnpm licenses list --prod --no-optional --json` prints
from standard input. Only the site's runtime dependencies are listed, since
build tools never reach a visitor's browser. Optional dependencies are left
out too: a library's optional peer, such as a component library's optional
SvelteKit, resolves to the site's own build tools, and a browser bundle holds
no native optional binaries. Licenses are judged by the allow list in
[tool.atlas.licenses], the same as the pipeline's. A font license is also
allowed, but only for packages named in [tool.atlas.licenses.site] font-packages,
so a font license never covers code. Licenses that section lists as allowed
widen the allow list for the site alone, never for the pipeline. A package
whose license pnpm cannot read needs a reviewed entry in
[tool.atlas.licenses.site.reviewed], keyed by its exact name@version, and a
reviewed entry that matches no package is refused.

Usage:
    pnpm --dir site licenses list --prod --no-optional --json |
        python -m checks.site_license_check
"""

from __future__ import annotations

import json
import sys
import tomllib
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from checks.license_check import Policy, expression_problems

UNREADABLE = frozenset({"", "UNKNOWN", "UNLICENSED"})
NO_PACKAGES = "No licenses in packages found"
"""What pnpm prints, in place of a JSON report, when the site ships no packages."""


@dataclass(frozen=True)
class SitePolicy:
    code: Policy
    font_licenses: frozenset[str]
    font_packages: tuple[str, ...]
    reviewed: dict[str, str]

    def for_package(self, name: str) -> Policy:
        """Return the policy NAME is judged by, widened by the font licenses for a font package."""
        if not any(fnmatchcase(name, pattern) for pattern in self.font_packages):
            return self.code
        allowed = self.code.allowed | self.font_licenses
        return Policy(allowed, self.code.allowed_exceptions, self.code.reviewed)


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    license: str

    @property
    def key(self) -> str:
        return f"{self.name}@{self.version}"


def load_site_policy(pyproject: Path) -> SitePolicy:
    with pyproject.open("rb") as file:
        section = tomllib.load(file).get("tool", {}).get("atlas", {}).get("licenses", {})
    site = section.get("site", {})
    code = Policy(
        allowed=frozenset(section.get("allowed", [])) | frozenset(site.get("allowed", [])),
        allowed_exceptions=frozenset(section.get("allowed-exceptions", [])),
        reviewed={},
    )
    return SitePolicy(
        code=code,
        font_licenses=frozenset(site.get("font-licenses", [])),
        font_packages=tuple(site.get("font-packages", [])),
        reviewed=dict(site.get("reviewed", {})),
    )


def read_report(text: str) -> list[Package]:
    """Return each package in TEXT, pnpm's JSON report or its message that none are shipped."""
    if text.strip() == NO_PACKAGES:
        return []
    return parse_report(json.loads(text))


def parse_report(report: Any) -> list[Package]:
    """Return each package and version in REPORT, pnpm's licenses grouped by license."""
    if not isinstance(report, dict):
        raise ValueError(
            f"the pnpm license report must be a JSON object, got {type(report).__name__}"
        )
    packages = []
    for license_name, entries in report.items():
        for entry in entries:
            for version in entry["versions"]:
                packages.append(Package(entry["name"], version, str(license_name)))
    return sorted(packages, key=lambda package: package.key)


def package_problems(package: Package, policy: SitePolicy) -> list[str]:
    expression = package.license.strip()
    if expression in UNREADABLE:
        reviewed = policy.reviewed.get(package.key)
        if reviewed is None:
            return [
                f"{package.key} gives no license pnpm can read, add a reviewed entry for it "
                "under [tool.atlas.licenses.site.reviewed]"
            ]
        expression = reviewed
    problems = expression_problems(expression, policy.for_package(package.name))
    return [f"{package.key} ({expression}): {problem}" for problem in problems]


def check(packages: list[Package], policy: SitePolicy) -> list[str]:
    problems = []
    for package in packages:
        problems += package_problems(package, policy)
    listed = {package.key for package in packages}
    problems += [
        f"reviewed entry {key} matches no package the site ships, remove or update it"
        for key in sorted(policy.reviewed)
        if key not in listed
    ]
    return problems


def main() -> int:
    policy = load_site_policy(Path("pyproject.toml"))
    try:
        packages = read_report(sys.stdin.read())
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print(f"cannot read the pnpm license report: {error}", file=sys.stderr)
        return 1
    problems = check(packages, policy)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"{len(packages)} packages the site ships carry allowed licenses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
