"""Report each stage run to its own Healthchecks.io check."""

from __future__ import annotations

import logging
import urllib.request
import uuid
from collections.abc import Callable

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 100_000
TIMEOUT_SECONDS = 10

Sender = Callable[[str, bytes], None]


def send_ping(url: str, body: bytes) -> None:
    request = urllib.request.Request(url, data=body, method="POST")  # noqa: S310
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):  # noqa: S310
        pass


class HealthcheckMonitor:
    """Ping the start and end of one run to a check's ping URL.

    Every ping of a run carries the same run ID, so Healthchecks.io pairs
    them and measures the run. A URL of None sends nothing. A ping that
    cannot be delivered is logged and never fails the stage, since an
    outage of the monitor must not stop the pipeline.
    """

    def __init__(self, url: str | None, send: Sender = send_ping) -> None:
        self._url = url.rstrip("/") if url else None
        self._send = send
        self._run_id = str(uuid.uuid4())

    def start(self) -> None:
        self._ping("/start", "")

    def success(self, summary: str) -> None:
        self._ping("", summary)

    def fail(self, summary: str) -> None:
        self._ping("/fail", summary)

    def _ping(self, suffix: str, summary: str) -> None:
        if self._url is None:
            return
        url = f"{self._url}{suffix}?rid={self._run_id}"
        body = summary.encode("utf-8")[:MAX_BODY_BYTES]
        try:
            self._send(url, body)
        except OSError as error:
            logger.warning("could not ping Healthchecks at %s: %s", url, error)
