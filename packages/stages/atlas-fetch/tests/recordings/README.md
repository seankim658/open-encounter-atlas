# Recorded GitHub responses

Real answers from GitHub's REST API, recorded with curl on 2026-12-06 against adsb.lol's yearly `globe_history` repositories. Tests replay them instead of calling GitHub.

Each file holds the response's `status`, the headers fetch reads, and its JSON `body`. Release bodies keep only the release and asset fields worth seeing, and the address in `rate-limited.json` is replaced by the documentation address 192.0.2.1.

| File                             | Request                                                         |
| -------------------------------- | --------------------------------------------------------------- |
| `release-2026-11-29-prod-0.json` | The release tagged `v2026.11.29-planes-readsb-prod-0`           |
| `release-2026-11-29-staging-0.json` | The smaller staging-0 release of the same date               |
| `release-2026-06-06-prod-0.json` | The prod-0 release of 2026-06-06                                 |
| `release-2026-06-06-staging-0.json` | A release holding both a whole `.tar` and split parts        |
| `release-2025-12-20-prod-0-in-2025.json` | One tag in `globe_history_2025`                          |
| `release-2025-12-20-prod-0-in-2026.json` | The same tag in `globe_history_2026`, with other digests |
| `tag-not-found.json`             | A tag the repository does not hold                              |
| `rate-limited.json`              | A request after the 60 an hour allowed without a token          |
| `abuse-limited.json`             | A request after GitHub's secondary limit on rapid requests      |

Two more files cover a whole year rather than one request.

| File                          | What it holds                                                                    |
| ----------------------------- | -------------------------------------------------------------------------------- |
| `releases-2026-listing.json`  | The 1,000 newest releases of `globe_history_2026`, as tag and each file's name suffix, size and state. GitHub lists no more than 1,000 |
| `preferred-releases-2026.txt` | The tag of each date's largest release of any instance, from the repository's `PREFERRED_RELEASES.txt` |
