"""The links of a Markdown file, such as a doc, and what they point at.

Docs: meta/linking.md
Docs: architecture/history.md#links-to-sibling-repos
"""

import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

from .docs import Doc, make_string_tuple
from .markdown import MarkdownText
from .problems import Problem

type RefKind = Literal["body", "related", "redirect_to", "superseded_by"]

# Link schemes
SCHEME_PATTERN = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
WEB_SCHEMES = {"http", "https", "mailto"}

# Message texts
EMPTY_CODE_TARGET_MESSAGE = "empty code: target"
OUTSIDE_REPO_MESSAGE = "link points outside the repository: {href}"
"""The problem with a link that leaves the repository and leads to no listed sibling repo."""

UNKNOWN_CODE_LINK_WARNING = "unknown code element: code:%s"
"""The build's warning about a ``code:`` link in a doc to no shown code element: a ``%``-style template of the
target."""


@dataclass(frozen=True)
class CodeRef:
    """Link from a Markdown file to a code element, by dotted path."""

    dotted_path: str
    """Dotted path of the code element, as written in the file."""

    kind: Literal["body", "code"]
    """Where the link is written.

    ``body`` is a ``code:`` link in the text; ``code`` is an entry of the ``code`` front-matter field.
    """

    line_number: int
    """Line of the link in the file, from 1. For a ``code`` entry, it is the front matter's first line."""

    @property
    def is_body(self) -> bool:
        """Whether the link is a ``code:`` link in the file's text, not an entry of the ``code`` front-matter field."""
        return self.kind == "body"


@dataclass(frozen=True)
class Ref:
    """Local link from a Markdown file to a file of the repository, with an optional heading anchor."""

    target: str
    """Normalized POSIX path of the target relative to the repo root, e.g. ``docs/a.md``."""

    kind: RefKind
    """Where the link is written: ``body`` for the text, else the front-matter field holding it."""

    line_number: int
    """Line of the link in the file, from 1. For a front-matter link, it is the front matter's first line."""

    anchor: str | None
    """Heading anchor of the link, without ``#``; None when it has none."""

    @property
    def is_body(self) -> bool:
        """Whether the link is written in the file's text, not in a front-matter field (which must name a doc)."""
        return self.kind == "body"


@dataclass(frozen=True)
class SiblingRef:
    """Link from a Markdown file's text to a sibling repo: a repo whose folder lies beside this repo's folder."""

    repo_name: str
    """Name of the sibling repo's folder, which the settings may not list."""

    path: str
    """Normalized POSIX path of the target relative to the sibling repo's root, empty for the repo's folder itself."""

    line_number: int
    """Line of the link in the file, from 1."""

    anchor: str | None
    """Heading anchor of the link, without ``#``, or None when it has none."""

    href: str
    """The link's target as written in the file, with its ``?query`` and ``#anchor``."""


def parse_code_target(href: str) -> str | None:
    """Return the dotted path a ``code:`` link names (empty when the link has no path), or None for any other link.

    Args:
        href: Link target to inspect; its scheme is matched case-insensitively.
    """
    scheme_match = SCHEME_PATTERN.match(href)
    if scheme_match is None or scheme_match.group(1).lower() != "code":
        return None
    return href[scheme_match.end() :].strip()


def is_empty_code_target(href: str) -> bool:
    """Return whether a link is a ``code:`` link with nothing after the scheme, such as ``code:``.

    Args:
        href: Link target to inspect; its scheme is matched case-insensitively.
    """
    return parse_code_target(href) == ""


