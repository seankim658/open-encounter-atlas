"""The atlas-fetch command, which records each date's adsb.lol release in its source manifest.

ATLAS_HEALTHCHECK_FRESHNESS_URL is a Healthchecks.io check of its own, pinged
whenever a run records a date of the last week as ok for the first time. Its
check alerts when no new day has arrived for longer than its period allows.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from atlas_fetch.fetcher import DateFetcher
from atlas_fetch.github import GitHubClient, make_http_client
from atlas_fetch.lookup import ReleaseSource
from atlas_fetch.nightly import StatusLookup, is_recent, nightly_dates
from atlas_fetch.record import FetchContext
from atlas_records.configs import keep_detection_config
from atlas_records.manifests import load_manifest
from atlas_runtime.dates import add_date_arguments, dates_from
from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.healthchecks import HealthcheckMonitor, Sender, send_ping
from atlas_runtime.priority import lower_cpu_priority
from atlas_runtime.runner import StageRunner, configure_logging
from atlas_runtime.settings import RuntimeSettings, healthcheck_url, runtime_settings
from atlas_runtime.version import pipeline_version
from atlas_schemas.config import LoadedConfig
from atlas_schemas.errors import SchemaError
from atlas_schemas.manifest import SourceStatus
from atlas_storage.settings import open_storage, settings_from_environment
from atlas_storage.store import ObjectStore, StorageError

logger = logging.getLogger(__name__)

STAGE = "fetch"
PACKAGE = "atlas-fetch"
FRESHNESS = "freshness"
SETUP_ERRORS = (RuntimeSetupError, SchemaError, StorageError)


@dataclass(frozen=True)
class Services:
    """What a run reaches outside itself, so tests can stand in for each."""

    source: ReleaseSource
    now: Callable[[], dt.datetime]
    lower_priority: Callable[[], object]
    send: Sender


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atlas-fetch",
        description="Record which adsb.lol release serves each date, in its source manifest.",
    )
    add_date_arguments(parser, required=False)
    parser.add_argument(
        "--nightly",
        action="store_true",
        help="fetch the 7 dates before today (UTC), and any of the 30 before it "
        "whose manifest is missing or failed, instead of naming dates",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write a new manifest even when the stored one would stay",
    )
    return parser


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if bool(arguments.dates) == arguments.nightly:
        parser.error("name DATE arguments or give --nightly, but not both")
    return arguments


def main(argv: Sequence[str] | None = None) -> int:
    """Run atlas-fetch, returning 0 when every date succeeded and 1 otherwise."""
    configure_logging()
    arguments = parse_arguments(argv)
    environment = dict(os.environ)
    try:
        with make_http_client(environment) as http:
            services = Services(GitHubClient(http), utc_now, lower_cpu_priority, send_ping)
            return run(arguments, environment, services)
    except SETUP_ERRORS as error:
        logger.error("atlas-fetch cannot start: %s", error)
        return 1


@dataclass(frozen=True)
class Plan:
    """What a run needs once its settings are read and its dates chosen."""

    settings: RuntimeSettings
    fetcher: DateFetcher
    dates: list[dt.date]
    today: dt.date


def run(arguments: argparse.Namespace, environment: Mapping[str, str], services: Services) -> int:
    """Fetch the dates ARGUMENTS name, reporting a run that cannot start as failed."""
    monitor = HealthcheckMonitor(healthcheck_url(STAGE, environment), services.send)
    try:
        plan = make_plan(arguments, environment, services)
    except SETUP_ERRORS as error:
        monitor.fail(f"{STAGE} cannot start: {error}")
        raise
    fresh: list[dt.date] = []

    def process(date: dt.date, _scratch: Path) -> None:
        outcome = plan.fetcher.fetch(date, services.now(), force=arguments.force)
        if outcome.newly_ok and is_recent(date, plan.today):
            fresh.append(date)

    runner = StageRunner(plan.settings, monitor, services.lower_priority)
    status = runner.run(STAGE, plan.dates, process)
    report_fresh_dates(fresh, healthcheck_url(FRESHNESS, environment), services.send)
    return status


def make_plan(
    arguments: argparse.Namespace, environment: Mapping[str, str], services: Services
) -> Plan:
    settings = runtime_settings(STAGE, environment)
    store = open_storage(settings_from_environment(environment))
    loaded = keep_detection_config(store, settings.config_file)
    fetcher = DateFetcher(services.source, store, fetch_context(loaded, environment))
    today = services.now().date()
    if arguments.nightly:
        dates = nightly_dates(today, stored_status(store))
    else:
        dates = dates_from(arguments)
    return Plan(settings, fetcher, dates, today)


def fetch_context(loaded: LoadedConfig, environment: Mapping[str, str]) -> FetchContext:
    return FetchContext(
        allowed_instances=loaded.config.source.allowed_instances,
        config_sha256=loaded.sha256,
        pipeline_version=pipeline_version(PACKAGE, environment),
    )


def stored_status(store: ObjectStore) -> StatusLookup:
    def lookup(date: dt.date) -> SourceStatus | None:
        manifest = load_manifest(store, date)
        return manifest.status if manifest else None

    return lookup


def report_fresh_dates(fresh: list[dt.date], url: str | None, send: Sender) -> None:
    """Ping the freshness check when the run recorded a recent date as ok for the first time."""
    if not fresh:
        return
    days = ", ".join(date.isoformat() for date in sorted(fresh))
    HealthcheckMonitor(url, send).success(f"recorded as ok for the first time: {days}")
