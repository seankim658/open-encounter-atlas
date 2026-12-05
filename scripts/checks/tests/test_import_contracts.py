from __future__ import annotations

from pathlib import Path

import pytest

from checks.import_contracts import (
    ArchitectureError,
    check_architecture,
    discover_packages,
    load_layers,
    main,
    render_contracts,
)

ROOT_PYPROJECT = """
[tool.atlas.architecture]
layers = [
    { name = "shared", peers = "acyclic" },
    { name = "stages", peers = "independent" },
]
"""


def add_package(root: Path, folder: str, layer: str | None, dependencies: list[str]) -> None:
    path = root / "packages" / folder
    path.mkdir(parents=True)
    name = path.name
    layer_table = f'\n[tool.atlas]\nlayer = "{layer}"\n' if layer else ""
    path.joinpath("pyproject.toml").write_text(
        f'[project]\nname = "{name}"\ndependencies = {dependencies!r}\n{layer_table}'
    )


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    tmp_path.joinpath("pyproject.toml").write_text(ROOT_PYPROJECT)
    add_package(tmp_path, "shared/atlas-schemas", "shared", ["pydantic>=2"])
    add_package(tmp_path, "shared/atlas-storage", "shared", ["atlas-schemas", "boto3"])
    add_package(tmp_path, "stages/atlas-fetch", "stages", ["atlas_storage>=0.1", "httpx"])
    add_package(tmp_path, "stages/atlas-extract", "stages", ["atlas-schemas"])
    return tmp_path


def problems_for(root: Path) -> list[str]:
    with pytest.raises(ArchitectureError) as raised:
        check_architecture(discover_packages(root), load_layers(root))
    return raised.value.problems


def test_valid_workspace_forbids_every_undeclared_workspace_import(workspace: Path) -> None:
    packages = discover_packages(workspace)
    check_architecture(packages, load_layers(workspace))
    config = render_contracts(packages)
    fetch_contract = config.split("[importlinter:contract:atlas_fetch]")[1].split("[")[0]
    assert "source_modules = atlas_fetch" in fetch_contract
    assert "atlas_extract" in fetch_contract
    assert "atlas_schemas" in fetch_contract
    assert "atlas_storage" not in fetch_contract.split("forbidden_modules")[1]


def test_external_dependencies_are_ignored(workspace: Path) -> None:
    by_name = {package.name: package for package in discover_packages(workspace)}
    assert by_name["atlas-storage"].dependencies == ("atlas-schemas",)


def test_every_placement_problem_is_reported(workspace: Path) -> None:
    add_package(workspace, "stages/atlas-ra", None, [])
    add_package(workspace, "shared/atlas-publish", "stages", [])
    add_package(workspace, "atlas-loose", "shared", [])
    assert problems_for(workspace) == [
        "atlas-loose in packages/atlas-loose must sit in packages/<layer>/atlas-loose",
        "atlas-publish in packages/shared/atlas-publish declares layer stages but sits in "
        "layer folder shared",
        "atlas-ra in packages/stages/atlas-ra has no [tool.atlas] layer",
    ]


def test_independent_peers_and_upward_dependencies_are_refused(workspace: Path) -> None:
    add_package(workspace, "stages/atlas-ra", "stages", ["atlas-fetch"])
    add_package(workspace, "shared/atlas-runtime", "shared", ["atlas-fetch"])
    assert problems_for(workspace) == [
        "atlas-runtime depends on atlas-fetch in the higher layer stages",
        "atlas-ra depends on its peer atlas-fetch in the independent layer stages",
    ]


def test_cycle_among_acyclic_peers_is_refused(tmp_path: Path) -> None:
    tmp_path.joinpath("pyproject.toml").write_text(ROOT_PYPROJECT)
    add_package(tmp_path, "shared/atlas-a", "shared", ["atlas-b"])
    add_package(tmp_path, "shared/atlas-b", "shared", ["atlas-a"])
    assert problems_for(tmp_path) == [
        "workspace dependencies form a cycle: atlas-a -> atlas-b -> atlas-a"
    ]


def test_main_writes_the_config(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(workspace)
    output = workspace / "contracts.ini"
    assert main([str(output)]) == 0
    assert output.read_text().startswith("[importlinter]\nroot_packages =\n    atlas_extract")


def test_main_reports_problems_and_writes_nothing(
    workspace: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    add_package(workspace, "stages/atlas-ra", "stages", ["atlas-fetch"])
    monkeypatch.chdir(workspace)
    output = workspace / "contracts.ini"
    assert main([str(output)]) == 1
    assert not output.exists()
    assert "atlas-ra depends on its peer atlas-fetch" in capsys.readouterr().err
