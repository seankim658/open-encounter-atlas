# Open Encounter Atlas

An open dataset of TCAS resolution advisories in US airspace, built from [adsb.lol](https://adsb.lol)'s daily archive.

- **Site:** [openencounteratlas.com](https://openencounteratlas.com), to browse dates and replay events.
- **Data:** [data.openencounteratlas.com](https://data.openencounteratlas.com/index.json), one set of Parquet files per day.
- **Data dictionary:** [data-dictionary.md](https://data.openencounteratlas.com/data-dictionary.md), every file and column.

The data shows safety signals. It does not show incidents, and nothing here judges a crew.

## Using the data

Each day has four files under `ra/`: events, messages, track clips and aircraft. [`index.json`](https://data.openencounteratlas.com/index.json) lists every date and file. DuckDB reads the files straight over HTTPS.

```sql
SELECT event_key, callsign, advisories, cpa_slant_ft
FROM 'https://data.openencounteratlas.com/ra/events/2026-12-16.parquet';
```

The site's [Downloads page](https://openencounteratlas.com/downloads) has more examples.

## How it works

A nightly run takes each day through four stages. Each stage reads the files the last one wrote.

| Stage           | What it does                                                      |
| --------------- | ----------------------------------------------------------------- |
| `atlas-fetch`   | Picks the adsb.lol release for each date                          |
| `atlas-extract` | Streams the release and keeps advisory messages and nearby tracks |
| `atlas-ra`      | Groups messages into events and measures each closest approach    |
| `atlas-publish` | Writes the daily files to staging, then to the public bucket      |

Every threshold lives in `config/detection.toml`. Every output row records the SHA-256 of the config that built it.

## Running it yourself

You need [uv](https://docs.astral.sh/uv/). The default settings keep everything in `data/` on your machine.

```bash
uv sync --all-packages
cp .env.example .env
uv run --env-file .env atlas-fetch 2026-11-29
uv run --env-file .env atlas-extract 2026-11-29
uv run --env-file .env atlas-ra 2026-11-29
uv run --env-file .env atlas-publish 2026-11-29
```

Each command takes dates or ranges such as `2026-12-01..2026-12-05`, or `--nightly`. Extraction downloads about 3 GB per date. `--help` on any command lists its options.

Run every check before sending a change.

```bash
bash scripts/check.sh
```

## Repository

| Path               | What it holds                                                      |
| ------------------ | ------------------------------------------------------------------ |
| `packages/stages/` | One package per stage                                              |
| `packages/shared/` | Code the stages share                                              |
| `config/`          | The detection config and the region boundary                       |
| `site/`            | The website ([site/README.md](site/README.md))                     |
| `deploy/`          | The nightly run on a server ([deploy/README.md](deploy/README.md)) |
| `scripts/`         | Checks, one-off builds and the site deploy                         |

## Questions

Open an issue on [GitHub](https://github.com/seankim658/open-encounter-atlas/issues).

## Licence

The code is MIT, in `LICENSE`. The data is ODbL 1.0, credited to adsb.lol contributors. Test fixtures taken from the archive are ODbL too.
