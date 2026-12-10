"""Stream release parts from GitHub's public download links.

Release downloads need no token, so none is sent. GitHub answers each link
with a redirect to its file host, which the client follows. Each part is
logged by its GitHub link, since the file host's link carries a signed
token that expires within the hour.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import quote

import httpx2

from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.manifest import ReleaseAsset

logger = logging.getLogger(__name__)

DOWNLOAD_URL = "https://github.com"
USER_AGENT = "open-encounter-atlas"
CHUNK_BYTES = 1024 * 1024
TIMEOUT = httpx2.Timeout(60.0, connect=30.0)


class DownloadError(Exception):
    """A release part could not be streamed from GitHub."""


def make_download_client(transport: httpx2.BaseTransport | None = None) -> httpx2.Client:
    return httpx2.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
        follow_redirects=True,
        transport=transport,
    )


def asset_url(release: ReleaseIdentity, asset: ReleaseAsset) -> str:
    tag, name = quote(release.release_tag, safe=""), quote(asset.name, safe="")
    return f"{DOWNLOAD_URL}/{release.repository}/releases/download/{tag}/{name}"


class GitHubDownloads:
    """Stream each release part from its GitHub download link."""

    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    @contextmanager
    def open_part(self, release: ReleaseIdentity, asset: ReleaseAsset) -> Iterator[Iterator[bytes]]:
        url = asset_url(release, asset)
        logger.info("streaming %s", url)
        try:
            with self._http.stream("GET", url) as response:
                if response.status_code != httpx2.codes.OK:
                    raise DownloadError(f"GitHub answered {url} with {response.status_code}")
                yield response.iter_bytes(CHUNK_BYTES)
        except httpx2.HTTPError as error:
            raise DownloadError(f"could not download {url}: {error}") from error
