from __future__ import annotations

import logging
import threading
import urllib.error
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest

from atlas_runtime.healthchecks import MAX_BODY_BYTES, HealthcheckMonitor

URL = "https://hc-ping.com/0b7c1f7e-6a2d-4f1b-9b55-3f2d7a1c9e00"


class Recorder:
    def __init__(self) -> None:
        self.pings: list[tuple[str, bytes]] = []

    def __call__(self, url: str, body: bytes) -> None:
        self.pings.append((url, body))


def test_a_run_pings_start_then_success_with_one_run_id() -> None:
    recorder = Recorder()
    monitor = HealthcheckMonitor(URL + "/", recorder)
    monitor.start()
    monitor.success("fetch: 3 dates processed, 0 failed")
    (start_url, start_body), (end_url, end_body) = recorder.pings
    run_id = start_url.split("?rid=")[1]
    assert start_url == f"{URL}/start?rid={run_id}"
    assert start_body == b""
    assert end_url == f"{URL}?rid={run_id}"
    assert end_body == b"fetch: 3 dates processed, 0 failed"


def test_failure_pings_the_fail_endpoint() -> None:
    recorder = Recorder()
    HealthcheckMonitor(URL, recorder).fail("2026-11-29 failed")
    assert recorder.pings[0][0].startswith(f"{URL}/fail?rid=")


def test_each_run_gets_its_own_id() -> None:
    recorder = Recorder()
    HealthcheckMonitor(URL, recorder).start()
    HealthcheckMonitor(URL, recorder).start()
    assert recorder.pings[0][0] != recorder.pings[1][0]


def test_no_url_sends_nothing() -> None:
    recorder = Recorder()
    monitor = HealthcheckMonitor(None, recorder)
    monitor.start()
    monitor.fail("x")
    assert recorder.pings == []


def test_long_summary_is_cut_to_the_body_limit() -> None:
    recorder = Recorder()
    HealthcheckMonitor(URL, recorder).fail("x" * (MAX_BODY_BYTES + 10))
    assert len(recorder.pings[0][1]) == MAX_BODY_BYTES


def test_undeliverable_ping_is_logged_and_does_not_raise(caplog: pytest.LogCaptureFixture) -> None:
    def unreachable(url: str, body: bytes) -> None:
        raise urllib.error.URLError("name resolution failed")

    with caplog.at_level(logging.WARNING):
        HealthcheckMonitor(URL, unreachable).start()
    assert "could not ping Healthchecks" in caplog.text
    assert "name resolution failed" in caplog.text


class PingHandler(BaseHTTPRequestHandler):
    received: ClassVar[list[tuple[str, str, bytes]]] = []

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        PingHandler.received.append((self.command, self.path, self.rfile.read(length)))
        self.send_response(404 if self.path.startswith("/missing") else 200)
        self.end_headers()

    def log_message(self, message_format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[str]:
    PingHandler.received.clear()
    httpd = HTTPServer(("127.0.0.1", 0), PingHandler)
    thread = threading.Thread(target=httpd.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def test_ping_is_posted_with_its_summary(server: str) -> None:
    HealthcheckMonitor(f"{server}/check").fail("2026-11-29 failed")
    ((method, path, body),) = PingHandler.received
    assert (method, body) == ("POST", b"2026-11-29 failed")
    assert path.startswith("/check/fail?rid=")


def test_http_error_status_is_logged(server: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        HealthcheckMonitor(f"{server}/missing").start()
    assert "could not ping Healthchecks" in caplog.text
    assert "404" in caplog.text
