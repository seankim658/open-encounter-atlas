"""Write the import-linter config that enforces the workspace's architecture.

Each package declares its layer and its workspace dependencies. This script
refuses a layout that breaks the architecture in the root pyproject, then gives
every package a contract that forbids importing any workspace package it does
not declare as a dependency.

Usage: python scripts/checks/import_contracts.py OUTPUT_PATH
"""

from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

PEER_RULES = ("acyclic", "independent")
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


class ArchitectureError(Exception):
    """The workspace layout breaks the declared architecture."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Layer:
    name: str
    peers: str


@dataclass(frozen=True)
class Package:
    name: str
    folder: Path
    folder_layer: str
    declared_layer: str | None
    dependencies: tuple[str, ...]

    @property
    def module(self) -> str:
        return self.name.replace("-", "_")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as file:
        return tomllib.load(file)


def load_layers(root: Path) -> list[Layer]:
    config = read_toml(root / "pyproject.toml")
    entries = config.get("tool", {}).get("atlas", {}).get("architecture", {}).get("layers")
    if not entries:
        raise ArchitectureError(["pyproject.toml has no [tool.atlas.architecture] layers"])
    layers = [Layer(name=entry["name"], peers=entry["peers"]) for entry in entries]
    bad = [layer for layer in layers if layer.peers not in PEER_RULES]
    if bad:
        raise ArchitectureError(
            [
                f"layer {layer.name} has peers = {layer.peers!r}, expected one of {PEER_RULES}"
                for layer in bad
            ]
        )
    return layers


def load_package(root: Path, manifest: Path) -> Package:
    project = read_toml(manifest)
    folder = manifest.parent.relative_to(root)
    requirements = project.get("project", {}).get("dependencies", [])
    names = [match.group(1) for match in map(REQUIREMENT_NAME.match, requirements) if match]
    return Package(
        name=normalize(project["project"]["name"]),
        folder=folder,
        folder_layer=folder.parts[1] if len(folder.parts) == 3 else "",
        declared_layer=project.get("tool", {}).get("atlas", {}).get("layer"),
        dependencies=tuple(normalize(name) for name in names),
    )


def discover_packages(root: Path) -> list[Package]:
    manifests = sorted(root.glob("packages/**/pyproject.toml"))
    packages = [load_package(root, manifest) for manifest in manifests]
    workspace = {package.name for package in packages}
    return [
        replace(package, dependencies=tuple(n for n in package.dependencies if n in workspace))
        for package in packages
    ]


def placement_problems(package: Package, layer_names: list[str]) -> list[str]:
    where = f"{package.name} in {package.folder}"
    if len(package.folder.parts) != 3 or package.folder.name != package.name:
        return [f"{where} must sit in packages/<layer>/{package.name}"]
    if package.declared_layer is None:
        return [f"{where} has no [tool.atlas] layer"]
    if package.declared_layer != package.folder_layer:
        return [
            f"{where} declares layer {package.declared_layer} but sits in layer folder "
            f"{package.folder_layer}"
        ]
    if package.declared_layer not in layer_names:
        return [
            f"{where} names layer {package.declared_layer}, which the root pyproject does not list"
        ]
    return []


def dependency_problems(
    package: Package, by_name: dict[str, Package], layers: list[Layer]
) -> list[str]:
    rank = {layer.name: index for index, layer in enumerate(layers)}
    own = rank[package.folder_layer]
    problems = []
    for name in package.dependencies:
        target = rank[by_name[name].folder_layer]
        if target > own:
            problems.append(
                f"{package.name} depends on {name} in the higher layer {by_name[name].folder_layer}"
            )
        elif target == own and layers[own].peers == "independent":
            problems.append(
                f"{package.name} depends on its peer {name} in the independent "
                f"layer {package.folder_layer}"
            )
    return problems


def find_cycle(packages: list[Package]) -> list[str] | None:
    graph = {package.name: package.dependencies for package in packages}
    visiting: list[str] = []
    done: set[str] = set()

    def visit(name: str) -> list[str] | None:
        if name in visiting:
            return [*visiting[visiting.index(name) :], name]
        if name in done:
            return None
        visiting.append(name)
        for dependency in graph[name]:
            cycle = visit(dependency)
            if cycle:
                return cycle
        visiting.pop()
        done.add(name)
        return None

    for name in sorted(graph):
        cycle = visit(name)
        if cycle:
            return cycle
    return None


def check_architecture(packages: list[Package], layers: list[Layer]) -> None:
    layer_names = [layer.name for layer in layers]
    problems = [
        problem for package in packages for problem in placement_problems(package, layer_names)
    ]
    if problems:
        raise ArchitectureError(problems)
    by_name = {package.name: package for package in packages}
    problems = [
        problem for package in packages for problem in dependency_problems(package, by_name, layers)
    ]
    cycle = find_cycle(packages)
    if cycle:
        problems.append(f"workspace dependencies form a cycle: {' -> '.join(cycle)}")
    if problems:
        raise ArchitectureError(problems)


def render_contracts(packages: list[Package]) -> str:
    modules = sorted(package.module for package in packages)
    lines = ["[importlinter]", "root_packages =", *(f"    {m}" for m in modules), ""]
    for package in sorted(packages, key=lambda item: item.module):
        allowed = {package.module, *(name.replace("-", "_") for name in package.dependencies)}
        forbidden = [module for module in modules if module not in allowed]
        if not forbidden:
            continue
        lines += [
            f"[importlinter:contract:{package.module}]",
            f"name = {package.name} imports only the workspace packages it declares",
            "type = forbidden",
            f"source_modules = {package.module}",
            "forbidden_modules =",
            *(f"    {module}" for module in forbidden),
            "",
        ]
    return "\n".join(lines)


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print("usage: python scripts/checks/import_contracts.py OUTPUT_PATH", file=sys.stderr)
        return 2
    root = Path.cwd()
    try:
        packages = discover_packages(root)
        check_architecture(packages, load_layers(root))
    except ArchitectureError as error:
        print("\n".join(error.problems), file=sys.stderr)
        return 1
    Path(arguments[0]).write_text(render_contracts(packages), encoding="utf-8")
    print(f"wrote import contracts for {len(packages)} packages to {arguments[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
