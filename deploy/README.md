# Deploying the nightly run

These files run fetch, then extract, then ra, then publish every night on any Linux host with systemd, as an `atlas` user that can read the code but not change it. Nothing here depends on other software on the host. The project keeps its own batch lock, so its stages never overlap each other, and protects the host's other services with memory caps, the lowest CPU and disk priority, and by being the first process ended when memory runs out.

| File                          | What it does                                                                  |
| ----------------------------- | ----------------------------------------------------------------------------- |
| `install.sh`                  | Installs or updates everything below from the checkout. Run it as root        |
| `systemd/atlas-fetch.service` | Runs `atlas-fetch --nightly` once, and starts the extract service             |
| `systemd/atlas-fetch.timer`   | Starts the fetch service at 05:37 UTC, up to 30 minutes later at random, and at boot if the host was off at that time |
| `systemd/atlas-extract.service` | Runs `atlas-extract --nightly` once, after fetch has finished, whether fetch succeeded or not, and starts the ra service |
| `systemd/atlas-ra.service`    | Runs `atlas-ra --nightly` once, after extract has finished, whether extract succeeded or not, and starts the publish service |
| `systemd/atlas-publish.service` | Runs `atlas-publish --nightly` once, after ra has finished, whether ra succeeded or not |
| `rebuild.sh`                  | Rebuilds named dates with extract, then ra, then publish, or from ra or publish on. Run it as root |
| `systemd/atlas-rebuild-extract.service` | Runs `atlas-extract` once for the dates `rebuild.sh` names, and starts ra's rebuild |
| `systemd/atlas-rebuild-ra.service` | Runs `atlas-ra` once for those dates, after extract's rebuild has finished, whether it succeeded or not, and starts publish's rebuild |
| `systemd/atlas-rebuild-publish.service` | Runs `atlas-publish` once for those dates, after ra's rebuild has finished, whether it succeeded or not |

| Path                                | Holds                                                                    |
| ----------------------------------- | ------------------------------------------------------------------------ |
| `/opt/open-encounter-atlas`         | The checkout, which must be here. It belongs to you, and the `atlas` user only reads it |
| `/etc/open-encounter-atlas/fetch.env` | Fetch's settings, readable by root only                               |
| `/etc/open-encounter-atlas/extract.env` | Extract's settings, readable by root only                           |
| `/etc/open-encounter-atlas/ra.env`  | Ra's settings, readable by root only                                     |
| `/etc/open-encounter-atlas/publish.env` | Publish's settings, readable by root only                            |
| `/etc/open-encounter-atlas/rebuild.env` | Written by `rebuild.sh`. The dates of the rebuild it last started |
| `/etc/open-encounter-atlas/install.env` | Written by `install.sh`. The checkout's commit, named in every output beside the package version, and the scratch folder and lock below. It is read after each stage's own file, so these win |
| `/var/lib/open-encounter-atlas`     | The batch lock, kept by systemd for the `atlas` user                     |
| `/var/cache/open-encounter-atlas`   | Scratch files, kept by systemd for the `atlas` user                      |

## First install

Run these as your own user, with sudo where shown.

