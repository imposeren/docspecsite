"""The docs tree as read from the working tree."""

import posixpath
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from functools import cached_property
from types import MappingProxyType
from typing import Self, TypeGuard

import yaml

from .markdown import FrontMatterSplit, MarkdownText, split_source_lines

DOCS_DIR = "docs/"
"""Directory of the docs, as a prefix of repository-relative POSIX paths."""
TEMPLATES_DIR = "meta/templates/"
DOC_SUFFIX = ".md"
"""File name suffix of a doc."""
DIR_INDEX_NAME = "index.md"
"""File name of a directory's index doc."""

REDIRECT_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "renamed": "Renamed",
        "moved": "Moved",
        "merged": "Merged",
        "split": "Split",
        "became-directory": "Became a directory",
        "replaced": "Replaced by",
        "removed": "Removed",
    }
)
"""Label of each redirect kind, shown on a redirect doc's page as what happened to the doc.

Docs: architecture/site/index.md#page-anatomy
"""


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

DRAFT_STATUSES = (Status.DRAFT, Status.PARKED_DRAFT)
"""The draft statuses: ``draft`` for a draft under work and ``parked-draft`` for one set aside.

Both are checked and listed alike.

Docs: meta/lifecycle.md#drafts
Docs: architecture/statuses.md
"""


class Layer(StrEnum):
    """A layer of the docs, named after its top-level directory in ``docs/``; ``root`` for a doc directly in it.

    Docs: meta/front-matter.md#fields
    """

    ROOT = "root"
    META = "meta"
    BEHAVIOR = "behavior"
    SCENARIOS = "scenarios"
    ARCHITECTURE = "architecture"
    UI = "ui"
    GUIDES = "guides"
    AGENTS = "agents"
    REFERENCE = "reference"


LAYERS_WITHOUT_BUILD_STATUS: Mapping[str, tuple[Layer, ...]] = MappingProxyType(
    {Layer.SCENARIOS: (Layer.BEHAVIOR, Layer.UI)}
)
"""Each layer without a build status, mapped to the layers whose docs its docs must name in ``related``.

A method rule, not a setting.

Docs: behavior/docs-format.md#docs-without-a-build-status
Docs: architecture/statuses.md#statuses-and-status-notes
"""


def is_glossary(path: str) -> bool:
    """Return whether a doc path is a glossary's, which has no build status whatever its layer.

    A path is a glossary's when its file is named ``glossary.md`` or one of its directories, at any depth, is named
    ``glossary``. A name that only starts with it, such as ``glossary-old.md``, does not count. A method rule, not a
    setting.

    Docs: behavior/docs-format.md#docs-without-a-build-status
    Docs: architecture/statuses.md#statuses-and-status-notes

    Args:
        path: Doc path relative to ``docs/``.
    """
    *directories, file_name = path.split("/")
    return file_name == "glossary.md" or "glossary" in directories


class Priority(StrEnum):
    """A doc's ``priority`` within its milestone, from the most to the least important.

    The status board groups docs in this order.

    Docs: meta/front-matter.md#fields
    """

    MUST = "must"
    SHOULD = "should"
    COULD = "could"


class RoadmapField(StrEnum):
    """A front-matter field that places a doc on the roadmap, read with the status."""

    MILESTONE = "milestone"
    PRIORITY = "priority"


