# Deploying the nightly run

These files run fetch every night on any Linux host with systemd, as an `atlas` user that can read the code but not change it. Nothing here depends on other software on the host. The project keeps its own batch lock, so its stages never overlap each other, and protects the host's other services with memory caps, the lowest CPU and disk priority, and by being the first process ended when memory runs out.

| File                          | What it does                                                                  |
| ----------------------------- | ----------------------------------------------------------------------------- |
| `install.sh`                  | Installs or updates everything below from the checkout. Run it as root        |
| `systemd/atlas-fetch.service` | Runs `atlas-fetch --nightly` once                                             |
| `systemd/atlas-fetch.timer`   | Starts the service at 05:37 UTC, up to 30 minutes later at random, and at boot if the host was off at that time |

| Path                                | Holds                                                                    |
| ----------------------------------- | ------------------------------------------------------------------------ |
| `/opt/open-encounter-atlas`         | The checkout, which must be here                                         |
| `/etc/open-encounter-atlas/fetch.env` | Fetch's settings, readable by root only                               |
| `/etc/open-encounter-atlas/install.env` | Written by `install.sh`. The checkout's commit, named in every output beside the package version, and the scratch folder and lock below. It is read after `fetch.env`, so these win |
| `/var/lib/open-encounter-atlas`     | The batch lock, kept by systemd for the `atlas` user                     |
| `/var/cache/open-encounter-atlas`   | Scratch files, kept by systemd for the `atlas` user                      |

## First install

1. Install [uv](https://docs.astral.sh/uv/) where root can run it, such as `/usr/local/bin/uv`.
2. Clone the repository to `/opt/open-encounter-atlas` as root.
3. Run `sudo bash /opt/open-encounter-atlas/deploy/install.sh`. On the first run it creates the `atlas` user, copies `.env.example` to `/etc/open-encounter-atlas/fetch.env` and stops.
4. Fill in `fetch.env`. The settings `install.env` provides are already commented out.

   | Setting                                      | Value on the hosted instance                                |
   | -------------------------------------------- | ----------------------------------------------------------- |
   | `ATLAS_STORAGE_URL`                          | `s3://` and the private bucket                              |
   | `ATLAS_PUBLIC_STORAGE_URL`                   | `s3://` and the public bucket                               |
   | `ATLAS_S3_ENDPOINT_URL`                      | The R2 account endpoint                                     |
   | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Keys of an R2 token for fetch alone, with Object Read & Write on the private bucket |
   | `ATLAS_HEALTHCHECK_FETCH_URL`                | A check with a period of 1 day and a grace time of 6 hours  |
   | `ATLAS_HEALTHCHECK_FRESHNESS_URL`            | A check with a period of 1 day and a grace time of 12 hours |
   | `ATLAS_GITHUB_TOKEN`                         | Optional, since a nightly run needs about 20 requests       |

5. Run `install.sh` again. It installs the Python environment, writes `install.env`, and starts the timer.
6. Try a run now rather than waiting for the night.

   ```bash
   sudo systemctl start atlas-fetch.service
   journalctl -u atlas-fetch.service --since today
   ```

## Updating

Bring the checkout up to date, then install again.

```bash
cd /opt/open-encounter-atlas
sudo git pull
sudo bash deploy/install.sh
```

`install.sh` refuses a checkout with uncommitted changes, since no commit would describe the code that runs.
