# Deploying the nightly run

These files run fetch, extract, ra and publish every night on a Linux host with systemd. The stages run as an `atlas` user that can read the code but not change it. They run at the lowest CPU and disk priority, under memory caps.

A timer starts fetch at 05:37 UTC, plus up to 30 minutes at random. Each stage starts the next one when it finishes.

## First install

1. Install [uv](https://docs.astral.sh/uv/) where root can run it.

   ```bash
   sudo ln -s "$(command -v uv)" /usr/local/bin/uv
   ```

2. Clone the repository to `/opt/open-encounter-atlas`, owned by you.

   ```bash
   sudo install -d -o "$USER" -g "$USER" -m 755 /opt/open-encounter-atlas
   git clone git@github.com:seankim658/open-encounter-atlas.git /opt/open-encounter-atlas
   ```

3. Run the installer. The first run creates the `atlas` user and writes one settings file per stage to `/etc/open-encounter-atlas/`. Then it stops.

   ```bash
   cd /opt/open-encounter-atlas
   sudo bash deploy/install.sh
   ```

4. Fill in each stage's file with `sudoedit`. Every stage needs the storage settings. Each stage gets its own R2 token and its own Healthchecks.io check.

   | File          | R2 token access                | Check setting                   | Grace |
   | ------------- | ------------------------------ | ------------------------------- | ----- |
   | `fetch.env`   | Read and write, private bucket | `ATLAS_HEALTHCHECK_FETCH_URL`   | 6 h   |
   | `extract.env` | Read and write, private bucket | `ATLAS_HEALTHCHECK_EXTRACT_URL` | 8 h   |
   | `ra.env`      | Read and write, private bucket | `ATLAS_HEALTHCHECK_RA_URL`      | 9 h   |
   | `publish.env` | Read and write, both buckets   | `ATLAS_HEALTHCHECK_PUBLISH_URL` | 9 h   |

   Every check has a period of 1 day. Fetch also pings `ATLAS_HEALTHCHECK_FRESHNESS_URL`, with a grace of 12 hours. A token with a client IP filter must include the host's addresses. Leave `ATLAS_PUBLISH_RELEASED_LAYERS` empty until a layer's replay review is done.

5. Run the installer again. It installs the Python environment and starts the timer.

   ```bash
   sudo bash deploy/install.sh
   ```

6. Try a run now.

   ```bash
   sudo systemctl start atlas-fetch.service
   sudo journalctl -u 'atlas-*' --since today --no-pager -f
   ```

   Each stage ends with a line such as `extract: 6 dates run, 0 failed`. A night builds at most 6 dates, newest first.

## When a run fails

- **`cannot start`:** the log names the setting or storage error.
- **`AccessDenied`:** the token is not applied to the bucket, or its IP filter leaves out the host.
- **Extract won't start:** it needs 15 GB of free disk.

## Running a stage now

Starting a stage also starts every stage after it.

```bash
sudo systemctl start atlas-extract.service
```

## Releasing a layer

Publish writes to staging until a layer is released. After the layer's replay review, add it to `publish.env` and start publish.

```bash
sudoedit /etc/open-encounter-atlas/publish.env   # ATLAS_PUBLISH_RELEASED_LAYERS=ra
sudo systemctl start atlas-publish.service
```

From then on, each night copies new and rebuilt dates to the public bucket.

## Updating

```bash
cd /opt/open-encounter-atlas
git pull --ff-only
sudo bash deploy/install.sh
```

If an update adds a stage, the installer writes its settings file and stops. Fill it in, then run the installer again.

## Rebuilding dates

New code or a new detection config doesn't rebuild old dates by itself. Rebuild the dates it affects:

```bash
sudo bash deploy/rebuild.sh 2026-11-27..2026-12-12
sudo bash deploy/rebuild.sh --from ra 2026-11-29 2026-12-06
```

`--from ra` or `--from publish` skips extraction, which takes most of the time. Use it when only ra or publish output changed. The rebuild runs in the background under the same lock as the nightly run.

```bash
sudo journalctl -u 'atlas-rebuild-*' -f
```

A date that fails keeps its earlier files.
