# Open Encounter Atlas site

The static website at openencounteratlas.com, built with SvelteKit's static adapter. It reads every value it shows from the published files, at the data address `PUBLIC_DATA_URL` names when the site is built.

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
```

`pnpm dev` and `pnpm preview` then serve the copy on port 4174, or the port `ATLAS_LOCAL_DATA_PORT` names, as the public bucket serves the published files, with byte ranges, ETags and cross-origin reads. The site reads it from another origin, as it reads the data domain, so a local replay follows the same rules as the live site.
