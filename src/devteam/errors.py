class DevTeamError(Exception):
    """Base class for expected, user-facing errors."""


class ValidationError(DevTeamError):
    pass


class NotFoundError(DevTeamError):
    pass


class ConflictError(DevTeamError):
    """The run is not in a state that allows this action."""
