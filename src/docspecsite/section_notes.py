"""The kinds of section notes, and the status that each part of a doc has in each milestone.

Docs: architecture/statuses.md#statuses-and-status-notes
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from itertools import groupby
from types import MappingProxyType
from typing import ClassVar, Self

from .config import ProjectConfig
from .docs import Doc
from .markdown import SectionNote
from .statuses import Status


@dataclass(frozen=True)
class StatusNoteKind:
    """The kind of section note that gives its section a status, such as ``> **Not built yet.**``.

    Docs: behavior/status-notes.md#requirements
    """

    label: str
    """The bold text that opens the note, such as ``Not built yet.``."""

    status: Status
    """The status the note gives its section, such as ``specified``."""

    @property
    def markdown(self) -> str:
        """The note line as written in a doc, such as ``> **Not built yet.**``."""
        return f"> **{self.label}**"


@dataclass(frozen=True)
class MilestoneNoteKind:
    """The kind of section note that names the milestone its section is due in.

    The milestone is written as code right after the label, and the section's priority may follow it, as code too.

    Docs: behavior/status-notes.md#milestone-notes
    """

    label: ClassVar[str] = "Milestone:"
    """The bold text that opens the note, the same in every project."""

    @staticmethod
    def get_milestone(note: SectionNote) -> str | None:
        """Return the milestone a note names, None when no code follows its label, so it is ordinary text.

        Args:
            note: Section note with this kind's label.
        """
        return note.codes_after_label[0] if note.codes_after_label else None

    @staticmethod
    def get_priority(note: SectionNote) -> str | None:
        """Return the priority a note gives after its milestone, None when it gives none.

        Args:
            note: Section note with this kind's label.
        """
        return note.codes_after_label[1] if len(note.codes_after_label) > 1 else None


# A kind of section note, by what its bold label means.
type SectionNoteKind = StatusNoteKind | MilestoneNoteKind


@dataclass(frozen=True)
class ScheduledStatus:
    """A milestone and a priority with the status that a part of a doc has there.

    Docs: behavior/status-notes.md#requirements
    """

    status: str | None
    """The status, None when the doc has none."""

    milestone: str | None
    """The milestone as text, None when neither the doc nor a note gives one."""

    priority: str | None
    """The priority as text, None when neither the doc nor a note gives one."""


class SectionNoteKinds:
    """The kinds of section notes a project's docs may have, and what the notes of a doc say together.

    Docs: architecture/statuses.md#statuses-and-status-notes
    """

    kinds_by_label: Mapping[str, SectionNoteKind]
    """The known kinds of section notes, by label. A note with another label is ordinary text."""

    status_note_kinds_by_status: Mapping[str, StatusNoteKind]
    """The status note kinds, by the status they give."""

    def __init__(self, status_by_label: Mapping[str, Status]) -> None:
        """Register the kinds of section notes.

        Args:
            status_by_label: The project's status note labels, each with the status it gives a section.
        """
        status_note_kinds = [StatusNoteKind(label, status) for label, status in status_by_label.items()]
        self.kinds_by_label = MappingProxyType({kind.label: kind for kind in (*status_note_kinds, MilestoneNoteKind())})
        self.status_note_kinds_by_status = MappingProxyType({kind.status: kind for kind in status_note_kinds})

    @classmethod
    def from_config(cls, config: ProjectConfig) -> Self:
        """Return the kinds of section notes of a project.

        Args:
            config: Settings whose status note texts tell the status notes.
        """
        return cls(config.status_notes.statuses_by_label)

    def list_scheduled_statuses(self, doc: Doc) -> tuple[ScheduledStatus, ...]:
        """Return the scheduled statuses of a doc, equal ones once.

        The first is the doc's first status in the doc's own milestone. Those of the sections with notes follow in
        document order, then the listed statuses that no section has. The notes of a doc without a build status are
        not read.

        Docs: behavior/status-notes.md#requirements
        Docs: behavior/docs-format.md#docs-without-a-build-status

        Args:
            doc: Doc whose status, milestone, priority and section notes are read.
        """
        doc_status = doc.status
        listed_statuses = doc_status.values
        doc_scheduled_status = ScheduledStatus(
            listed_statuses[0] if listed_statuses else None, doc_status.milestone, doc_status.priority
        )
        # A section without notes has the values of the doc, so only the notes are read of the body.
        notes = doc.body_markdown.get_section_notes() if doc_status.is_build_tracked else []
        section_scheduled_statuses = [
            self._derive_section_scheduled_status(list(section_notes), doc_scheduled_status, listed_statuses)
            for _, section_notes in groupby(
                (note for note in notes if not note.is_title), key=lambda note: note.heading.line_number
            )
        ]
        section_statuses = {scheduled.status for scheduled in section_scheduled_statuses}
        unnoted_scheduled_statuses = [
            replace(doc_scheduled_status, status=value) for value in listed_statuses if value not in section_statuses
        ]
        return tuple(dict.fromkeys((doc_scheduled_status, *section_scheduled_statuses, *unnoted_scheduled_statuses)))

    def _derive_section_scheduled_status(
        self, notes: list[SectionNote], doc_scheduled_status: ScheduledStatus, listed_statuses: tuple[str, ...]
    ) -> ScheduledStatus:
        """Return the scheduled status of a section: what its first note of each kind gives, else the doc's values.

        Args:
            notes: All section notes of the section, in document order.
            doc_scheduled_status: The doc's first status with the doc's milestone and priority.
            listed_statuses: The values of the doc's ``status``. A status note with another status is not followed.
        """
        noted_status: Status | None = None
        noted_milestone: str | None = None
        noted_priority: str | None = None
        for note in notes:
            kind = self.kinds_by_label.get(note.label)
            if isinstance(kind, StatusNoteKind) and noted_status is None:
                noted_status = kind.status
            elif isinstance(kind, MilestoneNoteKind) and noted_milestone is None:
                noted_milestone = kind.get_milestone(note)
                noted_priority = kind.get_priority(note)
        return ScheduledStatus(
            noted_status if noted_status in listed_statuses else doc_scheduled_status.status,
            doc_scheduled_status.milestone if noted_milestone is None else noted_milestone,
            doc_scheduled_status.priority if noted_priority is None else noted_priority,
        )
