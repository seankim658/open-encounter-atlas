# Open Encounter Atlas site

The static website at openencounteratlas.com, built with SvelteKit's static adapter. It reads every value it shows from the published files, at the data address `PUBLIC_DATA_URL` names when the site is built. The build fails without one, so copy `.env.example` to `.env` and set it, or set it in the build's environment.

## Hosting

The published files change every night without a rebuild, so every page renders in the browser, and the build writes one page, `index.html`, that loads the site and shows whichever page its address names. A host must answer every address it has no file for with `index.html`. Cloudflare Pages does so for any site without a top-level `404.html`. Other hosts need a rewrite rule, such as nginx's `try_files $uri /index.html`.

## Development

Install Node 22 or later and pnpm 10.33.4, the version `packageManager` in `package.json` names. With that version installed, pnpm runs as it is and never switches. Corepack, where Node includes it, can provide it too. Then install the site's dependencies from the lock file.

```bash
cd site
pnpm install --frozen-lockfile
pnpm dev
```

The lock file is written by that one pnpm version, so CI and every machine read it the same way. `pnpm-workspace.yaml` lets only `esbuild` run install scripts and installs no package version released less than a day ago.

`bash scripts/check.sh` from the repository root lints, type checks and tests the site with the pipeline, and checks the licences of the packages the site ships. `--packages site` checks the site alone.

## Replaying staging locally

Published files wait in staging until a layer is released, so they can be replayed first. Copy staging to a local folder with the storage settings the stages use, such as `ATLAS_STORAGE_URL`, set in your environment. From the repository root:

```bash
uv run python scripts/copy_staging.py
```

That writes `data/staging/`, or the folder you name, and rerunning it fetches only the files that changed. Then point the site at the copy in `site/.env`:

```bash
ATLAS_LOCAL_DATA=../data/staging
PUBLIC_DATA_URL=http://127.0.0.1:4174/
PUBLIC_BASEMAP_URL=https://data.openencounteratlas.com/basemap/
```

The basemap is never staged, so `PUBLIC_BASEMAP_URL` points the map at the live one. Leave it out and the map draws the tracks on plain ground.

`pnpm dev` and `pnpm preview` then serve the copy on port 4174, or the port `ATLAS_LOCAL_DATA_PORT` names, as the public bucket serves the published files, with byte ranges, ETags and cross-origin reads. The site reads it from another origin, as it reads the data domain, so a local replay follows the same rules as the live site.

## Reviewing replays before a release

Before a layer is first released, a maintainer replays a random sample of its events against staging and notes whether each looks plausible. Copy staging as above, then draw the sample from the repository root:

```bash
uv run python scripts/review_sample.py
```

It draws 50 advisory events spread over the staged dates, needing at least 14 dates with events, and writes a checklist to `data/review/ra-review-seed-1.csv`, which git ignores. Each row has the event's replay address on `pnpm dev`, and empty `plausible` and `notes` columns to fill in. `--seed` draws a different sample, `--site` names another address the site runs at, and `--output` names another file. It never replaces a checklist that already exists.
