"""A small release for extraction tests, built from hand-written advisories and real tracks.

The advisory file holds two messages from each aircraft of the 2026-11-29
Charlotte encounter, naming each other, and two from an aircraft over Kansas
that names no threat and has no track in the release. The traces are the
encounter's real track files from fixtures/.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import io
import json
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus

FIXTURES = Path(__file__).parent / "fixtures"
DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0
REPOSITORY = "adsblol/globe_history_2026"
TAG = "v2026.11.29-planes-readsb-prod-0"
PART_BYTES = 100_000
CRJ_KEY = "2026-11-29:a71aa5:01:58:34.2"
ERJ_KEY = "2026-11-29:a8c6e8:01:58:34.5"
KANSAS_KEY = "2026-11-29:a2c205:20:19:37.0"
ADVISORY_CSV = b"utc,hex,advisory\n"


def advisory(
    address: str, seconds: float, threat: str | None, position: tuple[float, float, int]
) -> dict[str, Any]:
    clock = dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)
    message: dict[str, Any] = {
        "utc": clock.strftime("%Y-%m-%d %H:%M:%S.") + str(clock.microsecond // 100_000),
        "unix_timestamp": MIDNIGHT + seconds,
        "advisory": "Climb",
        "advisory_complement": "",
        "TTI": "01" if threat else "10",
    }
    if threat:
        message["threat_id_hex"] = threat
    lat, lon, altitude = position
    return {
        "hex": address,
        "type": "adsb_icao",
        "lat": lat,
        "lon": lon,
        "alt_baro": altitude,
        "acas_ra": message,
    }


ADVISORIES = [
    advisory("a71aa5", 7114.2, "a8c6e8", (35.5194, -80.9944, 6600)),
    advisory("a8c6e8", 7114.5, "a71aa5", (35.5261, -80.9921, 7100)),
    advisory("a8c6e8", 7168.0, "a71aa5", (35.5900, -80.9400, 7600)),
    advisory("a71aa5", 7171.0, "a8c6e8", (35.5800, -80.9500, 6200)),
    advisory("a2c205", 73177.0, None, (38.67, -98.10, 31000)),
    advisory("a2c205", 73190.0, None, (38.68, -98.09, 31000)),
]


def advisory_file() -> bytes:
    return gzip.compress(
        b"".join(json.dumps(line).encode() + b"\n" for line in ADVISORIES), mtime=0
    )


def trace(address: str) -> bytes:
    return (FIXTURES / f"trace_full_{address}.json").read_bytes()


def release_tar(traces_first: bool = False) -> bytes:
    advisories = [("./acas/acas.json.gz", advisory_file()), ("./acas/acas.csv.gz", ADVISORY_CSV)]
    traces = [
        ("./traces/a5/trace_full_a71aa5.json", trace("a71aa5")),
        ("./traces/e8/trace_full_a8c6e8.json", trace("a8c6e8")),
    ]
    middle = traces + advisories if traces_first else advisories + traces
    members = [("./heatmap/17.bin.ttf", b"\x00" * 5000), *middle, ("./LICENSE-ODbL.txt", b"ODbL")]
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeRelease:
    """Serve a release's parts from memory, counting how often each is opened."""

    def __init__(self, data: bytes) -> None:
        cuts = range(0, len(data), PART_BYTES)
        self.parts = {
            f"{TAG}.tar.a{chr(ord('a') + index)}": data[start : start + PART_BYTES]
            for index, start in enumerate(cuts)
        }
        self.opened: list[str] = []

    def assets(self) -> tuple[ReleaseAsset, ...]:
        return tuple(
            ReleaseAsset(name=name, size=len(data), sha256=hashlib.sha256(data).hexdigest())
            for name, data in self.parts.items()
        )

    @contextmanager
    def open_part(self, release: ReleaseIdentity, asset: ReleaseAsset) -> Iterator[Iterator[bytes]]:
        self.opened.append(asset.name)
        data = self.parts[asset.name]
        yield (data[start : start + 8192] for start in range(0, len(data), 8192))


def ok_manifest(assets: tuple[ReleaseAsset, ...], date: dt.date = DATE) -> SourceManifest:
    return SourceManifest(
        date=date,
        status=SourceStatus.OK,
        fetched_at=dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC),
        allowed_instances=("readsb-prod-0", "readsb-staging-0"),
        config_sha256="0" * 64,
        pipeline_version="0.1.0",
        repository=REPOSITORY,
        release_tag=TAG,
        instance="readsb-prod-0",
        assets=assets,
    )