@dataclass(frozen=True)
class DocStatus:
    """The ``status`` of a doc, one value or a list of them, with the doc's ``milestone`` and ``priority`` fields.

    In a doc without a build status, one in a layer without one or a glossary, the build statuses, the milestone and
    the priority are left out, so every reader sees the doc as if they were not written.

    Docs: behavior/status-notes.md#requirements
    Docs: behavior/docs-format.md#docs-without-a-build-status
    Docs: architecture/statuses.md#statuses-and-status-notes
    """

    written_values: tuple[str, ...]
    """The values as written, in doc order, duplicates and left-out build statuses kept; empty when the field is
    missing or of the wrong shape."""

    front_matter: Mapping[str, object] = field(default_factory=dict, hash=False)
    """The doc's front matter, from which the milestone and the priority are read; empty when the status was not
    read from a doc."""

    is_written: bool = True
    """Whether the front matter has ``status`` and not all of its values were left out."""

    is_build_tracked: bool = True
    """Whether the doc has a build status: it is no glossary, and the layer of its directory has one."""

    @classmethod
    def from_front_matter(cls, front_matter: Mapping[str, object], path: str) -> Self:
        """Read the status, milestone and priority of a doc's front matter.

        A string status is one value and a list of strings is its items; anything else (a missing field, a number, a
        mapping, a list with a non-string item) gives no values. In a doc without a build status, a glossary or a doc
        in a layer without one, the build statuses, the milestone and the priority are left out. The path decides
        this, whatever the ``layer`` field says.

        Args:
            front_matter: Parsed front matter of a doc; its ``status``, ``milestone`` and ``priority`` fields are
                read, the mapping is kept for the last two.
            path: Doc path relative to ``docs/``, which tells a glossary and whose directory gives the layer.
        """
        raw = front_matter.get("status")
        if isinstance(raw, str):
            written_values: tuple[str, ...] = (raw,)
        elif is_str_list(raw):
            written_values = tuple(raw)
        else:
            written_values = ()
        status = cls(
            written_values,
            front_matter,
            is_build_tracked=not is_glossary(path) and derive_dir_layer(path) not in LAYERS_WITHOUT_BUILD_STATUS,
        )
        is_written = "status" in front_matter and not (status.ignored_values and not status.values)
        return replace(status, is_written=is_written)

    @property
    def values(self) -> tuple[str, ...]:
        """The values as written, in doc order, duplicates kept.

        In a doc without a build status, the build statuses are left out.
        """
        return tuple(value for value in self.written_values if not self.is_ignored(value))

    @property
    def ignored_values(self) -> tuple[str, ...]:
        """Build statuses left out of :attr:`values` in a doc without a build status, in doc order.

        They are read only for the warning about them.
        """
        return tuple(value for value in self.written_values if self.is_ignored(value))

    def is_ignored(self, value: str) -> bool:
        """Return whether a written value is left out of :attr:`values`: a build status in a doc without one.

        Args:
            value: One value of the ``status`` field.
        """
        return not self.is_build_tracked and value in BUILD_STATUSES

    @property
    def roadmap_front_matter(self) -> Mapping[str, object]:
        """The front matter the milestone and the priority are read from.

        It is the doc's own, empty in a doc without a build status.
        """
        return self.front_matter if self.is_build_tracked else {}

    @property
    def is_single(self) -> bool:
        """Whether the status has exactly one value, written as a string or as a one-value list."""
        return len(self.values) == 1

    @property
    def is_redirect(self) -> bool:
        """Whether the doc is a redirect doc: its status is ``redirect`` alone."""
        return self.values == (Status.REDIRECT,)

    @property
    def is_deprecated(self) -> bool:
        """Whether the doc is deprecated: its status is ``deprecated`` alone."""
        return self.values == (Status.DEPRECATED,)

    @property
    def is_draft(self) -> bool:
        """Whether the doc is a draft: its status is ``draft`` or ``parked-draft`` alone."""
        return self.is_single and self.values[0] in DRAFT_STATUSES

    @property
    def is_retired(self) -> bool:
        """Whether the doc is ``deprecated`` or a ``redirect``: it no longer describes the system."""
        return self.is_deprecated or self.is_redirect

    @property
    def milestone(self) -> str | None:
        """The milestone as text, None when the doc has none, it is null, or the doc has no build status."""
        return self._read_roadmap_text(RoadmapField.MILESTONE)

    @property
    def priority(self) -> str | None:
        """The priority as text, None when the doc has none, it is null, or the doc has no build status."""
        return self._read_roadmap_text(RoadmapField.PRIORITY)

    def _read_roadmap_text(self, name: RoadmapField) -> str | None:
        """Return a roadmap field's value as text; None when it is missing or null.

        Args:
            name: The roadmap field to read.
        """
        value = self.roadmap_front_matter.get(name)
        return None if value is None else str(value)

    def make_json_value(self) -> str | list[str] | None:
        """Return the JSON value of the status: a string for one value, a list for more, None for none."""
        if self.is_single:
            return self.values[0]
        return list(self.values) if self.values else None

    def format_yaml(self) -> str:
        """Return the YAML value of the field as written.

        It is ``implemented`` for one value and ``[implemented, specified]`` for more; left-out build statuses are kept.
        """
        if len(self.written_values) == 1:
            return self.written_values[0]
        return f"[{', '.join(self.written_values)}]"

    def add_value(self, value: str) -> Self:
        """Return the status with one more value at the end.

        Args:
            value: Value to append.
        """
        return replace(self, written_values=(*self.written_values, value))

    def remove_value(self, value: str) -> Self:
        """Return the status without any occurrence of a value.

        Args:
            value: Value to drop.
        """
        return replace(self, written_values=tuple(kept for kept in self.written_values if kept != value))

    def remove_duplicates(self) -> Self:
        """Return the status with each of its values once, at its first place; left-out values stay as written."""
        seen: set[str] = set()
        written_values: list[str] = []
        for value in self.written_values:
            if self.is_ignored(value) or value not in seen:
                written_values.append(value)
                seen.add(value)
        return replace(self, written_values=tuple(written_values))


