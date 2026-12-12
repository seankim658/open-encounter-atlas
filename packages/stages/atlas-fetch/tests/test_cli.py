from __future__ import annotations

import datetime as dt
import hashlib
import importlib.metadata
from pathlib import Path

import pytest

from atlas_fetch.cli import Services, main, parse_arguments, run
from atlas_fetch.github import UpstreamAsset, UpstreamRelease
from atlas_schemas.manifest import ManifestError, SourceStatus, parse_source_manifest
from atlas_storage.settings import StorageSettingsError

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"
FETCH_URL = "https://hc-ping.com/fetch-check"
FRESHNESS_URL = "https://hc-ping.com/freshness-check"


class FakeGitHub:
    """Publish a finished release for each tag it is given, and keep every tag asked for."""

    def __init__(self, *tags: str) -> None:
        self.tags = set(tags)
        self.asked: list[str] = []

    def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None:
        self.asked.append(tag)
        if tag not in self.tags:
            return None
        asset = UpstreamAsset(name=f"{tag}.tar", size=1000, state="uploaded")
        return UpstreamRelease(tag_name=tag, assets=(asset,))


class Harness:
    def __init__(self, root: Path, now: dt.datetime) -> None:
        self.root = root
        self.now = now
        self.pings: list[tuple[str, str]] = []
        self.environment = {
            "ATLAS_STORAGE_URL": f"file:{root}/private",
            "ATLAS_PUBLIC_STORAGE_URL": f"file:{root}/public",
            "ATLAS_SCRATCH_DIR": str(root / "scratch"),
            "ATLAS_CONFIG_FILE": str(REPOSITORY_CONFIG),
            "ATLAS_HEALTHCHECK_FETCH_URL": FETCH_URL,
            "ATLAS_HEALTHCHECK_FRESHNESS_URL": FRESHNESS_URL,
        }

    def run(self, github: FakeGitHub, *argv: str) -> int:
        services = Services(github, lambda: self.now, lambda: None, self.record_ping)
        return run(parse_arguments(list(argv)), self.environment, services)

    def record_ping(self, url: str, body: bytes) -> None:
        self.pings.append((url.split("?")[0], body.decode()))

    def manifest_status(self, date: str) -> SourceStatus:
        path = self.root / "private" / "sources" / f"{date}.json"
        return parse_source_manifest(path.read_bytes(), str(path)).status

    def freshness_pings(self) -> list[str]:
        return [body for url, body in self.pings if url == FRESHNESS_URL]


def tag(date: str, instance: str = "readsb-prod-0") -> str:
    return f"v{date.replace('-', '.')}-planes-{instance}"


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path, dt.datetime(2026, 12, 1, 6, 0, tzinfo=dt.UTC))


def test_named_dates_are_fetched_and_recorded(harness: Harness) -> None:
    assert harness.run(FakeGitHub(tag("2026-11-29")), "2026-11-29..2026-11-30") == 0

    assert harness.manifest_status("2026-11-29") is SourceStatus.OK
    assert harness.manifest_status("2026-11-30") is SourceStatus.MISSING
    path = harness.root / "private" / "sources" / "2026-11-29.json"
    manifest = parse_source_manifest(path.read_bytes(), str(path))
    assert manifest.pipeline_version == importlib.metadata.version("atlas-fetch")
    fetch_pings = [url for url, _ in harness.pings if url.startswith(FETCH_URL)]
    assert fetch_pings == [f"{FETCH_URL}/start", FETCH_URL]


def test_nightly_run_fetches_the_last_week_and_older_dates_to_retry(harness: Harness) -> None:
    harness.run(FakeGitHub(), "2026-11-10", "2026-11-12")
    harness.run(FakeGitHub(tag("2026-11-12")), "2026-11-12")
    github = FakeGitHub(tag("2026-11-29"), tag("2026-11-30"))

    assert harness.run(github, "--nightly") == 0

    asked_dates = sorted({asked[1:11] for asked in github.asked})
    assert asked_dates == ["2026.11.10"] + [f"2026.11.{day}" for day in range(24, 31)]


def test_freshness_is_pinged_once_for_newly_recorded_recent_dates(harness: Harness) -> None:
    github = FakeGitHub(tag("2026-11-29"), tag("2026-11-30"))
    harness.run(github, "--nightly")
    assert harness.freshness_pings() == [
        "recorded as ok for the first time: 2026-11-29, 2026-11-30"
    ]

    harness.run(github, "--nightly")
    assert len(harness.freshness_pings()) == 1


def test_older_dates_never_ping_freshness(harness: Harness) -> None:
    harness.run(FakeGitHub(tag("2026-10-01")), "2026-10-01")
    assert harness.manifest_status("2026-10-01") is SourceStatus.OK
    assert harness.freshness_pings() == []


def test_failed_date_fails_the_run(harness: Harness) -> None:
    class MixedGitHub(FakeGitHub):
        def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None:
            assets = (
                UpstreamAsset(name=f"{tag}.tar", size=10, state="uploaded"),
                UpstreamAsset(name=f"{tag}.tar.aa", size=10, state="uploaded"),
            )
            return UpstreamRelease(tag_name=tag, assets=assets)

    assert harness.run(MixedGitHub(), "2026-11-29") == 1
    assert harness.manifest_status("2026-11-29") is SourceStatus.FAILED
    assert (f"{FETCH_URL}/fail") in [url for url, _ in harness.pings]


@pytest.mark.parametrize("argv", [[], ["--nightly", "2026-11-29"]])
def test_dates_and_nightly_are_exclusive(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        parse_arguments(argv)
    assert raised.value.code == 2
    assert "name DATE arguments or give --nightly, but not both" in capsys.readouterr().err


def test_missing_settings_stop_the_run_before_it_starts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ATLAS_STORAGE_URL", raising=False)
    monkeypatch.delenv("ATLAS_PUBLIC_STORAGE_URL", raising=False)
    assert main(["2026-11-29"]) == 1
    assert "atlas-fetch cannot start: ATLAS_STORAGE_URL is not set" in capsys.readouterr().err


def test_settings_that_stop_the_run_ping_the_fetch_check_as_failed(harness: Harness) -> None:
    del harness.environment["ATLAS_STORAGE_URL"]

    with pytest.raises(StorageSettingsError):
        harness.run(FakeGitHub(), "--nightly")

    assert harness.pings == [
        (f"{FETCH_URL}/fail", "fetch cannot start: ATLAS_STORAGE_URL is not set")
    ]


def test_unreadable_stored_manifest_fails_a_nightly_run_before_it_starts(
    harness: Harness,
) -> None:
    sources = harness.root / "private" / "sources"
    sources.mkdir(parents=True)
    (sources / "2026-11-10.json").write_text("not json")

    with pytest.raises(ManifestError):
        harness.run(FakeGitHub(), "--nightly")

    [(url, body)] = harness.pings
    assert url == f"{FETCH_URL}/fail"
    assert body.startswith("fetch cannot start: ")


def test_run_keeps_the_config_it_ran_with(harness: Harness) -> None:
    harness.run(FakeGitHub(), "2026-11-29")
    raw = REPOSITORY_CONFIG.read_bytes()
    stored = harness.root / "private" / "configs" / f"{hashlib.sha256(raw).hexdigest()}.toml"
    assert stored.read_bytes() == raw