def parse_body_ref(repo_path: str, href: str, line_number: int) -> Ref | CodeRef | SiblingRef | Problem | None:  # noqa: C901 - one classification by form, read as a table
    """Classify a link found in the text of a Markdown file.

    Returns a :class:`Ref` for a local link, a :class:`CodeRef` for a ``code:`` link, a :class:`SiblingRef` for a link
    to a sibling repo, whether or not the settings list it, a :class:`~docspecsite.problems.Problem` for a malformed or
    unsupported link, and None for web links and bare anchors.

    Args:
        repo_path: Path of the file holding the link, from the repo root. Relative hrefs are resolved against its
            directory, and problems are reported on it.
        href: Link target as written in the file (as :meth:`~docspecsite.markdown.MarkdownText.extract_links` returns
            it), with any ``?query`` and ``#anchor``.
        line_number: 1-based file line of the link, stored in the returned ref or problem; callers that only classify
            the link pass 0.
    """
    if href.strip() in ("", "#"):
        return Problem.from_repo_path(repo_path, line_number, "empty link target")
    scheme_match = SCHEME_PATTERN.match(href)
    if scheme_match:
        scheme_name = scheme_match.group(1).lower()
        if scheme_name in WEB_SCHEMES:
            return None
        if is_empty_code_target(href):
            return Problem.from_repo_path(repo_path, line_number, EMPTY_CODE_TARGET_MESSAGE)
        dotted_path = parse_code_target(href)
        if dotted_path is not None:
            return CodeRef(dotted_path, "body", line_number)
        if scheme_name == "web-api":
            return Problem.from_repo_path(
                repo_path, line_number, f"web-api: links cannot be resolved yet (no API schema): {href}"
            )
        return Problem.from_repo_path(repo_path, line_number, f"unsupported link scheme: {href}")
    path, _, anchor = href.partition("#")
    path = path.partition("?")[0]
    if path.startswith("/"):
        return Problem.from_repo_path(repo_path, line_number, f"use a relative link instead of {href}")
    if not path:
        if not anchor:
            return None
        return Ref(repo_path, "body", line_number, anchor)
    target = posixpath.normpath(posixpath.join(posixpath.dirname(repo_path), path))
    if target in ("..", "../..") or target.startswith("../../"):
        return Problem.from_repo_path(repo_path, line_number, OUTSIDE_REPO_MESSAGE.format(href=href))
    if target.startswith("../"):
        repo_name, _, sibling_path = target.removeprefix("../").partition("/")
        return SiblingRef(repo_name, sibling_path, line_number, anchor or None, href)
    return Ref(target, "body", line_number, anchor or None)


@dataclass(frozen=True)
class FrontMatterPath:
    """A path in a doc's front matter, as ``related`` or ``redirect_to`` give it, split into its doc path and anchor."""

    text: str
    """The path as written."""

    path: str
    """The normalized doc path relative to ``docs/`` that it names."""

    anchor_suffix: str
    """``#`` and the anchor; empty without one."""

    @classmethod
    def parse(cls, text: str) -> FrontMatterPath:
        """Return a front-matter path split into its parts.

        Args:
            text: Path relative to ``docs/`` with an optional ``#anchor``, as written.
        """
        path, sep, anchor = text.partition("#")
        return cls(text, posixpath.normpath(path), sep + anchor)


def list_front_matter_paths(front_matter: Mapping[str, object], key: str) -> list[str]:
    """Return the paths in a front-matter field that holds a path or a list of paths.

    Args:
        front_matter: Front matter of a doc whose ``key`` field is read; other fields are ignored.
        key: Field to read, e.g. ``related`` or ``redirect_to``; only string values (single or in a list) count, and a
            missing field gives none.
    """
    value = front_matter.get(key)
    values = value if isinstance(value, list) else [value]
    return [item for item in values if isinstance(item, str)]