@dataclass(frozen=True)
class Doc:
    """A doc read from ``docs/``, with its front matter and body."""

    path: str
    """POSIX path of the doc, relative to ``docs/``."""

    front_matter: dict[str, object] | None
    """Front matter; ``None`` exactly when :attr:`error` is set."""

    body: str
    """Markdown text of the doc after its front matter; the whole text when it has none."""

    body_line: int
    """1-based line of the file where :attr:`body` starts."""

    error: str | None
    """Why the front matter cannot be read, for the user; None when it is valid."""

    file_char_count: int
    """Number of characters of the doc's whole file text, front matter included."""

    @property
    def front_matter_title(self) -> str | None:
        """The front matter's ``title`` as text; None when it has none or the front matter did not load."""
        title = (self.front_matter or {}).get("title")
        return str(title) if title is not None else None

    @property
    def title(self) -> str:
        """The front matter's ``title``; the path when there is none."""
        title = self.front_matter_title
        return title if title is not None else self.path

    def get_file_line_number(self, body_line_number: int) -> int:
        """Return the 1-based line number in the doc's file of a line of its body.

        Args:
            body_line_number: 1-based line number within :attr:`body`, such as one that a
                :class:`~docspecsite.markdown.MarkdownText` of the body gives.
        """
        return self.body_line + body_line_number - 1

    @cached_property
    def body_markdown(self) -> MarkdownText:
        """The body parsed as Markdown on first use, then shared by everything that reads it, such as the checks.

        The parsed tokens live as long as the doc, so this is meant for the latest docs, such as the working tree's.
        """
        return MarkdownText(self.body)

    @cached_property
    def status(self) -> DocStatus:
        """The front matter's ``status``, ``milestone`` and ``priority``.

        Nothing is written when the front matter did not load.
        """
        return DocStatus.from_front_matter(self.front_matter or {}, self.path)

    @property
    def is_redirect(self) -> bool:
        """Whether the doc is a redirect doc; see :func:`is_redirect`."""
        return self.status.is_redirect

    @classmethod
    def parse(cls, path: str, text: str, split: FrontMatterSplit | None = None) -> Self:
        """Split the text of a doc into front matter and body.

        Unreadable front matter is not raised: :attr:`front_matter` is None and :attr:`error` says why.

        Args:
            path: Doc path relative to ``docs/``; only stored in :attr:`path`, nothing is read from it.
            text: Whole file text, front matter included; :attr:`body_line` keeps the body's line numbers relative
                to it, and :attr:`file_char_count` counts its characters.
            split: The front matter's YAML and the body's line, as
                :meth:`docspecsite.markdown.MarkdownText.split_front_matter` gives them, when already known (kept in
                the body cache); the text is then not parsed as Markdown.
        """
        source, body_line = split if split is not None else MarkdownText(text).split_front_matter()
        body = "\n".join(split_source_lines(text)[body_line - 1 :])
        if source is None:
            return cls(path, None, body, body_line, "no front matter", len(text))
        try:
            front_matter = yaml.safe_load(source)
        except (yaml.YAMLError, ValueError) as exc:  # ValueError: impossible dates like 2026-02-31
            message = " ".join(str(exc).split())
            return cls(path, None, body, body_line, f"front matter is not valid YAML: {message}", len(text))
        if not isinstance(front_matter, dict):
            return cls(path, None, body, body_line, "front matter is not a mapping", len(text))
        return cls(path, {str(k): v for k, v in front_matter.items()}, body, body_line, None, len(text))


