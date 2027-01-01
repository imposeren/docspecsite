"""The docs tree as read from the working tree."""

import posixpath
from collections.abc import Mapping
from dataclasses import KW_ONLY, dataclass, field, replace
from enum import StrEnum
from functools import cached_property
from types import MappingProxyType
from typing import ClassVar, Self, TypeGuard

import yaml

from .markdown import FrontMatterSplit, MarkdownText
from .rules import BUILD_TRACKED_OPTION, METHOD_RULE_SET, STATUSES_OPTION, PathRules, RuleOption, RuleSet
from .statuses import BUILD_STATUSES, Status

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

    In a doc without a build status, one whose rule set has ``build_tracked = false``, the build statuses, the
    milestone and the priority are left out, so every reader sees the doc as if they were not written.

    Docs: behavior/status-notes.md#requirements
    Docs: behavior/docs-format.md#docs-without-a-build-status
    Docs: behavior/layers-and-doc-kinds.md#custom-statuses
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

    rule_set: RuleSet = field(default=METHOD_RULE_SET, hash=False)
    """The doc's rule set, which says whether the doc has a build status and which statuses it allows; the method
    defaults when the status was not read from a doc."""

    @classmethod
    def from_front_matter(cls, front_matter: Mapping[str, object], rule_set: RuleSet) -> Self:
        """Read the status, milestone and priority of a doc's front matter.

        A string status is one value and a list of strings is its items; anything else (a missing field, a number, a
        mapping, a list with a non-string item) gives no values. In a doc without a build status, the build statuses,
        the milestone and the priority are left out. The rule set decides this, whatever the ``layer`` field says.

        Args:
            front_matter: Parsed front matter of a doc; its ``status``, ``milestone`` and ``priority`` fields are
                read, the mapping is kept for the last two.
            rule_set: The doc's rule set, which tells whether the doc has a build status and which statuses it
                allows.
        """
        raw = front_matter.get("status")
        if isinstance(raw, str):
            written_values: tuple[str, ...] = (raw,)
        elif is_str_list(raw):
            written_values = tuple(raw)
        else:
            written_values = ()
        status = cls(written_values, front_matter, rule_set=rule_set)
        is_written = "status" in front_matter and not (status.ignored_values and not status.values)
        return replace(status, is_written=is_written)

    @property
    def is_build_tracked(self) -> bool:
        """Whether the doc has a build status: the ``build_tracked`` option of its rule set."""
        return self.rule_set.get(BUILD_TRACKED_OPTION)

    @property
    def allowed_values(self) -> tuple[str, ...]:
        """The values the doc's ``status`` may have: the ``statuses`` option of its rule set, then ``redirect``."""
        return (*self.rule_set.get(STATUSES_OPTION), Status.REDIRECT)

    @property
    def values(self) -> tuple[str, ...]:
        """The values as written, in doc order, duplicates kept.

        In a doc without a build status, the build statuses are left out.
        """
        return tuple(value for value in self.written_values if not self.is_ignored(value))

    @property
    def allowed_list_values(self) -> tuple[str, ...]:
        """The values a list of several values may hold: the allowed build statuses, in a build-tracked doc only.

        They are in the order of :data:`~docspecsite.statuses.BUILD_STATUSES`. Empty when no such list is allowed.
        """
        if not self.is_build_tracked:
            return ()
        return tuple(value for value in BUILD_STATUSES if value in self.allowed_values)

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
    def is_draft(self) -> bool:
        """Whether the doc is a draft: its status is ``draft`` or ``parked-draft`` alone."""
        return self.values in ((Status.DRAFT,), (Status.PARKED_DRAFT,))

    @property
    def is_superseded(self) -> bool:
        """Whether the doc is an ADR that another one replaced: its status is ``superseded`` alone."""
        return self.values == (Status.SUPERSEDED,)

    @property
    def is_retired(self) -> bool:
        """Whether the doc is ``deprecated`` or a ``redirect``: it no longer describes the system."""
        return self.is_redirect or self.values == (Status.DEPRECATED,)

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
        """Return the YAML value of the status: ``implemented`` for one value, ``[implemented, specified]`` for more."""
        if self.is_single:
            return self.values[0]
        return f"[{', '.join(self.values)}]"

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
        """Return the status with each of its values once, at its first place."""
        return replace(self, written_values=tuple(dict.fromkeys(self.written_values)))


