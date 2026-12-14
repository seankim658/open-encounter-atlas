# Open Encounter Atlas data dictionary

Open Encounter Atlas publishes daily files of TCAS resolution advisories seen in US airspace, built from adsb.lol's daily archive releases. This document describes every published file and column, and how each value is worked out.

Unofficial data built from adsb.lol's archive, not endorsed by adsb.lol or the FAA. It shows safety signals, not incidents.

The data is released under ODbL 1.0, attributed to adsb.lol contributors.

## What the data shows and does not show

An advisory event is a record that an aircraft's collision avoidance system told its crew to climb, descend or hold a vertical speed. It is a safety signal. It does not mean two aircraft came dangerously close, that anyone made a mistake, or that separation rules were broken. ADS-B data cannot show what clearance each aircraft held, so no file calls an event a near miss, an incident or a loss of separation.

Coverage follows adsb.lol's volunteer receivers. A quiet day in one place can mean few receivers there rather than few advisories. A date whose source release is missing or could not be used is listed in the index with no files, and must never be read as a day with no events.

Values the data cannot support are left empty (null) rather than guessed. Each column below says when it can be empty.

## Files

Every path is relative to the data domain, `https://data.openencounteratlas.com/`.

| Path                         | What it holds                                                     |
| ---------------------------- | ----------------------------------------------------------------- |
| `index.json`                 | Every published date and file, and every date without source data |
| `data-dictionary.md`         | This document                                                     |
| `config/{sha256}.toml`       | A detection config, named by the SHA-256 of its bytes             |
| `ra/events/{date}.parquet`   | One row per advisory event                                        |
| `ra/messages/{date}.parquet` | One row per advisory message of each event                        |
| `ra/clips/{date}.parquet`    | One row per track point of each aircraft around each event        |
| `ra/aircraft/{date}.parquet` | One row per aircraft in the clip file, with its database record   |

Dates are UTC dates in `YYYY-MM-DD` form. The Parquet files are compressed with zstd and can be read straight over HTTPS, for example with DuckDB.

```sql
SELECT * FROM 'https://data.openencounteratlas.com/ra/events/2026-11-29.parquet';
```

The index changes every night, and a date's files change only when the date is rebuilt. Check a file against the size and SHA-256 the index lists for it.

## Conventions

- **Times.** Every time is a UTC timestamp with microsecond precision.
- **Addresses.** An aircraft is named by its 24-bit ICAO address as six lowercase hex digits, such as `a71aa5`. readsb marks an address that is not an ICAO address with a leading `~`, as for some tracks FAA ground stations rebroadcast from radar (TIS-B).
- **Units.** Horizontal distances are in nautical miles, heights and vertical distances in feet, vertical rates in feet per minute, speeds in knots and directions in degrees from true north. A column's name ends in its unit where it has one.
- **Altitudes.** Barometric altitudes are pressure altitudes as the aircraft reported them. Geometric altitudes are GNSS heights.
- **Keys.** Event and encounter keys are built only from source fields, so they stay the same when a date is rebuilt.
- **Provenance.** Every row ends with the four columns below, naming what built it.

| Column              | Type   | Meaning                                                                                           |
| ------------------- | ------ | ------------------------------------------------------------------------------------------------- |
| `source_repository` | string | The adsb.lol GitHub repository the date's release came from, such as `adsblol/globe_history_2026` |
| `source_release`    | string | The release tag, such as `v2026.11.29-planes-readsb-prod-0`                                       |
| `config_sha256`     | string | The SHA-256 of the detection config that built the row, published at `config/{sha256}.toml`       |
| `pipeline_version`  | string | The version of the code that built the row, with the git commit after a `+` where known           |

## Detection configs

Every threshold, window and radius used to build the data comes from one detection config file. Each row names its config by `config_sha256`, and the exact file is published at `config/{sha256}.toml`, so the settings behind any value can be looked up. The methods below name the settings they use, as `[section] name`, rather than their current values.

## Index, `index.json`

The index lists dates in date order, then layer order. A date whose source status is `ok` and whose files are not yet built is left out until they are.

