from __future__ import annotations

import gzip
import json
from typing import Any

import pytest

from atlas_advisory.messages import AdvisoryFormatError, parse_advisory_file

SOURCE = "acas/acas.json.gz"


def line(**changes: Any) -> dict[str, Any]:
    """Return a message shaped like readsb's, trimmed to a few of its many fields."""
    advisory = {
        "utc": "2026-11-29 01:58:34.2",
        "unix_timestamp": 1795918714.27,
        "df_type": 17,
        "ARA": "1000010",
        "advisory_complement": "",
        "advisory": "Climb; Crossing Climb",
        "TTI": "01",
        "threat_id_hex": "a8c6e8",
    }
    message = {
        "hex": "a71aa5",
        "type": "adsb_icao",
        "flight": "JIA5599 ",
        "t": "CRJ9",
        "alt_baro": 6600,
        "baro_rate": -880,
        "lat": 35.519404,
        "lon": -80.994425,
        "rssi": -20.1,
        "acas_ra": advisory | changes.pop("acas_ra", {}),
    }
    return message | changes


def gz(*messages: dict[str, Any]) -> bytes:
    return gzip.compress(b"".join(json.dumps(message).encode() + b"\n" for message in messages))


def refused(raw: bytes) -> str:
    with pytest.raises(AdvisoryFormatError) as raised:
        parse_advisory_file(raw, SOURCE)
    return str(raised.value)


def test_message_keeps_the_fields_later_steps_use() -> None:
    [message] = parse_advisory_file(gz(line()), SOURCE)
    assert message.address == "a71aa5"
    assert message.time == 1795918714.27
    assert message.utc_time == "01:58:34.2"
    assert message.advisory == "Climb; Crossing Climb"
    assert message.threat == "a8c6e8"
    assert message.threat_identity == "01"
    assert message.callsign == "JIA5599"
    assert message.aircraft_type == "CRJ9"
    assert (message.lat, message.lon, message.altitude_ft) == (35.519404, -80.994425, 6600)
    assert message.baro_rate == -880
    assert not message.on_ground


def test_message_on_the_ground_has_no_altitude() -> None:
    [message] = parse_advisory_file(gz(line(alt_baro="ground")), SOURCE)
    assert message.on_ground
    assert message.altitude_ft is None


def test_absent_fields_read_as_none() -> None:
    bare = line()
    for field in ("flight", "t", "alt_baro", "baro_rate", "lat", "lon"):
        del bare[field]
    del bare["acas_ra"]["threat_id_hex"]
    [message] = parse_advisory_file(gz(bare), SOURCE)
    assert message.callsign is message.aircraft_type is message.threat is None
    assert message.lat is message.lon is message.altitude_ft is message.baro_rate is None
    assert not message.on_ground


def test_padding_around_callsign_and_advisory_is_dropped() -> None:
    raw = gz(line(flight=" DINAMO ", acas_ra={"advisory": " Correct upwards; Crossing"}))
    [message] = parse_advisory_file(raw, SOURCE)
    assert message.callsign == "DINAMO"
    assert message.advisory == "Correct upwards; Crossing"


def test_blank_callsign_reads_as_none() -> None:
    [message] = parse_advisory_file(gz(line(flight="        ")), SOURCE)
    assert message.callsign is None


def test_tis_b_address_is_read() -> None:
    [message] = parse_advisory_file(gz(line(hex="~2a0c41", type="tisb_other")), SOURCE)
    assert message.address == "~2a0c41"


def test_blank_lines_are_skipped() -> None:
    raw = gzip.compress(json.dumps(line()).encode() + b"\n\n" + json.dumps(line()).encode())
    assert len(parse_advisory_file(raw, SOURCE)) == 2


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"hex": "A71AA5"}, "hex"),
        ({"lat": 91.0}, "lat"),
        ({"alt_baro": "air"}, "alt_baro"),
        ({"acas_ra": {"TTI": "2"}}, "acas_ra.TTI"),
        ({"acas_ra": {"threat_id_hex": "~a8c6e8"}}, "acas_ra.threat_id_hex"),
        ({"acas_ra": {"utc": "2026-11-29T01:58:34Z"}}, "acas_ra.utc"),
    ],
)
def test_bad_field_names_the_line_and_field(change: dict[str, Any], field: str) -> None:
    message = refused(gz(line(), line(**change)))
    assert message.startswith(f"{SOURCE} line 2: {field}")


def test_missing_advisory_names_the_field() -> None:
    bare = line()
    del bare["acas_ra"]
    assert f"{SOURCE} line 1: acas_ra: Field required" in refused(gz(bare))


def test_line_that_is_not_json_names_the_line() -> None:
    assert refused(gzip.compress(b"{not json\n")).startswith(f"{SOURCE} line 1: (document):")


def test_file_that_is_not_gzip_is_refused() -> None:
    assert refused(b"plain text").startswith(f"{SOURCE} is not a gzip file")
