# Open Encounter Atlas

An open dataset of TCAS resolution advisories and computed close approaches in US airspace, built from [adsb.lol](https://adsb.lol)'s daily archive releases.

The pipeline is a uv workspace with one package per stage, in `packages/stages/`, and the code the stages share, in `packages/shared/`.

## Development

Install [uv](https://docs.astral.sh/uv/), then set up the environment with every workspace package.

```bash
uv sync --all-packages
```

Run every check (lint, format, types, dependencies, import rules, licenses and tests) before sending a change. `--help` describes the options, including `--packages` for a quicker run on chosen packages.

```bash
bash scripts/check.sh
```

## The site

The website lives in `site/`, a SvelteKit project managed with pnpm. `site/README.md` describes how to run and deploy it. The check script checks it with the pipeline, and `bash scripts/check.sh --packages site` checks it alone.

## Running fetch

`atlas-fetch` records which adsb.lol release serves each date, in `sources/{date}.json` in private storage. Settings come from the environment. `.env.example` lists them, and its defaults keep everything in `data/` on your machine.

```bash
cp .env.example .env
uv run --env-file .env atlas-fetch 2026-11-29 2026-12-01..2026-12-05
uv run --env-file .env atlas-fetch --nightly
```

`--nightly` takes the 7 dates before today in UTC, and any of the 30 before that still missing or failed. A stored manifest only changes when the release upstream calls for it, and `--force` writes a new one anyway. `deploy/README.md` describes the nightly run on a server.

Every stage reads the detection config, `config/detection.toml` or the file `ATLAS_CONFIG_FILE` names, and records its SHA-256 in each output. Each run also keeps the config's bytes at `configs/{sha256}.toml` in private storage, once per config, so the settings behind any output can be found again after the file changes.

## Building advisory events

`atlas-extract` keeps each date's advisory messages, the track points around its events and the record adsb.lol's aircraft database gives for each aircraft those points belong to, and `atlas-ra` turns them into advisory events in `ra_events/{date}.parquet`, with each kept event's messages in `ra_messages/{date}.parquet`. Run them in that order, since `atlas-ra` builds a date only once extraction has built it from the release its manifest names.

```bash
uv run --env-file .env atlas-extract 2026-11-29
uv run --env-file .env atlas-ra 2026-11-29
uv run --env-file .env atlas-ra --nightly
```

With `--nightly`, `atlas-ra` builds the dates of the last 30 whose events are missing or older than their extraction, at most 6 of them, newest first, and `--max-dates` changes the limit. It keeps only events whose first position lies in the region `config/region/` describes.

## Staging published files

`atlas-publish` builds a date's published files from its advisory events, messages and clips, and stores them under `staging/` in the private store. Nothing reaches the public store yet.

```bash
uv run --env-file .env atlas-publish 2026-11-29
uv run --env-file .env atlas-publish --nightly
```

The event and message files are staged unchanged, once every message is found to belong to an event and every event to have a message. The clip file holds one row per point for each event the point serves, only for events the advisory stage kept, with each point's time as a UTC timestamp, sorted by event key, address and time. It is split into row groups of at most `clip_row_group_rows` rows, set in `config/detection.toml`, so a reader can fetch one event's rows without the rest of the day. The aircraft file holds the database record of each aircraft in the published clip file, one row each and no other, and a date is refused when any aircraft has no row or more than one. A date is staged only once its advisory events are built from its latest extraction. Every detection config the date's rows or its entry name is staged beside the files at `config/{sha256}.toml`, copied from those every stage keeps, so a reader can look up the settings behind any row. With `--nightly`, `atlas-publish` stages the dates of the last 30 whose staged files are missing or older than their advisory events, at most 6 of them, newest first.

Every run also stages `staging/data-dictionary.md`, the data dictionary that describes every published file, column and method. Its one source is `packages/shared/atlas-schemas/src/atlas_schemas/data_dictionary.md`, which ships with the code, and a test fails when a published column or index field is missing from it or listed out of order. Every run then rewrites `staging/index.json`, which lists each staged date with its files' row counts, sizes, SHA-256 and footer lengths, and each date whose source is missing or failed with no files. Nothing reaches the public store until a layer is released. To release one, after its replay review, name it in `ATLAS_PUBLISH_RELEASED_LAYERS`:

```bash
ATLAS_PUBLISH_RELEASED_LAYERS=ra
```

From the next run on, every staged date of that layer that the public index does not list as it is gets copied to the public store, with every staged config the public store lacks and the data dictionary, then `index.json` there is rewritten. Public files carry their content type and a cache lifetime, five minutes for the index and daily files, which change when a date is rebuilt, and a year for configs, which never change under their SHA-256. A run copies a released layer even when no date is due, so the setting takes effect on the next nightly run.

## Building the basemap

The site's map draws on OpenStreetMap vector tiles the project hosts itself, cut to the region from one of Protomaps' daily builds. `scripts/build_basemap.py` builds them and runs apart from the project with `uv run`. It needs the [pmtiles](https://github.com/protomaps/go-pmtiles) tool on your `PATH`. Protomaps keeps each daily build for about a week, so pick a recent one from [maps.protomaps.com/builds](https://maps.protomaps.com/builds).

```bash
uv run scripts/build_basemap.py build 20261210 ../basemap-build
uv run --env-file .env scripts/build_basemap.py upload ../basemap-build
```

Keep the output folder outside the checkout, since the tiles run to several GB. `build` cuts the tiles up to zoom 13, which `--max-zoom` changes, and writes `basemap.json` beside them, naming the build, the region and the tiles' SHA-256. `upload` sends the tiles to `basemap/` in the public store, then the record, which tells the site which tiles are current. Each build has a file name of its own, so older ones stay in the store until you delete them. The tiles are an ODbL Produced Work of OpenStreetMap, credited as "Protomaps © OpenStreetMap contributors".

## Licence

The code is released under the MIT licence, in `LICENSE`. The published data is released under ODbL 1.0, attributed to adsb.lol contributors, as is every test fixture taken from the archive.
