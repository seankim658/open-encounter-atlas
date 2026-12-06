"""Errors raised while preparing a stage to run."""


class RuntimeSetupError(Exception):
    """A stage cannot start, because a setting or the host breaks a rule."""
