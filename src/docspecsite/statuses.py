"""The values of a doc's ``status`` and the groups of them that the method names."""

from enum import StrEnum


class Status(StrEnum):
    """A value of a doc's ``status``; the members are in the order of the status board.

    Docs: meta/lifecycle.md
    """

    DRAFT = "draft"
    PARKED_DRAFT = "parked-draft"
    SPECIFIED = "specified"
    CHANGED = "changed"
    IMPLEMENTED = "implemented"
    DEPRECATED = "deprecated"
    REDIRECT = "redirect"


BUILD_STATUSES = (Status.IMPLEMENTED, Status.SPECIFIED, Status.CHANGED)
"""The build statuses, which say how far the code has caught up with a doc; also the values a status list may hold.

Docs: behavior/status-notes.md#requirements
"""
