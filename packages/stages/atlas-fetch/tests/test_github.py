from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import httpx2
import pytest

from atlas_fetch.github import GitHubClient, GitHubError, RateLimitError, make_http_client

RECORDINGS = Path(__file__).parent / "recordings"
REPOSITORY = "adsblol/globe_history_2026"
TAG = "v2026.11.29-planes-readsb-prod-0"


def recorded(name: str) -> httpx2.Response:
    """Rebuild a response GitHub gave on 2026-12-06 from its recording."""
    document = json.loads((RECORDINGS / f"{name}.json").read_text())
    return httpx2.Response(document["status"], headers=document["headers"], json=document["body"])


class Upstream:
    """Answer every request with the next queued response, and keep each request."""

    def __init__(self, *responses: httpx2.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.responses.pop(0)

    def client(self, environment: dict[str, str] | None = None) -> GitHubClient:
        transport = httpx2.MockTransport(self)
        return GitHubClient(make_http_client(environment or {}, transport))


def test_release_is_read_from_its_tag() -> None:
    upstream = Upstream(recorded("release-2026-11-29-prod-0"))
    release = upstream.client().release_by_tag(REPOSITORY, TAG)

    assert release is not None
    assert release.tag_name == TAG
    assert [asset.name for asset in release.assets] == [f"{TAG}.tar.aa", f"{TAG}.tar.ab"]
    assert [asset.size for asset in release.assets] == [2000000000, 1412696576]
    assert {asset.state for asset in release.assets} == {"uploaded"}
    assert release.assets[0].digest == (
        "sha256:60b59ec5fc4cb7f442592bbc1f0ed13ea4240535296b8c795faf216c55dcc79c"
    )
    request = upstream.requests[0]
    assert str(request.url) == f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{TAG}"
    assert request.headers["accept"] == "application/vnd.github+json"
    assert request.headers["x-github-api-version"] == "2022-11-28"
    assert "authorization" not in request.headers


def test_token_is_sent_when_set() -> None:
    upstream = Upstream(recorded("release-2026-11-29-prod-0"))
    upstream.client({"ATLAS_GITHUB_TOKEN": "ghp_example"}).release_by_tag(REPOSITORY, TAG)
    assert upstream.requests[0].headers["authorization"] == "Bearer ghp_example"


def test_empty_token_sends_none() -> None:
    upstream = Upstream(recorded("release-2026-11-29-prod-0"))
    upstream.client({"ATLAS_GITHUB_TOKEN": ""}).release_by_tag(REPOSITORY, TAG)
    assert "authorization" not in upstream.requests[0].headers


def test_unknown_tag_is_none() -> None:
    upstream = Upstream(recorded("tag-not-found"))
    assert upstream.client().release_by_tag(REPOSITORY, "v2026.11.29-planes-nosuch-0") is None


def test_used_up_rate_limit_names_the_reset_time_and_the_token() -> None:
    upstream = Upstream(recorded("rate-limited"))
    with pytest.raises(RateLimitError) as raised:
        upstream.client().release_by_tag(REPOSITORY, TAG)
    reset = dt.datetime.fromtimestamp(1796595879, dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert f"rate limit is used up until {reset}" in str(raised.value)
    assert "Setting ATLAS_GITHUB_TOKEN raises the limit" in str(raised.value)


def test_too_many_requests_names_the_wait() -> None:
    upstream = Upstream(recorded("abuse-limited"))
    with pytest.raises(RateLimitError, match=r"too many requests \(Retry-After 1\)"):
        upstream.client().release_by_tag(REPOSITORY, TAG)


def test_after_a_rate_limit_later_lookups_send_nothing() -> None:
    upstream = Upstream(recorded("rate-limited"))
    client = upstream.client()
    with pytest.raises(RateLimitError):
        client.release_by_tag(REPOSITORY, TAG)
    with pytest.raises(RateLimitError, match="rate limit is used up"):
        client.release_by_tag(REPOSITORY, "v2026.11.30-planes-readsb-prod-0")
    assert len(upstream.requests) == 1


def test_forbidden_with_requests_left_is_not_a_rate_limit() -> None:
    forbidden = httpx2.Response(
        403, headers={"x-ratelimit-remaining": "42"}, json={"message": "Resource not accessible"}
    )
    upstream = Upstream(forbidden, recorded("release-2026-11-29-prod-0"))
    client = upstream.client()
    with pytest.raises(
        GitHubError, match=r"answered .* with 403: Resource not accessible"
    ) as raised:
        client.release_by_tag(REPOSITORY, TAG)
    assert not isinstance(raised.value, RateLimitError)
    assert client.release_by_tag(REPOSITORY, TAG) is not None


def test_server_error_names_the_status_and_message() -> None:
    upstream = Upstream(httpx2.Response(502, text="Bad gateway"))
    with pytest.raises(GitHubError, match=f"releases/tags/{TAG} with 502: Bad gateway"):
        upstream.client().release_by_tag(REPOSITORY, TAG)


def test_unreachable_github_is_an_error() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection refused", request=request)

    client = GitHubClient(make_http_client({}, httpx2.MockTransport(refuse)))
    with pytest.raises(GitHubError, match=r"could not reach GitHub .* connection refused"):
        client.release_by_tag(REPOSITORY, TAG)


def test_answer_that_is_not_a_release_names_the_field() -> None:
    body: dict[str, Any] = {"tag_name": TAG, "assets": [{"name": "x.tar", "size": -5}]}
    upstream = Upstream(httpx2.Response(200, json=body))
    with pytest.raises(GitHubError) as raised:
        upstream.client().release_by_tag(REPOSITORY, TAG)
    message = str(raised.value)
    assert f"GitHub's answer to /repos/{REPOSITORY}/releases/tags/{TAG}: assets.0.size" in message
    assert "assets.0.state: Field required" in message