class TextLinks:
    """The links of one Markdown text, such as the body of a doc, each classified by its form alone.

    Docs: architecture/docs-tooling.md#the-link-check
    """

    repo_path: str
    """See :meth:`__init__`."""

    markdown: MarkdownText
    """See :meth:`__init__`."""

    first_line_number: int
    """See :meth:`__init__`."""

    def __init__(self, repo_path: str, markdown: MarkdownText, first_line_number: int) -> None:
        """Hold a Markdown text whose links are collected.

        Args:
            repo_path: Path of the file holding the text, from the repo root. Relative links are resolved against its
                directory, and problems are reported on it.
            markdown: The text, without the file's front matter.
            first_line_number: 1-based line of the file where the text starts.
        """
        self.repo_path = repo_path
        self.markdown = markdown
        self.first_line_number = first_line_number

    @cached_property
    def _classified_links(self) -> tuple[Ref | CodeRef | SiblingRef | Problem | None, ...]:
        """The links in the text, in order, each classified by :func:`parse_body_ref` on first use."""
        return tuple(
            parse_body_ref(self.repo_path, link.target, self.first_line_number + link.line_number - 1)
            for link in self.markdown.extract_links()
        )

    def collect_local_refs(self) -> list[Ref]:
        """Return the links to files of the repository, in order."""
        return [link for link in self._classified_links if isinstance(link, Ref)]

    def collect_sibling_refs(self) -> list[SiblingRef]:
        """Return the links to sibling repos, in order, whether or not the settings list the repos."""
        return [link for link in self._classified_links if isinstance(link, SiblingRef)]

    def collect_code_refs(self) -> list[CodeRef]:
        """Return the ``code:`` links, in order."""
        return [link for link in self._classified_links if isinstance(link, CodeRef)]

    def collect_problems(self) -> list[Problem]:
        """Return the problems of the malformed and unsupported links, in order."""
        return [link for link in self._classified_links if isinstance(link, Problem)]


class DocLinks:
    """The links of one doc: its links to files, code elements and sibling repos, and the problems found in them."""

    # Constants
    FRONT_MATTER_LINE_NUMBER = 1
    """Line number given to front-matter links: the first line of the doc file, where the front matter starts."""

    FRONT_MATTER_LINK_FIELDS: tuple[RefKind, ...] = ("related", "redirect_to", "superseded_by")
    """Front-matter fields holding local links, in the order their links are collected."""

    # Arguments of __init__
    doc: Doc
    """See :meth:`__init__`."""

    def __init__(self, doc: Doc) -> None:
        """Hold a doc whose links are collected.

        Args:
            doc: Doc whose body links and front-matter link fields are read.
        """
        self.doc = doc

    @cached_property
    def body_links(self) -> TextLinks:
        """The links in the body of the doc."""
        return TextLinks(self.doc.repo_path, self.doc.body_markdown, self.doc.body_line)

    def build_front_matter_refs(self) -> list[Ref]:
        """Return the local links in the ``related``, ``redirect_to`` and ``superseded_by`` fields, by field.

        Only string values (single or in a list) count, and a doc without front matter gives none.
        """
        front_matter = self.doc.front_matter or {}
        front_matter_refs: list[Ref] = []
        for kind in self.FRONT_MATTER_LINK_FIELDS:
            for value in list_front_matter_paths(front_matter, kind):
                path, _, anchor = value.partition("#")
                target = posixpath.normpath(posixpath.join("docs", path))
                front_matter_refs.append(Ref(target, kind, self.FRONT_MATTER_LINE_NUMBER, anchor or None))
        return front_matter_refs

    def collect_outgoing_refs(self) -> tuple[list[Ref], list[Problem]]:
        """Return the local links of the doc and the problems found in its links.

        Body links come first, then front-matter links. Web links, ``code:`` links and links to
        sibling repos are not local links.
        """
        return (
            [*self.body_links.collect_local_refs(), *self.build_front_matter_refs()],
            self.body_links.collect_problems(),
        )

    def collect_code_refs(self) -> list[CodeRef]:
        """Return the code elements that the doc points at.

        Body ``code:`` links come first, in order, then the string entries of the front-matter ``code`` list.
        """
        code_refs = self.body_links.collect_code_refs()
        dotted_paths = make_string_tuple((self.doc.front_matter or {}).get("code"), strings_only=True)
        code_refs.extend(CodeRef(dotted_path, "code", self.FRONT_MATTER_LINE_NUMBER) for dotted_path in dotted_paths)
        return code_refs
