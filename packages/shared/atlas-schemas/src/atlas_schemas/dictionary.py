"""The published data dictionary, the one document describing every published file and column.

It ships with this package, so the dictionary publishing uploads always
matches the code that wrote the files it describes.
"""

from __future__ import annotations

from importlib.resources import files

DICTIONARY_FILE = "data_dictionary.md"


def data_dictionary() -> bytes:
    return files("atlas_schemas").joinpath(DICTIONARY_FILE).read_bytes()
