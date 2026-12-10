from __future__ import annotations

import logging
from collections.abc import Iterator

import httpx2
import pytest

from atlas_extract.cli import quiet_http_logging
from atlas_extract.download import DownloadError, GitHubDownloads, asset_url, make_download_client
from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.manifest import ReleaseAsset

TAG = "v2026.11.29-planes-readsb-prod-0"
ASSET = ReleaseAsset(name=f"{TAG}.tar.aa", size=6, sha256=None)
RELEASE = ReleaseIdentity(repository="adsblol/globe_history_2026", release_tag=TAG, assets=(ASSET,))
URL = f"https://github.com/adsblol/globe_history_2026/releases/download/{TAG}/{TAG}.tar.aa"
FILE_HOST = "https://release-assets.githubusercontent.com/github-production-release-asset/1"


def downloads(handler: httpx2.MockTransport) -> GitHubDownloads:
    return GitHubDownloads(make_download_client(handler))


def read_part(source: GitHubDownloads) -> bytes:
    with source.open_part(RELEASE, ASSET) as chunks:
        return b"".join(chunks)


def test_asset_url_is_the_public_download_link() -> None:
    assert asset_url(RELEASE, ASSET) == URL


def test_download_follows_the_redirect_to_the_file_host_without_a_token() -> None:
    seen: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        if str(request.url) == URL:
            return httpx2.Response(302, headers={"Location": FILE_HOST})
        return httpx2.Response(200, content=b"abcdef")

    assert read_part(downloads(httpx2.MockTransport(answer))) == b"abcdef"
    assert [str(request.url) for request in seen] == [URL, FILE_HOST]
    assert all("authorization" not in request.headers for request in seen)


def test_missing_asset_fails_naming_the_link_and_status() -> None:
    source = downloads(httpx2.MockTransport(lambda _request: httpx2.Response(404)))
    with pytest.raises(DownloadError, match=f"GitHub answered {URL} with 404"):
        read_part(source)


def test_connection_failure_fails_naming_the_link() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection refused", request=request)

    with pytest.raises(DownloadError, match=f"could not download {URL}: connection refused"):
        read_part(downloads(httpx2.MockTransport(refuse)))


def test_connection_lost_while_streaming_fails_naming_the_link() -> None:
    class Dropping(httpx2.SyncByteStream):
        def __iter__(self) -> Iterator[bytes]:
            yield b"abc"
            raise httpx2.ReadError("connection reset")

    source = downloads(
        httpx2.MockTransport(lambda _request: httpx2.Response(200, stream=Dropping()))
    )
    with pytest.raises(DownloadError, match="connection reset"):
        read_part(source)


def test_part_is_logged_by_its_github_link_not_the_signed_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == URL:
            return httpx2.Response(302, headers={"Location": FILE_HOST + "?sig=secret"})
        return httpx2.Response(200, content=b"abcdef")

    quiet_http_logging()
    with caplog.at_level(logging.INFO):
        read_part(downloads(httpx2.MockTransport(answer)))
    assert f"streaming {URL}" in caplog.text
    assert "sig=secret" not in caplog.text
