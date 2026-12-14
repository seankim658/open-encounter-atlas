"""Measure a Parquet file's footer, the part a reader fetches first.

A Parquet file ends with its metadata, the metadata's length as a
four-byte little-endian number, and the four bytes PAR1. A reader that
knows the footer's length can fetch all of it, and nothing else, in one
range request.
"""

from __future__ import annotations

MAGIC = b"PAR1"
TAIL_BYTES = 8
"""The metadata's length field and the closing magic."""


class ParquetFooterError(Exception):
    """Bytes do not end the way a Parquet file must."""


def footer_bytes(data: bytes) -> int:
    """Return how many bytes at the end of DATA, a whole Parquet file, hold its footer."""
    if len(data) < len(MAGIC) + TAIL_BYTES or data[-len(MAGIC) :] != MAGIC:
        raise ParquetFooterError(f"a Parquet file must end with {MAGIC!r}, but these bytes do not")
    metadata = int.from_bytes(data[-TAIL_BYTES : -len(MAGIC)], "little")
    footer = metadata + TAIL_BYTES
    if footer > len(data) - len(MAGIC):
        raise ParquetFooterError(
            f"a Parquet file's footer must fit after its leading {MAGIC!r}, but these "
            f"{len(data)} bytes give it {footer}"
        )
    return footer
