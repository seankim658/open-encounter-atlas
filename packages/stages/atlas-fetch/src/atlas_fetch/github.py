"""Look up adsb.lol releases through GitHub's REST API.

ATLAS_GITHUB_TOKEN is sent with every request when it is set, which raises
GitHub's limit of 60 requests an hour. Fetch works without one.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping

import httpx2
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from atlas_schemas.errors import describe_validation_error

API_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
TOKEN = "ATLAS_GITHUB_TOKEN"  # noqa: S105 the setting's name, not a secret
TIMEOUT_SECONDS = 30
USER_AGENT = "open-encounter-atlas"
MAX_MESSAGE_CHARACTERS = 300


class GitHubError(Exception):
    """GitHub could not be reached, or answered with something fetch cannot use."""


class RateLimitError(GitHubError):
    """GitHub refused a request because the client sent too many."""


class UpstreamAsset(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str = Field(min_length=1)
    size: int = Field(ge=0)
    state: str
    digest: str | None = None


class UpstreamRelease(BaseModel):
    """One release as GitHub reports it, keeping only the fields fetch reads."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    tag_name: str = Field(min_length=1)
    assets: tuple[UpstreamAsset, ...]


def make_http_client(
    environment: Mapping[str, str], transport: httpx2.BaseTransport | None = None
) -> httpx2.Client:
    """Build the HTTP client for GitHub's API, carrying the token when one is set."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": USER_AGENT,
    }
    token = environment.get(TOKEN) or None
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return httpx2.Client(
        base_url=API_URL, headers=headers, timeout=TIMEOUT_SECONDS, transport=transport
    )


class GitHubClient:
    """Ask GitHub for releases by tag, and stop asking once it refuses for rate limiting.

    After that refusal every later lookup fails at once without a request,
    so a run over many dates does not keep pressing a limit already used up.
    """

    def __init__(self, http: httpx2.Client) -> None:
        self._http = http
        self._rate_limit_reason: str | None = None

    def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None:
        """Return the release REPOSITORY holds under TAG, or None when it holds none."""
        if self._rate_limit_reason is not None:
            raise RateLimitError(self._rate_limit_reason)
        path = f"/repos/{repository}/releases/tags/{tag}"
        try:
            response = self._http.get(path)
        except httpx2.HTTPError as error:
            raise GitHubError(f"could not reach GitHub for {path}: {error}") from error
        if response.status_code == httpx2.codes.NOT_FOUND:
            return None
        if reason := rate_limit_reason(path, response):
            self._rate_limit_reason = reason
            raise RateLimitError(reason)
        if response.status_code != httpx2.codes.OK:
            raise GitHubError(
                f"GitHub answered {path} with {response.status_code}: {message_of(response)}"
            )
        return parse_release(path, response)


def rate_limit_reason(path: str, response: httpx2.Response) -> str | None:
    """Say why GitHub refused PATH for rate limiting, or None when it did not."""
    if response.status_code == httpx2.codes.TOO_MANY_REQUESTS:
        wait = response.headers.get("retry-after", "not given")
        return f"GitHub refused {path} for sending too many requests (Retry-After {wait})"
    used_up = response.headers.get("x-ratelimit-remaining") == "0"
    if response.status_code == httpx2.codes.FORBIDDEN and used_up:
        return (
            f"GitHub refused {path} because the API rate limit is used up until "
            f"{reset_time(response)}. Setting {TOKEN} raises the limit"
        )
    return None


def reset_time(response: httpx2.Response) -> str:
    raw = response.headers.get("x-ratelimit-reset", "")
    if not raw.isdigit():
        return "an unknown time"
    reset = dt.datetime.fromtimestamp(int(raw), dt.UTC)
    return reset.strftime("%Y-%m-%dT%H:%M:%SZ")


def message_of(response: httpx2.Response) -> str:
    """Return the message GitHub put in an error answer, or the start of its text."""
    try:
        body: object = response.json()
    except ValueError:
        return response.text[:MAX_MESSAGE_CHARACTERS]
    if isinstance(body, dict):
        message = body.get("message")
        if isinstance(message, str):
            return message
    return response.text[:MAX_MESSAGE_CHARACTERS]


def parse_release(path: str, response: httpx2.Response) -> UpstreamRelease:
    try:
        return UpstreamRelease.model_validate_json(response.content)
    except ValidationError as error:
        source = f"GitHub's answer to {path}"
        raise GitHubError(describe_validation_error(source, error)) from error
