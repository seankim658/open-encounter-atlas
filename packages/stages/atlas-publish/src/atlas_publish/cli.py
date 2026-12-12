"""The atlas-publish command, building each date's published files into staging.

A nightly run builds, newest first, the dates of the last 30 whose advisory
events rest on the release their source manifest names, and whose staged
files are missing, rest on another release or are older than those events,
at most --max-dates of them.

Every run then rebuilds the staging index and copies the layers
ATLAS_PUBLISH_RELEASED_LAYERS names to the public store, even when no date
was due, so releasing a layer takes effect on the next run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from atlas_publish.builder import STAGE, UPSTREAM, DateBuilder, PublishContext
from atlas_publish.release import Finisher, ReleaseSettingsError, released_layers
from atlas_records.completions import dates_to_build
from atlas_records.configs import keep_detection_config
from atlas_runtime.dates import add_date_arguments, dates_from
from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.healthchecks import HealthcheckMonitor, Sender, send_ping
from atlas_runtime.nightly import add_nightly_arguments, check_nightly_arguments, limit_dates
from atlas_runtime.priority import lower_cpu_priority
from atlas_runtime.runner import StageRunner, configure_logging
from atlas_runtime.settings import RuntimeSettings, healthcheck_url, runtime_settings
from atlas_runtime.version import pipeline_version
from atlas_schemas.config import LoadedConfig
from atlas_schemas.errors import SchemaError
from atlas_storage.settings import open_storage, settings_from_environment
from atlas_storage.store import StorageError

logger = logging.getLogger(__name__)

PACKAGE = "atlas-publish"
DEFAULT_MAX_DATES = 6
SETUP_ERRORS = (RuntimeSetupError, SchemaError, StorageError, ReleaseSettingsError)
RELEASED_LAYERS = "ATLAS_PUBLISH_RELEASED_LAYERS"


@dataclass(frozen=True)
class Services:
    """What a run reaches outside itself, so tests can stand in for each."""

    now: Callable[[], dt.datetime]
    lower_priority: Callable[[], object]
    send: Sender


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atlas-publish",
        description="Build each date's published files into staging.",
    )
    add_date_arguments(parser, required=False)
    add_nightly_arguments(
        parser,
        "the dates of the 30 before today (UTC) whose staged files are missing or older than "
        "their advisory events",
        DEFAULT_MAX_DATES,
    )
    return parser


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    check_nightly_arguments(parser, arguments)
    return arguments


def main(argv: Sequence[str] | None = None) -> int:
    """Run atlas-publish, returning 0 when every date succeeded and 1 otherwise."""
    configure_logging()
    arguments = parse_arguments(argv)
    services = Services(utc_now, lower_cpu_priority, send_ping)
    try:
        return run(arguments, dict(os.environ), services)
    except SETUP_ERRORS as error:
        logger.error("atlas-publish cannot start: %s", error)
        return 1


@dataclass(frozen=True)
class Plan:
    """What a run needs once its settings are read and its dates chosen."""

    settings: RuntimeSettings
    builder: DateBuilder
    finisher: Finisher
    dates: list[dt.date]


def run(arguments: argparse.Namespace, environment: Mapping[str, str], services: Services) -> int:
    """Build the dates ARGUMENTS name, reporting a run that cannot start as failed."""
    monitor = HealthcheckMonitor(healthcheck_url(STAGE, environment), services.send)
    try:
        plan = make_plan(arguments, environment, services)
    except SETUP_ERRORS as error:
        monitor.fail(f"{STAGE} cannot start: {error}")
        raise

    def process(date: dt.date, scratch: Path) -> None:
        summary = plan.builder.build(date, scratch, services.now())
        logger.info("%s", summary.describe(date))

    def finish() -> None:
        summary = plan.finisher.finish(services.now())
        logger.info("%s", summary.describe())

    runner = StageRunner(plan.settings, monitor, services.lower_priority)
    return runner.run(STAGE, plan.dates, process, finish)


def make_plan(
    arguments: argparse.Namespace, environment: Mapping[str, str], services: Services
) -> Plan:
    settings = runtime_settings(STAGE, environment)
    store = open_storage(settings_from_environment(environment))
    loaded = keep_detection_config(store, settings.config_file)
    builder = DateBuilder(store, publish_context(loaded, settings, environment))
    finisher = Finisher(store, released_layers(environment.get(RELEASED_LAYERS, "")))
    if arguments.nightly:
        due = dates_to_build(store, STAGE, services.now().date(), after=UPSTREAM)
        dates = limit_dates(due, arguments.max_dates or DEFAULT_MAX_DATES)
    else:
        dates = dates_from(arguments)
    return Plan(settings, builder, finisher, dates)


def publish_context(
    loaded: LoadedConfig, settings: RuntimeSettings, environment: Mapping[str, str]
) -> PublishContext:
    return PublishContext(
        clip_row_group_rows=loaded.config.publish.clip_row_group_rows,
        config_sha256=loaded.sha256,
        pipeline_version=pipeline_version(PACKAGE, environment),
        memory_limit_mb=settings.memory_limit_mb,
    )
