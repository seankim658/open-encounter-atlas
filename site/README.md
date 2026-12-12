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
