# Open Encounter Atlas site

The website at [openencounteratlas.com](https://openencounteratlas.com), a static SvelteKit build that reads the published files in the browser.

## Running it

You need Node 22 or later and pnpm 10.33.4.

```bash
cd site
cp .env.example .env
pnpm install --frozen-lockfile
pnpm dev
```

`.env.example` also explains how to replay a local copy of staging.

## Deploying

From the repository root, on `main`, with everything committed:

```bash
bash scripts/deploy_site.sh --dry-run
bash scripts/deploy_site.sh
```

The script builds `main` in a fresh copy, runs the checks and uploads with wrangler. A failure uploads nothing.
