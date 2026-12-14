# Published files for the site's tests

`published/` holds the public files of 2026-11-29 as the pipeline publishes them, laid out as they are under the data domain. `scripts/build_site_fixtures.py` builds them by running extraction on a small release of the repository's recorded advisory messages and the Charlotte encounter's two real trace files, then the advisory stage and publish, with fixed provenance and run times. Every column holds what the pipeline would write for those aircraft, including the reported state only the CRJ-900's equipment sends, such as its selected altitude.

`row-groups/` holds one clip file in several row groups, so tests can check that a reader fetches only the row groups an event's rows are in. Publish's own clip writer writes it at the smallest row group size publish allows, from the extracted Charlotte points copied under several event keys, so some events' rows run from one row group into the next. It has no index or events file of its own, and shares the provenance of `published/`.

A Python test fails when these files differ from a fresh build, so rebuild them after any change to the published files.

```bash
uv run python scripts/build_site_fixtures.py
```

## Licence

This data is from adsb.lol, made available under the Open Database License (ODbL) 1.0. Attribution: adsb.lol contributors.
