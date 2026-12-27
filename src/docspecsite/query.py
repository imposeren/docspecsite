"""Filters for docs, and the text and JSON formats of doc listings and backlinks.

Docs: architecture/docs-tooling.md
"""

import json
import os
import posixpath
from collections.abc import Sequence
from dataclasses import dataclass, fields
from pathlib import Path, PurePosixPath
from typing import ClassVar, Literal

from .docs import Doc, RoadmapField, is_doc
from .section_notes import ScheduledStatus, SectionNoteKinds
from .text import collapse_to_one_line, show_name_bytes

type Format = Literal["text", "json"]

LIST_FIELDS = ("title", "summary", "layer", "status", "components", "tags", "milestone", "priority")
"""Fields each item of a JSON listing has, after the path."""

TEXT_LIST_FIELDS = ("status", "title", "summary")
"""Fields each line of a text listing has, after the path, in column order."""


@dataclass(frozen=True)
class Filters:
    """Values a doc must have to be listed. A field left None is not filtered on.

    The status, the milestone and the priority must be those of one scheduled status of the doc. The other values are
    the front matter's.

    Docs: behavior/commands/list.md#requirements
    """

    LIST_FIELD_BY_FILTER: ClassVar[dict[str, str]] = {"component": "components", "tag": "tags"}
    """Front-matter list field of each membership filter; the filter matches when its value is among the items."""

    layer: str | None = None
    """Value the ``layer`` field must have."""

    status: str | None = None
    """Status the doc must have, in the milestone and with the priority given, if any."""

    component: str | None = None
    """Component the ``components`` field must list."""

    tag: str | None = None
    """Tag the ``tags`` field must list."""

    milestone: str | None = None
    """Milestone, as text, that the doc or one of its sections must be due in."""

    priority: str | None = None
    """Priority, as text, that the doc or one of its sections must have."""

    def matches(self, doc: Doc, note_kinds: SectionNoteKinds) -> bool:
        """Return whether a doc matches every filter that is set.

        Args:
            doc: Doc to check. One whose front matter did not load matches no filters, even when none is set.
            note_kinds: The project's kinds of section notes, which give the milestones and priorities of sections.
        """
        if doc.front_matter is None:
            return False
        for f in fields(self):
            wanted = getattr(self, f.name)
            # The milestone and the priority are matched after the loop, against the scheduled statuses, so the doc's
            # body is parsed only when one of them is asked for and the other filters match.
            if wanted is None or f.name in RoadmapField:
                continue
            if f.name in self.LIST_FIELD_BY_FILTER:
                member_values = read_list_field(doc, self.LIST_FIELD_BY_FILTER[f.name])
                if not (isinstance(member_values, list) and wanted in member_values):
                    return False
                continue
            value = read_list_field(doc, f.name)
            if value != wanted and not (isinstance(value, list) and wanted in value):
                return False
        if self.milestone is None and self.priority is None:
            return True
        return any(self.matches_scheduled_status(scheduled) for scheduled in note_kinds.list_scheduled_statuses(doc))

    def matches_scheduled_status(self, scheduled: ScheduledStatus) -> bool:
        """Return whether a scheduled status has every status, milestone and priority that is set.

        Args:
            scheduled: One scheduled status of a doc.
        """
        return (
            self.status in (None, scheduled.status)
            and self.milestone in (None, scheduled.milestone)
            and self.priority in (None, scheduled.priority)
        )


def read_list_field(doc: Doc, field: str) -> object:
    """Return a doc's value of a front-matter field as listings show it.

    The filters match it too, except for the milestone and the priority (:meth:`Filters.matches`).

    ``status`` is read as the doc's status: a string for one value, a list for more, None for none. ``milestone`` and
    ``priority`` are the values as written, None in a doc without a build status. Any other field is the value as
    written.

    Docs: behavior/status-notes.md#requirements

    Args:
        doc: Doc to read; a doc whose front matter did not load has None for every field.
        field: Name of the front-matter field, such as ``title`` or ``status``.
    """
    if field == "status":
        return doc.status.make_json_value()
    if field in RoadmapField:
        return doc.status.roadmap_front_matter.get(field)
    return (doc.front_matter or {}).get(field)


