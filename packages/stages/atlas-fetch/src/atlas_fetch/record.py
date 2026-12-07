"""Turn a date's selection into its source manifest, and decide when a stored one gives way.

A stored ok manifest stays as it is unless the release it names has changed
upstream, a larger usable release has appeared, or the allowed instances
have changed. Later stages build on the release the manifest names, so
replacing it only for these reasons keeps their input steady. A manifest
that is missing or failed is always replaced, so it records the latest look.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass

from atlas_fetch.github import UpstreamRelease
from atlas_fetch.lookup import Candidate
from atlas_fetch.selection import Selection
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus

DIGEST_PREFIX = "sha256:"


@dataclass(frozen=True)
class FetchContext:
    """What every manifest of one run records about how its choice was made."""

    allowed_instances: tuple[str, ...]
    config_sha256: str
    pipeline_version: str


def build_manifest(
    date: dt.date, selection: Selection, context: FetchContext, fetched_at: dt.datetime
) -> SourceManifest:
    chosen = selection.chosen
    return SourceManifest(
        date=date,
        status=selection.status,
        fetched_at=fetched_at,
        allowed_instances=context.allowed_instances,
        config_sha256=context.config_sha256,
        pipeline_version=context.pipeline_version,
        repository=chosen.repository if chosen else None,
        release_tag=chosen.release.tag_name if chosen else None,
        instance=chosen.instance if chosen else None,
        assets=manifest_assets(chosen.release) if chosen else (),
        error=selection.error,
    )


def manifest_assets(release: UpstreamRelease) -> tuple[ReleaseAsset, ...]:
    """List RELEASE's files in name order, the order split parts join in."""
    return tuple(
        ReleaseAsset(name=asset.name, size=asset.size, sha256=sha256_of(asset.digest))
        for asset in sorted(release.assets, key=lambda asset: asset.name)
    )


def sha256_of(digest: str | None) -> str | None:
    """Return the hex of a GitHub digest such as sha256:60b5..., or None for another kind."""
    if digest is None or not digest.startswith(DIGEST_PREFIX):
        return None
    return digest.removeprefix(DIGEST_PREFIX)


def replacement_reason(
    stored: SourceManifest | None, fresh: SourceManifest, candidates: Sequence[Candidate]
) -> str | None:
    """Say why FRESH should replace STORED, or None when STORED stays.

    CANDIDATES are the releases found upstream in the same lookup as FRESH.
    """
    if stored is None:
        return "no manifest is stored"
    if stored.status is not SourceStatus.OK:
        return f"the stored manifest is {stored.status}"
    if stored.allowed_instances != fresh.allowed_instances:
        return "the allowed instances changed"
    current = stored_release_upstream(stored, candidates)
    if current is not None and manifest_assets(current.release) != stored.assets:
        return f"the files of {stored.release_tag} changed upstream"
    if fresh.status is SourceStatus.OK and total_size(fresh) > total_size(stored):
        return f"{fresh.release_tag} is larger than {stored.release_tag}"
    return None


def stored_release_upstream(
    stored: SourceManifest, candidates: Sequence[Candidate]
) -> Candidate | None:
    """Find the release STORED names among CANDIDATES, by repository and tag."""
    for candidate in candidates:
        same_repository = candidate.repository == stored.repository
        if same_repository and candidate.release.tag_name == stored.release_tag:
            return candidate
    return None


def total_size(manifest: SourceManifest) -> int:
    return sum(asset.size for asset in manifest.assets)