@dataclass(frozen=True)
class CheckedFile:
    """A Markdown file as the checks of links, title and text see it: a doc, or a listed file outside ``docs/``.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    repo_path: str
    """POSIX path of the file from the repo root."""

    markdown: MarkdownText
    """The text of the file after its front matter, or the whole text when it has none."""

    first_line_number: int
    """1-based line of the file where :attr:`markdown` starts."""

    char_count: int
    """Number of characters of the whole file, front matter included."""

    offered_title: str | None
    """The title that a hint may offer for the file, or None when there is none to offer."""

    @classmethod
    def from_text(cls, repo_path: str, text: str) -> Self:
        """Return the checked file of a Markdown file that is no doc, with no title to offer.

        The front matter is split off without being parsed, so it may be anything between its ``---`` lines.

        Args:
            repo_path: Path of the file from the repo root. Nothing is read from it.
            text: Whole file text, front matter included.
        """
        split = MarkdownText(text).split_front_matter()
        return cls(repo_path, MarkdownText(split.get_body(text)), split.body_line, len(text), None)

    def get_file_line_number(self, text_line_number: int) -> int:
        """Return the 1-based line number in the file of a line of its text.

        Args:
            text_line_number: 1-based line number within :attr:`markdown`.
        """
        return self.first_line_number + text_line_number - 1


@dataclass(frozen=True)
class Doc:
    """A doc read from ``docs/``, with its front matter and body."""

    NO_FRONT_MATTER_ERROR: ClassVar[str] = "no front matter"
    """The :attr:`error` of a doc whose file has no front-matter block."""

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

    _: KW_ONLY

    has_front_matter_block: bool
    """Whether the doc's file has a front-matter block, whether or not it loads."""

    file_char_count: int
    """Number of characters of the doc's whole file text, front matter included."""

    rules: PathRules
    """The layer, the doc kinds and the rule set that the doc's path gives it."""

    @property
    def repo_path(self) -> str:
        """The path of the doc from the repo root."""
        return f"{DOCS_DIR}{self.path}"

    @property
    def front_matter_title(self) -> str | None:
        """The front matter's ``title`` as text; None when it has none or the front matter did not load."""
        title = (self.front_matter or {}).get("title")
        return str(title) if title is not None else None

    @property
    def title(self) -> str:
        """The doc's title: the front matter's ``title``, else the path.

        A doc without a front-matter block has its first level-1 heading as its title, as
        :meth:`~docspecsite.markdown.MarkdownText.get_title` finds it, or its file name without ``.md`` when it has
        none.

        Docs: behavior/site.md#renderers
        """
        if not self.has_front_matter_block:
            # A parse of its own, not body_markdown: old versions have titles too, and their tokens are not kept.
            heading = MarkdownText(self.body).get_title()
            return heading.content if heading is not None else posixpath.basename(self.path).removesuffix(DOC_SUFFIX)
        title = self.front_matter_title
        return title if title is not None else self.path

    def get_rule[T](self, option: RuleOption[T]) -> T:
        """Return the value that the doc's rule set gives a rule option.

        Args:
            option: The option, one of :data:`~docspecsite.rules.RULE_OPTIONS`.
        """
        return self.rules.rule_set.get(option)

    @cached_property
    def body_markdown(self) -> MarkdownText:
        """The body parsed as Markdown on first use, then shared by everything that reads it, such as the checks.

        The parsed tokens live as long as the doc, so this is meant for the latest docs, such as the working tree's.
        """
        return MarkdownText(self.body)

    @cached_property
    def checked_file(self) -> CheckedFile:
        """The doc as the checks of links, title and text see it, made once.

        It shares :attr:`body_markdown`. Its title to offer is the front matter's ``title``.
        """
        return CheckedFile(
            self.repo_path, self.body_markdown, self.body_line, self.file_char_count, self.front_matter_title
        )

    @cached_property
    def status(self) -> DocStatus:
        """The front matter's ``status``, ``milestone`` and ``priority``.

        Nothing is written when the front matter did not load.
        """
        return DocStatus.from_front_matter(self.front_matter or {}, self.rules.rule_set)

    @property
    def is_redirect(self) -> bool:
        """Whether the doc is a redirect doc; see :func:`is_redirect`."""
        return self.status.is_redirect

    @classmethod
    def parse(cls, path: str, text: str, rules: PathRules, split: FrontMatterSplit | None = None) -> Self:
        """Split the text of a doc into front matter and body.

        Unreadable front matter is not raised: :attr:`front_matter` is None and :attr:`error` says why.

        Args:
            path: Doc path relative to ``docs/``; only stored in :attr:`path`, nothing is read from it.
            text: Whole file text, front matter included; :attr:`body_line` keeps the body's line numbers relative
                to it, and :attr:`file_char_count` counts its characters.
            rules: What the resolver works out from the doc's path, kept in :attr:`rules`.
            split: The front matter's YAML and the body's line, as
                :meth:`docspecsite.markdown.MarkdownText.split_front_matter` gives them, when already known (kept in
                the body cache); the text is then not parsed as Markdown.
        """
        if split is None:
            split = MarkdownText(text).split_front_matter()
        source, body_line = split
        body = split.get_body(text)
        if source is None:
            return cls(
                path,
                None,
                body,
                body_line,
                cls.NO_FRONT_MATTER_ERROR,
                has_front_matter_block=False,
                file_char_count=len(text),
                rules=rules,
            )
        try:
            front_matter = yaml.safe_load(source)
        except (yaml.YAMLError, ValueError) as exc:  # ValueError: impossible dates like 2026-02-31
            message = " ".join(str(exc).split())
            return cls(
                path,
                None,
                body,
                body_line,
                f"front matter is not valid YAML: {message}",
                has_front_matter_block=True,
                file_char_count=len(text),
                rules=rules,
            )
        if not isinstance(front_matter, dict):
            return cls(
                path,
                None,
                body,
                body_line,
                "front matter is not a mapping",
                has_front_matter_block=True,
                file_char_count=len(text),
                rules=rules,
            )
        return cls(
            path,
            {str(k): v for k, v in front_matter.items()},
            body,
            body_line,
            None,
            has_front_matter_block=True,
            file_char_count=len(text),
            rules=rules,
        )


