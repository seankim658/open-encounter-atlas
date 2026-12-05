"""Errors raised when data read at a boundary breaks its schema."""

from __future__ import annotations

from pydantic import ValidationError


class SchemaError(ValueError):
    """Data read from a file or the network breaks its schema."""


def describe_validation_error(source: str, error: ValidationError) -> str:
    """Name each failing field, the rule it broke and the value it held, one per line."""
    lines = []
    for detail in error.errors(include_url=False):
        field = ".".join(str(part) for part in detail["loc"]) or "(document)"
        lines.append(f"{source}: {field}: {detail['msg']}, got {detail['input']!r}")
    return "\n".join(lines)
