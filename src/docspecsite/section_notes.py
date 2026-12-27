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
        section_scheduled_statuses = [
            self._derive_section_scheduled_status(section_notes, doc_scheduled_status, listed_statuses)
            for section_notes in self._list_notes_by_section(doc)
        ]
        section_statuses = {scheduled.status for scheduled in section_scheduled_statuses}
        unnoted_scheduled_statuses = [
            replace(doc_scheduled_status, status=value) for value in listed_statuses if value not in section_statuses
        ]
        return tuple(dict.fromkeys((doc_scheduled_status, *section_scheduled_statuses, *unnoted_scheduled_statuses)))

    def list_milestone_notes(self, doc: Doc) -> list[SectionNote]:
        """Return the milestone notes of a doc in document order, at most one for each section.

        Each names a milestone. A doc without a build status has none.

        Docs: behavior/status-notes.md#requirements

        Args:
            doc: Doc whose section notes are read.
        """
        milestone_notes = (self._find_milestone_note(notes) for notes in self._list_notes_by_section(doc))
        return [note for note in milestone_notes if note is not None]

    @staticmethod
    def _list_notes_by_section(doc: Doc) -> list[list[SectionNote]]:
        """Return the section notes of each section that has some, in document order.

        Notes right under the title belong to no section, and those of a doc without a build status are not read.

        Args:
            doc: Doc whose section notes are read.
        """
        if not doc.status.is_build_tracked:
            return []
        notes = (note for note in doc.body_markdown.get_section_notes() if not note.is_title)
        return [list(section_notes) for _, section_notes in groupby(notes, key=lambda note: note.heading.line_number)]

    def _find_milestone_note(self, notes: list[SectionNote]) -> SectionNote | None:
        """Return a section's milestone note, its first note that names a milestone, None when it has none.

        Args:
            notes: All section notes of the section, in document order.
        """
        for note in notes:
            kind = self.kinds_by_label.get(note.label)
            if isinstance(kind, MilestoneNoteKind) and kind.get_milestone(note) is not None:
                return note
        return None

    def _derive_section_scheduled_status(
        self, notes: list[SectionNote], doc_scheduled_status: ScheduledStatus, listed_statuses: tuple[str, ...]
    ) -> ScheduledStatus:
        """Return the scheduled status of a section: what its first note of each kind gives, else the doc's values.

        Args:
            notes: All section notes of the section, in document order.
            doc_scheduled_status: The doc's first status with the doc's milestone and priority.
            listed_statuses: The values of the doc's ``status``. A status note with another status is not followed.
        """
        kinds_of_notes = (self.kinds_by_label.get(note.label) for note in notes)
        noted_status = next((kind.status for kind in kinds_of_notes if isinstance(kind, StatusNoteKind)), None)
        milestone_note = self._find_milestone_note(notes)
        noted_milestone = MilestoneNoteKind.get_milestone(milestone_note) if milestone_note is not None else None
        noted_priority = MilestoneNoteKind.get_priority(milestone_note) if milestone_note is not None else None
        return ScheduledStatus(
            noted_status if noted_status in listed_statuses else doc_scheduled_status.status,
            doc_scheduled_status.milestone if noted_milestone is None else noted_milestone,
            doc_scheduled_status.priority if noted_priority is None else noted_priority,
        )
