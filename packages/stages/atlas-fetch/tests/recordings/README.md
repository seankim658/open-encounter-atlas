# Recorded GitHub responses

Real answers from GitHub's REST API, recorded with curl on 2026-12-06 against `adsblol/globe_history_2026`. Tests replay them instead of calling GitHub.

Each file holds the response's `status`, the headers fetch reads, and its JSON `body`. Release bodies keep only the release and asset fields worth seeing, and the address in `rate-limited.json` is replaced by the documentation address 192.0.2.1.

| File                             | Request                                                         |
| -------------------------------- | --------------------------------------------------------------- |
| `release-2026-11-29-prod-0.json` | The release tagged `v2026.11.29-planes-readsb-prod-0`           |
| `tag-not-found.json`             | A tag the repository does not hold                              |
| `rate-limited.json`              | A request after the 60 an hour allowed without a token          |
| `abuse-limited.json`             | A request after GitHub's secondary limit on rapid requests      |
