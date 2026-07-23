"""Planning engine exceptions."""


class PlanningError(Exception):
    """Base error raised by the symbolic planning module."""


class PlanningSearchError(PlanningError):
    """Raised when search cannot produce a complete planning state."""