| Field             | Type      | Meaning                                       |
| ----------------- | --------- | --------------------------------------------- |
| `schema_version`  | integer   | The version of this index format, now 1       |
| `generated_at`    | timestamp | When the index was written                    |
| `licence`         | string    | The data's licence                            |
| `attribution`     | string    | The attribution the licence requires          |
| `notice`          | string    | The notice every use of the data should carry |
| `data_dictionary` | string    | The path of this document                     |
| `entries`         | list      | One entry per date and layer                  |

Each entry describes one layer's files for one date.

| Field               | Type   | Meaning                                                                                    |
| ------------------- | ------ | ------------------------------------------------------------------------------------------ |
| `date`              | date   | The UTC date                                                                               |
| `layer`             | string | The layer, `ra` for advisory events                                                        |
| `source_status`     | string | `ok` when a release was used, `missing` when none exists, `failed` when none could be used |
| `source_repository` | string | The repository of the release used, empty unless `ok`                                      |
| `source_release`    | string | The release tag used, empty unless `ok`                                                    |
| `config_sha256`     | string | The SHA-256 of the detection config the files were published with, empty unless `ok`       |
| `pipeline_version`  | string | The version of the code that published the files, empty unless `ok`                        |
| `files`             | list   | The date's files, none unless `ok`                                                         |

Each file is listed with what is needed to fetch and check it.

| Field          | Type    | Meaning                                                                                                                                                                                             |
| -------------- | ------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `kind`         | string  | `events`, `messages`, `clips` or `aircraft`                                                                                                                                                         |
| `path`         | string  | The file's path from the data domain                                                                                                                                                                |
| `rows`         | integer | The file's row count                                                                                                                                                                                |
| `bytes`        | integer | The file's size                                                                                                                                                                                     |
| `sha256`       | string  | The SHA-256 of the file's bytes                                                                                                                                                                     |
| `footer_bytes` | integer | How many bytes at the end of the file hold its Parquet footer, its metadata, the metadata's length and the closing `PAR1`, so fetching that many bytes from the end reads the footer in one request |

## Advisory events, `ra/events/{date}.parquet`

One row per advisory event, ordered by the event's first message, then address.

### How events are formed

An event is one aircraft's run of advisory messages. A new event starts when more than `[advisory] event_gap_seconds` pass between two of the aircraft's messages. A change of instruction or of threat within that time stays in the same event.

An event is left out when every message is "Clear of Conflict", when every message reports the aircraft on the ground, when the first message has no position, or when that position lies outside the region. The region is the contiguous 48 states and the District of Columbia, with the waters within 12 nautical miles of their coasts, read from the boundary file the config names under `[region]`.

### Threats and encounters

The threat is the aircraft the advisory names by its address. An event lists every threat its messages name. Many advisories name no threat, mostly because the intruder has no Mode S transponder. Such an event keeps an empty threat, and no threat is guessed from nearby aircraft.

Two events of two aircraft form one encounter when at least one reports the other as its threat and their messages overlap or come within `[ra] pair_window_seconds` of each other. An encounter holds at most two events. An event that could pair more than one way takes a pair whose events report each other first, then the pair closest in time, then the earliest.

### Closest approach

For each threat the event names, both aircraft's clipped tracks are interpolated linearly in latitude, longitude and barometric altitude at steps of `[ra] cpa_step_seconds`, from the later start of the two tracks to the earlier end. At each step the horizontal distance is the great-circle distance on a sphere of radius 3,440.065 nautical miles, the vertical distance is the difference in barometric altitude, and the slant distance combines the two, with 1 nautical mile as 1,852 metres. The step with the smallest slant distance is the closest approach.

The closest approach is left empty when, at that step, the track points either side of it in either aircraft's track are more than `[ra] cpa_max_gap_seconds` apart, since a straight line across a gap can put an aircraft where it never was. Points without a barometric altitude are not used, so they lengthen the gap around them. When the event names several threats, the closest approach is the one with the smallest slant distance among those not left empty.

A closest approach can fall at the first or last step where both aircraft have a position, as when one aircraft was not received before or after it, or when the clip ends while they are still closing. The aircraft may then have come closer where the data does not reach, so `cpa_at_data_edge` marks it, and its slant distance is only an upper bound.

### Vertical rates

