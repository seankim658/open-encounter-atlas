"""Where a date's advisory files are kept, unchanged from its release.

Extraction stores them and the advisory stage reads them, so both take the
storage key from here.
"""

from __future__ import annotations

import datetime as dt

ADVISORY_FILE_NAME = "acas.json.gz"
"""The file holding one advisory message per line, which events are grouped from."""


def raw_advisory_key(date: dt.date, name: str) -> str:
    return f"raw/acas/{date.isoformat()}/{name}"