def is_redirect(front_matter: Mapping[str, object], rule_set: RuleSet) -> bool:
    """Return whether front matter belongs to a redirect doc (``status: redirect`` or ``[redirect]``).

    A redirect doc is kept in place of a doc that moved or went away. In a doc without a build status, build
    statuses next to ``redirect`` are left out.

    Args:
        front_matter: Parsed front matter of a doc; only its ``status`` field is read.
        rule_set: The doc's rule set, which tells whether the doc has a build status.
    """
    return DocStatus.from_front_matter(front_matter, rule_set).is_redirect


def find_redirect_label(front_matter: Mapping[str, object]) -> str:
    """Return what happened to a redirect doc, as its page shows it: its kind's label, or the kind when it has none.

    Args:
        front_matter: Front matter of the redirect doc; its ``redirect_kind`` is read.
    """
    kind = str(front_matter.get("redirect_kind", ""))
    return REDIRECT_LABELS.get(kind, kind)


def make_string_tuple(value: object, *, strings_only: bool = False) -> tuple[str, ...]:
    """Return the items of a list value as strings.

    The result is empty when the value is not a list.

    Args:
        value: Parsed front-matter or TOML setting value expected to be a list, such as the ``tags`` field or the
            ``code_dirs`` setting.
        strings_only: Whether to skip items that are not strings instead of converting them with ``str``.
    """
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value if not strings_only or isinstance(item, str))


def is_str_list(value: object) -> TypeGuard[list[str]]:
    """Return whether a value is a list whose items are all strings; an empty list counts.

    Args:
        value: Parsed front-matter or TOML setting value of any type, such as ``components`` or ``code_dirs``.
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


def is_doc(path: str, *, is_symlink: bool) -> bool:
    """Return whether a path under ``docs/`` is a doc: a regular ``.md`` file that is not a template.

    A symlink is never a doc, whatever it leads to.

    Docs: architecture/history.md
    Docs: behavior/doc-symlinks.md#requirements

    Args:
        path: Path relative to ``docs/`` of any file, from the working tree or a revision's tree.
        is_symlink: The file at the path is a symlink.
    """
    return path.endswith(DOC_SUFFIX) and not is_template(path) and not is_symlink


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
