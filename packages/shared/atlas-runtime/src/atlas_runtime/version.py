"""Name the code that built an output, so outputs from different code can be told apart.

ATLAS_GIT_COMMIT names the git commit the code was installed from, recorded
when the code is deployed. Leaving it empty records the package version alone.
"""

from __future__ import annotations

import importlib.metadata
import re
from collections.abc import Mapping

from atlas_runtime.errors import RuntimeSetupError

COMMIT = "ATLAS_GIT_COMMIT"
COMMIT_HASH = re.compile(r"^[0-9a-f]{7,40}$")
SHORT_COMMIT_LENGTH = 7


def pipeline_version(package: str, environment: Mapping[str, str]) -> str:
    """Return PACKAGE's installed version, followed by +COMMIT when a commit was recorded."""
    try:
        version = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError as error:
        raise RuntimeSetupError(f"{package} is not installed, so its version is unknown") from error
    commit = environment.get(COMMIT) or None
    if commit is None:
        return version
    if not COMMIT_HASH.match(commit):
        raise RuntimeSetupError(
            f"{COMMIT} must be 7 to 40 lowercase hexadecimal digits, got {commit!r}"
        )
    return f"{version}+{commit[:SHORT_COMMIT_LENGTH]}"