Each event records its aircraft's barometric vertical rate at its first message and again `[ra] rate_offset_seconds` later. Each rate is taken from the clip point nearest that moment that has a barometric rate, and is left empty when no such point lies within `[ra] rate_tolerance_seconds`. The rates describe motion only. They do not show whether a crew followed an advisory.

### Columns

| Column                    | Type           | Meaning                                                                                                                                                                        |
| ------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `date`                    | date           | The UTC date of the release                                                                                                                                                    |
| `event_key`               | string         | The event's key, as `{date}:{address}:{UTC time of the first message}`, such as `2026-11-29:a71aa5:01:58:34.2`                                                                 |
| `encounter_key`           | string         | The encounter's key, as `{date}:{lower address}:{higher address}:{UTC time of the earlier event's first message}`, empty when the event pairs with none                        |
| `address`                 | string         | The address of the aircraft that received the advisory                                                                                                                         |
| `callsign`                | string         | The first callsign the event's messages give, empty when none gives one                                                                                                        |
| `aircraft_type`           | string         | The first ICAO type code the event's messages give, empty when none gives one                                                                                                  |
| `start_utc`               | timestamp, UTC | The time of the first message                                                                                                                                                  |
| `end_utc`                 | timestamp, UTC | The time of the last message                                                                                                                                                   |
| `advisories`              | list of string | Each distinct advisory text, in the order first seen                                                                                                                           |
| `threat_addresses`        | list of string | The address of every threat the messages name, empty when none is named                                                                                                        |
| `threat_method`           | string         | `reported` when the messages name a threat, empty when they name none                                                                                                          |
| `lat`                     | double         | The aircraft's latitude at the first message                                                                                                                                   |
| `lon`                     | double         | The aircraft's longitude at the first message                                                                                                                                  |
| `altitude_ft`             | int32          | The aircraft's barometric altitude at the first message, empty on the ground or when not reported                                                                              |
| `cpa_threat_address`      | string         | The threat the closest approach is measured against, empty when there is no closest approach                                                                                   |
| `cpa_utc`                 | timestamp, UTC | The time of the closest approach                                                                                                                                               |
| `cpa_horizontal_nm`       | double         | The horizontal distance at the closest approach                                                                                                                                |
| `cpa_vertical_ft`         | int32          | The vertical distance at the closest approach, rounded to the nearest foot                                                                                                     |
| `cpa_slant_ft`            | int32          | The slant distance at the closest approach, rounded to the nearest foot                                                                                                        |
| `cpa_method`              | string         | `interpolated` when there is a closest approach, empty when there is none                                                                                                      |
| `cpa_max_gap_s`           | int32          | The longest time between the track points either side of the closest approach in either track, rounded up to a whole second, so a gap never reads as inside a limit it is over |
| `cpa_at_data_edge`        | boolean        | Whether the closest approach is at the first or last step where both aircraft have a position, so the aircraft may have come closer outside the data. Empty when there is no closest approach |
| `vertical_rate_start_fpm` | int32          | The aircraft's barometric vertical rate at the first message, empty when no point was close enough                                                                             |
| `vertical_rate_later_fpm` | int32          | The aircraft's barometric vertical rate `[ra] rate_offset_seconds` after the first message, empty when no point was close enough                                               |
| `source_repository`       | string         | See provenance                                                                                                                                                                 |
| `source_release`          | string         | See provenance                                                                                                                                                                 |
| `config_sha256`           | string         | See provenance                                                                                                                                                                 |
| `pipeline_version`        | string         | See provenance                                                                                                                                                                 |

Every closest-approach column is empty when `cpa_method` is empty.

## Advisory messages, `ra/messages/{date}.parquet`

One row per advisory message of each event in the event file, in the event file's order, each event's messages in time order. Every message belongs to an event in the event file, and every event has at least one message. Join the two files by `event_key`.

| Column                 | Type           | Meaning                                                                                                                                  |
| ---------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `date`                 | date           | The UTC date of the release                                                                                                              |
| `event_key`            | string         | The key of the event the message belongs to                                                                                              |
| `address`              | string         | The address of the aircraft that received the advisory                                                                                   |
| `time_utc`             | timestamp, UTC | The time of the message                                                                                                                  |
| `advisory`             | string         | The advisory text, such as `Climb` or `Clear of Conflict`                                                                                |
| `advisory_complement`  | string         | The advisory complement, a limit coordinated with a threat that also carries TCAS, such as `Do not pass below`, empty when there is none |
| `threat_identity_type` | string         | How the message identifies the threat, `01` by address, `10` by range, bearing and altitude, `00` not at all                             |
| `threat_address`       | string         | The threat's address, empty when the message names no threat by address                                                                  |
| `lat`                  | double         | The aircraft's latitude as the message reported it, empty when not reported                                                              |
| `lon`                  | double         | The aircraft's longitude as the message reported it, empty when not reported                                                             |
| `altitude_ft`          | int32          | The aircraft's barometric altitude as the message reported it, empty on the ground or when not reported                                  |
| `on_ground`            | boolean        | Whether the message reports the aircraft on the ground                                                                                   |
| `source_repository`    | string         | See provenance                                                                                                                           |
| `source_release`       | string         | See provenance                                                                                                                           |
| `config_sha256`        | string         | See provenance                                                                                                                           |
| `pipeline_version`     | string         | See provenance                                                                                                                           |

## Advisory clips, `ra/clips/{date}.parquet`

The track points of each aircraft around each event in the event file, as readsb reported them.

### Which points are clipped

Each event clips its own aircraft and every threat it names, from `[advisory] clip_seconds` before its first message to the same time after its last. An event that names no threat also clips every aircraft within `[advisory] nearby_nm` horizontally and `[advisory] nearby_ft` vertically of its aircraft at its first message, when that message gives a position and altitude, so the traffic around it is kept.

Each release covers one UTC day, so clips are cut at UTC midnight. An event near 00:00 UTC has a shorter clip on that side, and the rest of it is not in the next date's file.

### Layout

A point that serves several events appears once for each of them, with that event's key, so filtering on one `event_key` finds every point of that event. Rows are sorted by `event_key`, then `address`, then `time_utc`, and written in row groups of at most `[publish] clip_row_group_rows` rows. Each row group records the smallest and largest `event_key` it holds, so a reader can fetch the file's footer and then only the row groups that hold the event it wants.

### Columns

| Column                    | Type           | Meaning                                                                                                                                                                                                                                                                                                                         |
| ------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `date`                    | date           | The UTC date of the release                                                                                                                                                                                                                                                                                                     |
| `address`                 | string         | The address of the aircraft the point belongs to                                                                                                                                                                                                                                                                                |
| `event_key`               | string         | The key of the event the point is clipped for                                                                                                                                                                                                                                                                                   |
| `time_utc`                | timestamp, UTC | The time of the point                                                                                                                                                                                                                                                                                                           |
| `lat`                     | double         | Latitude                                                                                                                                                                                                                                                                                                                        |
| `lon`                     | double         | Longitude                                                                                                                                                                                                                                                                                                                       |
| `baro_altitude_ft`        | int32          | Barometric altitude, empty on the ground or when readsb reports a geometric altitude in its place                                                                                                                                                                                                                               |
| `on_ground`               | boolean        | Whether readsb reports the aircraft on the ground                                                                                                                                                                                                                                                                               |
| `geom_altitude_ft`        | int32          | Geometric altitude, empty when not reported                                                                                                                                                                                                                                                                                     |
| `ground_speed_kt`         | double         | Ground speed, empty when not reported                                                                                                                                                                                                                                                                                           |
| `track_deg`               | double         | Track over the ground, empty when not reported                                                                                                                                                                                                                                                                                  |
| `baro_rate_fpm`           | int32          | Barometric vertical rate, empty when not reported or when readsb reports a geometric rate in its place                                                                                                                                                                                                                          |
| `position_source`         | string         | Where readsb got the position, such as `adsb_icao`, `mlat` or `tisb_icao`, empty when not reported                                                                                                                                                                                                                              |
| `squawk`                  | string         | The Mode A code the transponder reported, as four octal digits such as `2155`                                                                                                                                                                                                                                                   |
| `emergency`               | string         | The emergency status the aircraft reported, such as `none`, `general`, `lifeguard`, `minfuel`, `nordo`, `unlawful` or `downed`                                                                                                                                                                                                  |
| `category`                | string         | The ADS-B emitter category the aircraft reported, such as `A3` for a large aircraft                                                                                                                                                                                                                                             |
| `selected_altitude_ft`    | int32          | The altitude selected on the autopilot's Mode Control Panel or Flight Control Unit                                                                                                                                                                                                                                              |
| `selected_heading_deg`    | double         | The heading selected on the autopilot, which ADS-B does not mark as true or magnetic, though most aircraft report it magnetic                                                                                                                                                                                                   |
| `altimeter_setting_hpa`   | double         | The altimeter setting the crew selected, in hectopascals                                                                                                                                                                                                                                                                        |
| `autopilot_modes`         | list of string | The automation modes reported engaged, from `autopilot`, `vnav`, `althold`, `approach`, `lnav` and `tcas`, an empty list when none is engaged                                                                                                                                                                                   |
| `position_accuracy_nac_p` | int32          | The Navigation Accuracy Category for position, as reported, from 0 to 15. Codes 1 to 11 bound the position error, more tightly the higher the code, and 0 means the error can be 10 nautical miles or more, or is unknown. Codes 12 to 15 are reserved in the ADS-B standards and bound nothing, though some aircraft send them |
| `source_repository`       | string         | See provenance                                                                                                                                                                                                                                                                                                                  |
| `source_release`          | string         | See provenance                                                                                                                                                                                                                                                                                                                  |
| `config_sha256`           | string         | See provenance                                                                                                                                                                                                                                                                                                                  |
| `pipeline_version`        | string         | See provenance                                                                                                                                                                                                                                                                                                                  |

### Reported state

The columns from `squawk` to `position_accuracy_nac_p` hold values readsb reports only on some track points, and only where the aircraft's equipment sends them. Each is empty on a point that does not report it. A value is never copied from an earlier point, so to know a value at a moment, take the latest point at or before it that reports one, and note how long before the moment that point is.

A replay should not draw a straight line across two points more than `[ra] cpa_max_gap_seconds` apart, or across a point with no barometric altitude, since the aircraft may never have been on that line.

## Aircraft, `ra/aircraft/{date}.parquet`

What adsb.lol's aircraft database says of each aircraft in the date's clip file, as the date's release gives it. There is one row for every aircraft with points in the clip file, and no other row, so the file joins to the clips by `address`. The project publishes the same facts adsb.lol publishes, including the owner or operator, which can be a private person's name, and aircraft the database flags as LADD or PIA.

A value is empty where the database has none, as for most addresses that are not ICAO addresses. The database can lag behind a sale or re-registration, so a record shows what adsb.lol held on that date.

### Columns

| Column              | Type           | Meaning                                                                                                                                                                                                                                |
| ------------------- | -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `date`              | date           | The UTC date of the release                                                                                                                                                                                                            |
| `address`           | string         | The address of the aircraft                                                                                                                                                                                                            |
| `registration`      | string         | The registration, such as `N557NN`, empty when the database has none                                                                                                                                                                   |
| `aircraft_type`     | string         | The ICAO type code, such as `CRJ9`, empty when the database has none                                                                                                                                                                   |
| `type_description`  | string         | The maker and model, such as `BOMBARDIER Regional Jet CRJ-900`, empty when the database has none                                                                                                                                       |
| `owner_operator`    | string         | The owner or operator, empty when the database has none                                                                                                                                                                                |
| `year_built`        | int32          | The year the airframe was built, empty when the database has none                                                                                                                                                                      |
| `database_flags`    | list of string | Each flag the database sets, from `military`, `interesting`, `pia` (a Privacy ICAO Address) and `ladd` (on the FAA's Limiting Aircraft Data Displayed list). An empty list when it sets none, and null when the release gives no flags |
| `source_repository` | string         | See provenance                                                                                                                                                                                                                         |
| `source_release`    | string         | See provenance                                                                                                                                                                                                                         |
| `config_sha256`     | string         | See provenance                                                                                                                                                                                                                         |
| `pipeline_version`  | string         | See provenance                                                                                                                                                                                                                         |

## Licence and attribution

The data is a database released under the Open Database License (ODbL) 1.0. Credit adsb.lol contributors wherever it is used, and carry the notice above. The code that builds it is released under the MIT licence.
