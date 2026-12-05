# Open Encounter Atlas

An open dataset of TCAS resolution advisories and computed close approaches in US airspace, built from [adsb.lol](https://adsb.lol)'s daily archive releases.

The pipeline is a uv workspace with one package per stage, in `packages/stages/`, and the code the stages share, in `packages/shared/`.

## Development

Install [uv](https://docs.astral.sh/uv/), then set up the environment with every workspace package.

```bash
uv sync --all-packages
```