def is_redirect(front_matter: Mapping[str, object], path: str) -> bool:
    """Return whether front matter belongs to a redirect doc (``status: redirect`` or ``[redirect]``).

    A redirect doc is kept in place of a doc that moved or went away. In a doc without a build status, build
    statuses next to ``redirect`` are left out.

    Args:
        front_matter: Parsed front matter of a doc; only its ``status`` field is read.
        path: Doc path relative to ``docs/``, which tells a glossary and whose directory gives the layer.
    """
    return DocStatus.from_front_matter(front_matter, path).is_redirect


def find_redirect_label(front_matter: Mapping[str, object]) -> str:
    """Return what happened to a redirect doc, as its page shows it: its kind's label, or the kind when it has none.

    Args:
        front_matter: Front matter of the redirect doc; its ``redirect_kind`` is read.
    """
    kind = str(front_matter.get("redirect_kind", ""))
    return REDIRECT_LABELS.get(kind, kind)


def derive_dir_layer(path: str) -> str:
    """Return the layer of a doc's directory: its top-level directory, or ``root`` for a file directly in ``docs/``.

    Args:
        path: Doc path relative to ``docs/``.
    """
    return path.split("/")[0] if "/" in path else Layer.ROOT


def make_string_tuple(value: object, *, strings_only: bool = False) -> tuple[str, ...]:
    """Return the items of a list value as strings.

    The result is empty when the value is not a list.

    Args:
        value: Parsed front-matter or TOML setting value expected to be a list, such as the ``tags`` field or the
            ``code-dirs`` setting.
        strings_only: Whether to skip items that are not strings instead of converting them with ``str``.
    """
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value if not strings_only or isinstance(item, str))


def is_str_list(value: object) -> TypeGuard[list[str]]:
    """Return whether a value is a list whose items are all strings; an empty list counts.

    Args:
        value: Parsed front-matter or TOML setting value of any type, such as ``components`` or ``code-dirs``.
    """
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def derive_doc_path(repo_path: str) -> str | None:
    """Return the path relative to ``docs/`` of a repo path under ``docs/``; None for a path outside it.

    Args:
        repo_path: Path relative to the repository root, such as a link target.
    """
    return repo_path.removeprefix(DOCS_DIR) if repo_path.startswith(DOCS_DIR) else None


def is_in_templates_dir(path: str) -> bool:
    """Return whether a path lies in the doc templates' directory ``meta/templates/``, its ``index.md`` included.

    Args:
        path: Path relative to ``docs/``.
    """
    return path.startswith(TEMPLATES_DIR)


def is_template(path: str) -> bool:
    """Return whether a path is a template rather than a doc.

    Files in ``meta/templates/`` are templates, except its ``index.md``.

    Args:
        path: Path relative to ``docs/`` to classify; any file, not only Markdown (assets in ``meta/templates/`` count
            as templates too).
    """
    return is_in_templates_dir(path) and path != f"{TEMPLATES_DIR}index.md"


def is_doc(path: str, *, is_symlink: bool, is_under_symlinked_dir: bool) -> bool:
    """Return whether a path under ``docs/`` is a doc: a regular ``.md`` file that is not a template.

    A symlink is never a doc, and neither is anything reached through a symlinked directory, whatever they lead to.

    Docs: architecture/history.md
    Docs: behavior/doc-symlinks.md#requirements

    Args:
        path: Path relative to ``docs/`` of any file, from the working tree or a revision's tree.
        is_symlink: The file at the path is a symlink.
        is_under_symlinked_dir: A directory between the path and ``docs/`` is a symlink.
    """
    return path.endswith(DOC_SUFFIX) and not is_template(path) and not is_symlink and not is_under_symlinked_dir


def make_dir_index_path(directory: str) -> str:
    """Return the doc path of a directory's index doc; ``index.md`` for the docs root.

    Args:
        directory: Directory relative to ``docs/`` whose index is wanted; empty for ``docs/`` itself.
    """
    return posixpath.join(directory, DIR_INDEX_NAME)


def is_dir_index(path: str) -> bool:
    """Return whether a doc is the index doc of its directory.

    Args:
        path: Doc path relative to ``docs/``, or a bare file name.
    """
    return posixpath.basename(path) == DIR_INDEX_NAME
