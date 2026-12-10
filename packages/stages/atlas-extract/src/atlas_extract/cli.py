"""The atlas-extract command, keeping each date's advisory files and tracks around its events.

A nightly run builds, newest first, the dates of the last 30 whose source
manifest is ok and whose outputs do not rest on the release it names, at
most --max-dates of them. Dates left over wait for the next run, so a
backlog clears over several nights instead of one long one.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from atlas_extract.download import GitHubDownloads, make_download_client
from atlas_extract.extractor import STAGE, DateExtractor, ExtractContext
from atlas_extract.release import PartSource
from atlas_records.completions import dates_to_build
from atlas_runtime.dates import add_date_arguments, dates_from
from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.healthchecks import HealthcheckMonitor, Sender, send_ping
from atlas_runtime.priority import lower_cpu_priority
from atlas_runtime.runner import StageRunner, configure_logging
from atlas_runtime.settings import RuntimeSettings, healthcheck_url, runtime_settings
from atlas_runtime.version import pipeline_version
from atlas_schemas.config import load_detection_config
from atlas_schemas.errors import SchemaError
from atlas_storage.settings import open_storage, settings_from_environment
from atlas_storage.store import ObjectStore, StorageError

logger = logging.getLogger(__name__)

PACKAGE = "atlas-extract"
DEFAULT_MAX_DATES = 6
MIN_FREE_BYTES = 15_000_000_000
SETUP_ERRORS = (RuntimeSetupError, SchemaError, StorageError)


@dataclass(frozen=True)
class Services:
    """What a run reaches outside itself, so tests can stand in for each."""

    source: PartSource
    now: Callable[[], dt.datetime]
    lower_priority: Callable[[], object]
    send: Sender
    free_bytes: Callable[[Path], int]


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def free_disk_bytes(path: Path) -> int:
    """Return the free bytes on the disk that holds PATH, or would once it is made."""
    existing = path
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    return shutil.disk_usage(existing).free


def positive_count(text: str) -> int:
    if not text.isdigit() or int(text) == 0:
        raise argparse.ArgumentTypeError(f"must be a whole number above 0, got {text!r}")
    return int(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atlas-extract",
        description="Keep each date's advisory files and the track points around its events.",
    )
    add_date_arguments(parser, required=False)
    parser.add_argument(
        "--nightly",
        action="store_true",
        help="build the dates of the 30 before today (UTC) whose outputs do not match "
        "their source manifest, newest first, instead of naming dates",
    )
    parser.add_argument(
        "--max-dates",
        type=positive_count,
        default=None,
        metavar="N",
        help=f"with --nightly, build at most N dates (default {DEFAULT_MAX_DATES})",
    )
    return parser


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if bool(arguments.dates) == arguments.nightly:
        parser.error("name DATE arguments or give --nightly, but not both")
    if arguments.max_dates is not None and not arguments.nightly:
        parser.error("--max-dates applies only with --nightly")
    return arguments


def main(argv: Sequence[str] | None = None) -> int:
    """Run atlas-extract, returning 0 when every date succeeded and 1 otherwise."""
    configure_logging()
    quiet_http_logging()
    arguments = parse_arguments(argv)
    environment = dict(os.environ)
    try:
        with make_download_client() as http:
            services = Services(
                GitHubDownloads(http), utc_now, lower_cpu_priority, send_ping, free_disk_bytes
            )
            return run(arguments, environment, services)
    except SETUP_ERRORS as error:
        logger.error("atlas-extract cannot start: %s", error)
        return 1


def quiet_http_logging() -> None:
    """Keep the HTTP client's per-request lines out of the log, since they name signed links."""
    logging.getLogger("httpx2").setLevel(logging.WARNING)


@dataclass(frozen=True)
class Plan:
    """What a run needs once its settings are read and its dates chosen."""

    settings: RuntimeSettings
    extractor: DateExtractor
    dates: list[dt.date]


def run(arguments: argparse.Namespace, environment: Mapping[str, str], services: Services) -> int:
    """Extract the dates ARGUMENTS name, reporting a run that cannot start as failed."""
    monitor = HealthcheckMonitor(healthcheck_url(STAGE, environment), services.send)
    try:
        plan = make_plan(arguments, environment, services)
    except SETUP_ERRORS as error:
        monitor.fail(f"{STAGE} cannot start: {error}")
        raise

    def process(date: dt.date, scratch: Path) -> None:
        summary = plan.extractor.extract(date, scratch, services.now())
        logger.info("%s", summary.describe(date))

    runner = StageRunner(plan.settings, monitor, services.lower_priority)
    return runner.run(STAGE, plan.dates, process)


def make_plan(
    arguments: argparse.Namespace, environment: Mapping[str, str], services: Services
) -> Plan:
    settings = runtime_settings(STAGE, environment)
    check_free_disk(settings.scratch_root, services.free_bytes)
    store = open_storage(settings_from_environment(environment))
    extractor = DateExtractor(store, services.source, extract_context(settings, environment))
    if arguments.nightly:
        limit = arguments.max_dates or DEFAULT_MAX_DATES
        dates = nightly_dates(store, services.now().date(), limit)
    else:
        dates = dates_from(arguments)
    return Plan(settings, extractor, dates)


def check_free_disk(scratch_root: Path, free_bytes: Callable[[Path], int]) -> None:
    free = free_bytes(scratch_root)
    if free < MIN_FREE_BYTES:
        raise RuntimeSetupError(
            f"extraction needs {MIN_FREE_BYTES / 1e9:.0f} GB free under {scratch_root}, "
            f"but only {free / 1e9:.1f} GB is"
        )


def nightly_dates(store: ObjectStore, today: dt.date, limit: int) -> list[dt.date]:
    """Return at most LIMIT of the dates to build, newest first, logging those left for later."""
    due = dates_to_build(store, STAGE, today)
    if len(due) > limit:
        waiting = ", ".join(date.isoformat() for date in due[limit:])
        logger.info("%d more dates wait for a later run: %s", len(due) - limit, waiting)
    return due[:limit]


def extract_context(settings: RuntimeSettings, environment: Mapping[str, str]) -> ExtractContext:
    loaded = load_detection_config(settings.config_file)
    return ExtractContext(
        advisory=loaded.config.advisory,
        config_sha256=loaded.sha256,
        pipeline_version=pipeline_version(PACKAGE, environment),
        memory_limit_mb=settings.memory_limit_mb,
    )