def format_text_field(value: object) -> str:
    """Return a field's value as one tab-separated column on one line: list items joined by commas.

    Args:
        value: Value read by :func:`read_list_field`; whitespace runs in it, tabs and line breaks too, become single
            spaces, and None becomes empty.
    """
    if isinstance(value, list):
        return ",".join(collapse_to_one_line(item) for item in value)
    return collapse_to_one_line(value)


def format_list(docs: list[Doc], fmt: Format) -> str:
    """Return docs as a listing, one entry per doc in the given order.

    A path that is not valid UTF-8 shows each invalid byte as ``\\x`` and two hex digits.

    Args:
        docs: Docs to list.
        fmt: ``json`` for a JSON list, else one line per doc: tab-separated path, status, title and summary.
    """
    if fmt == "json":
        items = [{"path": show_name_bytes(d.path), **{k: read_list_field(d, k) for k in LIST_FIELDS}} for d in docs]
        return json.dumps(items, indent=2, ensure_ascii=False, default=str) + "\n"
    return "".join(
        "\t".join([show_name_bytes(d.path), *(format_text_field(read_list_field(d, k)) for k in TEXT_LIST_FIELDS)])
        + "\n"
        for d in docs
    )


@dataclass(frozen=True)
class Backlink:
    """Doc that links to another doc."""

    doc: Doc
    """The linking doc."""

    kinds: tuple[str, ...]
    """Kinds of its links to the doc, sorted: ``body`` or the front-matter field holding the link."""

    @property
    def title(self) -> str:
        """Title of the linking doc on one line; empty when it has none."""
        return collapse_to_one_line(self.doc.front_matter_title)


def resolve_doc_path(root: Path, path: str) -> str | None:
    """Return the path relative to ``docs/`` of the doc a given path names, or None if it names no existing doc.

    The result is a POSIX path such as ``meta/x.md``, whatever form the given path has. ``..`` is worked out on
    the path's text, and a template and a symlink are no docs. An absolute path may reach the root itself through
    symlinks, such as a shell's working directory below a symlinked parent directory.

    Docs: architecture/history.md

    Args:
        root: Repository root; relative paths are resolved against it or its ``docs/``.
        path: An absolute path, a path from the repo root (``docs/x.md``, ``./docs/x.md``) or a path relative to
            ``docs/`` (``x.md``).
    """
    root_dir = posixpath.normpath(root.absolute().as_posix())
    docs_dir = posixpath.join(root_dir, "docs")
    given = path.replace("\\", "/")
    if posixpath.isabs(given):
        candidate = posixpath.normpath(given)
        # Shortest first, so the ancestor taken for the root is above docs/ and no link inside the repo is followed.
        for ancestor in reversed(PurePosixPath(candidate).parents):
            if os.path.exists(ancestor) and os.path.samefile(ancestor, root_dir):
                candidate = posixpath.join(root_dir, posixpath.relpath(candidate, ancestor))
                break
    elif posixpath.normpath(given).split("/")[0] == "docs":
        candidate = posixpath.normpath(posixpath.join(root_dir, given))
    else:
        candidate = posixpath.normpath(posixpath.join(docs_dir, given))
    doc_path = posixpath.relpath(candidate, docs_dir)
    candidate_file = Path(candidate)
    if doc_path == ".." or doc_path.startswith("../") or not candidate_file.is_file():
        return None
    return doc_path if is_doc(doc_path, is_symlink=candidate_file.is_symlink()) else None


def format_backlinks(links: Sequence[Backlink], fmt: Format) -> str:
    """Return backlinks as a listing, one entry per backlink in the given order.

    A source path that is not valid UTF-8 shows each invalid byte as ``\\x`` and two hex digits.

    Args:
        links: Backlinks to list.
        fmt: ``json`` for a JSON list, else one line per backlink: tab-separated source, kinds and title.
    """
    if fmt == "json":
        items = [{"source": show_name_bytes(b.doc.path), "title": b.title, "kinds": list(b.kinds)} for b in links]
        return json.dumps(items, indent=2, ensure_ascii=False) + "\n"
    return "".join(f"{show_name_bytes(b.doc.path)}\t{','.join(b.kinds)}\t{b.title}\n" for b in links)
