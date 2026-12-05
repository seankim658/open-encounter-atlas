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