1. Install [uv](https://docs.astral.sh/uv/), and make sure root can run it. `install.sh` runs as root, and sudo does not look in your own `~/.local/bin`. If you installed uv for yourself, link it where root finds it.

   ```bash
   sudo ln -s "$(command -v uv)" /usr/local/bin/uv
   sudo uv --version
   ```

2. Clone the repository to `/opt/open-encounter-atlas`, in a folder that belongs to you, so you can update it with your own GitHub access.

   ```bash
   sudo install -d -o "$USER" -g "$USER" -m 755 /opt/open-encounter-atlas
   git clone git@github.com:seankim658/open-encounter-atlas.git /opt/open-encounter-atlas
   ```

3. Run `install.sh` once. It creates the `atlas` user, copies `.env.example` to `/etc/open-encounter-atlas/fetch.env`, `extract.env`, `ra.env` and `publish.env`, and stops.

   ```bash
   cd /opt/open-encounter-atlas
   sudo bash deploy/install.sh
   ```

4. Fill in each stage's settings with `sudoedit /etc/open-encounter-atlas/fetch.env`, `sudoedit /etc/open-encounter-atlas/extract.env`, `sudoedit /etc/open-encounter-atlas/ra.env` and `sudoedit /etc/open-encounter-atlas/publish.env`. Replace the example values rather than adding lines. The settings `install.env` provides are already commented out. Each stage reads only the settings it uses, so leave the others empty.

   Fetch's settings are below.

   | Setting                                      | Value on the hosted instance                                |
   | -------------------------------------------- | ----------------------------------------------------------- |
   | `ATLAS_STORAGE_URL`                          | `s3://` and the private bucket                              |
   | `ATLAS_PUBLIC_STORAGE_URL`                   | `s3://` and the public bucket                               |
   | `ATLAS_S3_ENDPOINT_URL`                      | The R2 account endpoint                                     |
   | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Keys of an R2 token for fetch alone, with Object Read & Write on the private bucket. If the token is limited to certain client IPs, include every address the host connects from |
   | `ATLAS_HEALTHCHECK_FETCH_URL`                | A check with a period of 1 day and a grace time of 6 hours  |
   | `ATLAS_HEALTHCHECK_FRESHNESS_URL`            | A check with a period of 1 day and a grace time of 12 hours |
   | `ATLAS_GITHUB_TOKEN`                         | Optional, since a nightly run needs about 20 requests       |

   Extract's settings are below. Extract streams each release from GitHub's public download links, so it needs no GitHub token.

   | Setting                                      | Value on the hosted instance                                |
   | -------------------------------------------- | ----------------------------------------------------------- |
   | `ATLAS_STORAGE_URL`, `ATLAS_PUBLIC_STORAGE_URL`, `ATLAS_S3_ENDPOINT_URL` | The same as fetch's                         |
   | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Keys of a second R2 token, for extract alone, with Object Read & Write on the private bucket and the same client IP filter as fetch's |
   | `ATLAS_HEALTHCHECK_EXTRACT_URL`              | A check with a period of 1 day and a grace time of 8 hours  |
   | `ATLAS_MEMORY_LIMIT_MB`                      | Empty, for DuckDB's default of 400                          |

   Ra's settings are below. Ra reads only the private bucket and needs nothing from GitHub.

   | Setting                                      | Value on the hosted instance                                |
   | -------------------------------------------- | ----------------------------------------------------------- |
   | `ATLAS_STORAGE_URL`, `ATLAS_PUBLIC_STORAGE_URL`, `ATLAS_S3_ENDPOINT_URL` | The same as fetch's                         |
   | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Keys of a third R2 token, for ra alone, with Object Read & Write on the private bucket and the same client IP filter as fetch's |
   | `ATLAS_HEALTHCHECK_RA_URL`                   | A check with a period of 1 day and a grace time of 9 hours  |
   | `ATLAS_MEMORY_LIMIT_MB`                      | Empty, for DuckDB's default of 400. The service caps the whole process at 256 MB, and a day stays far below DuckDB's limit |

   Publish's settings are below. Publish is the only stage that writes to the public bucket, so its token is the only one applied to it.

   | Setting                                      | Value on the hosted instance                                |
   | -------------------------------------------- | ----------------------------------------------------------- |
   | `ATLAS_STORAGE_URL`, `ATLAS_PUBLIC_STORAGE_URL`, `ATLAS_S3_ENDPOINT_URL` | The same as fetch's                         |
   | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Keys of a fourth R2 token, for publish alone, with Object Read & Write on both the private and the public bucket, and the same client IP filter as fetch's |
   | `ATLAS_HEALTHCHECK_PUBLISH_URL`              | A check with a period of 1 day and a grace time of 9 hours  |
   | `ATLAS_MEMORY_LIMIT_MB`                      | Empty, as for ra                                            |
   | `ATLAS_PUBLISH_RELEASED_LAYERS`              | Empty until a layer's replay review is recorded. See [Releasing a layer](#releasing-a-layer) |

5. Run `sudo bash deploy/install.sh` again. It installs the Python environment as root under the checkout, in `.venv` and `.python`, which git ignores. Then it writes `install.env` and starts the timer.
6. Try a run now rather than waiting for the night. Starting fetch also starts extract, which runs once fetch finishes, and extract starts ra, which runs once extract finishes.

   ```bash
   sudo systemctl start atlas-fetch.service
   sudo journalctl -u atlas-fetch.service -u atlas-extract.service -u atlas-ra.service -u atlas-publish.service --since today --no-pager -f
   ```

   Fetch's log ends with a line such as `fetch: 7 dates run, 0 failed`, and the private bucket holds a manifest at `sources/{date}.json` for each date. Extract then logs a line per date it builds, starting `extract 2026-12-09:`, and ends with a line such as `extract: 6 dates run, 0 failed`. Each built date has `raw/acas/{date}/`, `clips/{date}.parquet`, `aircraft/{date}.parquet` and `runs/extract/{date}.json` in the private bucket. A night builds at most 6 dates, newest first, and logs the dates it leaves for the next night. Ra then logs a line per date it builds, starting `ra 2026-12-09:`, with the events kept and left out and their advisory messages, and ends with a line such as `ra: 6 dates run, 0 failed`. Each built date has `ra_events/{date}.parquet`, `ra_messages/{date}.parquet` and `runs/ra/{date}.json` in the private bucket. Ra builds only dates extract has built, so a date extract left for a later night waits for it. Publish then logs a line per date it stages, starting `publish 2026-12-09:`, with the events, messages, clip rows, row groups and aircraft staged, then a line starting `publish index:`, and ends with a line such as `publish: 6 dates run, 0 failed`. Each staged date has `staging/ra/events/{date}.parquet`, `staging/ra/messages/{date}.parquet`, `staging/ra/clips/{date}.parquet`, `staging/ra/aircraft/{date}.parquet`, `publish/ra/{date}.json` and `runs/publish/{date}.json` in the private bucket, beside `staging/index.json` and the configs its files name in `staging/config/`. Until a layer is released, the public bucket is left untouched. Press Ctrl-C to stop following the log.

   If a log says `cannot start`, it names the setting or the storage error to fix, and that stage's check on Healthchecks.io is marked down. An `AccessDenied` from storage usually means the token is not applied to the private bucket, or its client IP filter leaves out the host's address. Extract also refuses to start with under 15 GB free for scratch files.

   To run extract alone, start its service. Each start builds the next 6 dates a nightly run would, so starting it again after it finishes works through a backlog sooner than the nights would. It starts ra too, as the nightly run does, and ra starts publish. To run ra and publish, start ra's service, and to run publish alone, start its own.

   ```bash
   sudo systemctl start atlas-extract.service
   sudo systemctl start atlas-ra.service
   sudo systemctl start atlas-publish.service
   ```

## Releasing a layer

Publish stages every date in the private bucket, and copies nothing to the public bucket until a layer is released. Release a layer once, after its replay review is recorded, by naming it in publish's settings.

```bash
sudoedit /etc/open-encounter-atlas/publish.env
```

```bash
ATLAS_PUBLISH_RELEASED_LAYERS=ra
```

The next run copies every staged date of that layer to the public bucket, then writes `index.json` there, and later nights copy each new or rebuilt date on their own. To release now rather than at night, start publish's service. It releases even when no date is due.

```bash
sudo systemctl start atlas-publish.service
```

## Updating

Bring the checkout up to date, then install again.

```bash
cd /opt/open-encounter-atlas
git pull
sudo bash deploy/install.sh
```

When an update adds a stage, `install.sh` writes that stage's settings file from `.env.example` and stops. Fill it in as step 4 describes, then run `install.sh` again.

`install.sh` refuses a checkout with uncommitted changes, since no commit would describe the code that runs. A checkout that root owns works the same way, with `sudo git pull` in place of `git pull`.

## Rebuilding dates

A stage counts a date as built when its completion record names the release the date's manifest names, whatever code built it. So an update that changes what a stage writes, or a change to the detection config, rebuilds no date on its own. Rebuild the dates it affects once the update is installed, naming each date or an inclusive range.

```bash
cd /opt/open-encounter-atlas
sudo bash deploy/rebuild.sh 2026-11-27..2026-12-12
```

```bash
sudo bash deploy/rebuild.sh 2026-11-29 2026-11-30 2026-12-06
```

An update that changes only what ra or publish writes leaves extract's files as they are, so the rebuild can start at that stage with `--from`. Extract's files must already be built for the dates. This skips extraction, which takes most of a rebuild's time.

```bash
sudo bash deploy/rebuild.sh --from ra 2026-11-27..2026-12-12
```

The rebuild runs in the background, as the `atlas` user with each stage's own settings and limits, so it carries on after you log out. Extract builds the dates first, at about 10 to 25 minutes each, then ra and publish, which take a few seconds each. A rebuild started `--from ra` or `--from publish` runs only that stage and the ones after it. Each stage runs whether the one before it succeeded or not, and builds only the dates the one before it has built. A rebuild takes the batch lock like any other run, so a nightly run that starts meanwhile waits for it, and `rebuild.sh` refuses to start while another rebuild is still running.

Follow it, and press Ctrl-C to stop following.

```bash
sudo journalctl -u 'atlas-rebuild-*' -f
```

It has finished when `systemctl status` shows none of the three units `activating`. Each stage's log then ends with a line such as `extract: 16 dates run, 0 failed`, followed by any date that failed and why. Publish also logs a line starting `publish index:` once it has rebuilt the staging index.

```bash
systemctl status atlas-rebuild-extract.service atlas-rebuild-ra.service atlas-rebuild-publish.service --no-pager
sudo journalctl -u 'atlas-rebuild-*' --since today --no-pager | grep -E "dates run|publish index|failed:"
```

A date that fails keeps its earlier files. Fix the cause, then rebuild that date alone. To stop a rebuild, stop all three units, then rebuild any date it had not finished.

```bash
sudo systemctl stop atlas-rebuild-extract.service atlas-rebuild-ra.service atlas-rebuild-publish.service
```
