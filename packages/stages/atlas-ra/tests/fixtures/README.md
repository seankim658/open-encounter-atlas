# Recorded clip points

`charlotte_clips.json` holds the clip points of the 2026-11-29 Charlotte encounter between `a71aa5` (CRJ-900) and `a8c6e8` (ERJ-145), from the release tagged `v2026.11.29-planes-readsb-prod-0` in `adsblol/globe_history_2026`. They are the points extraction keeps from the two aircraft's real trace files around the two events their real advisory messages form, with 300 seconds either side.

Each row is `[address, event keys, UNIX time, latitude, longitude, barometric altitude in feet, barometric vertical rate in feet per minute]`, the clip file columns the advisory stage reads. A null altitude marks a point readsb gave a geometric altitude for, or one on the ground. A null rate marks a point with a geometric rate or none.

## Licence

This data is from adsb.lol, made available under the Open Database License (ODbL) 1.0. Attribution: adsb.lol contributors.
