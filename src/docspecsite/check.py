"""The checks of a repository's docs.

They cover front matter, links, code links, status and milestone notes, titles, indexes, names and reserved paths.
The links, title and text of the Markdown files outside ``docs/`` that the settings list are checked too.

Docs: behavior/commands/check.md#requirements
Docs: architecture/docs-tooling.md
"""

import posixpath
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import nonmember
from functools import cached_property
from pathlib import Path, PurePosixPath

import griffe

from .choices import Choice
from .coderef import Codebase, CodeError
from .config import CheckProjectConfigFile, ConfigError, ProjectConfig, SiteRendererName
from .docs import (
    DIR_INDEX_NAME,
    DOC_SUFFIX,
    DOCS_DIR,
    CheckedFile,
    Doc,
    DocStatus,
    Priority,
    RoadmapField,
    derive_doc_path,
    is_dir_index,
    is_in_templates_dir,
    is_str_list,
    is_template,
    make_dir_index_path,
)
from .docset import DocSet
from .links import OUTSIDE_REPO_MESSAGE, DocLinks, Ref, SiblingRef, TextLinks
from .markdown import MarkdownText, SectionNote
from .problems import DocCheck, FileCheck, Problem
from .rules import (
    BODY_CHECKS_OPTION,
    CODE_LINKS_OPTION,
    INDEX_ENTRY_OPTION,
    RELATED_OWNERS_OPTION,
    IndexEntryRule,
)
from .schema import (
    FrontMatterValidator,
    describe_enum_problem,
    describe_milestone_problem,
    is_valid_status,
    make_status_edit_hint,
)
from .section_notes import MilestoneNoteKind, SectionNoteKinds, StatusNoteKind
from .settings import RelativeGlob
from .symlinks import DOCS_SYMLINK_RULE, DiskFiles, SymlinkFollower
from .text import NON_UTF8_NAME_MESSAGE, UnreadableTextError, is_utf8_name, read_text
from .text_checks import DocSizeCheck, DocumentTextBlockChecks, SummaryLengthCheck
from .urls import RESERVED_PATH_MESSAGE, map_reserved_owners
from .vocabulary import Vocabulary
from .warning_kinds import FAIL_ON_NO_WARNING, CheckSettings, WarningKindName


@dataclass(frozen=True)
class DocsDirectory:
    """A directory under ``docs/`` with the names of its children, as read from disk; no symlink is followed."""

    path: str
    """POSIX path of the directory relative to ``docs/``; empty for ``docs/`` itself."""

    dir_names: tuple[str, ...]
    """The names of its subdirectories that are not symlinks, sorted."""

    file_names: tuple[str, ...]
    """The names of its files that are not symlinks, sorted."""

    symlink_names: tuple[str, ...]
    """The names of its symlinks, whatever they lead to, sorted."""


class LinkCheck(DocCheck, FileCheck):
    """The check that the links of a doc or another Markdown file resolve.

    The heading anchors of the link targets are read once per run.

    Docs: behavior/commands/check.md#what-the-check-reports
    Docs: behavior/commands/check.md#links-to-a-sibling-repo
    Docs: architecture/docs-tooling.md#the-link-check
    """

    # Problem texts
    MISSING_HEADING_MESSAGE: str = 'no heading "#{anchor}" in {target}'

    MISSING_MESSAGE: str = "broken link: {target} does not exist"

    NOT_A_DOC_MESSAGE: str = '"{kind}" must be a doc (path relative to docs/): {target}'

    UNLISTED_SIBLING_HINT: str = (
        'to link to the sibling repo "{repo_name}", add it with its web address to "[sibling_repos]" in '
        '"docspecsite.toml"'
    )

    UNREADABLE_HEADINGS_MESSAGE: str = 'cannot check heading "#{anchor}": {target}: {error}'

    # Warning texts of links to sibling repos
    MISSING_SIBLING_HEADING_MESSAGE: str = 'no heading "#{anchor}" in sibling repo {repo_name}: {path}'

    MISSING_SIBLING_TARGET_MESSAGE: str = "not found in sibling repo {repo_name}: {path}"

    UNREADABLE_SIBLING_HEADINGS_MESSAGE: str = "cannot read in sibling repo {repo_name}: {path}: {error}"

    # State
    heading_anchors_by_target: dict[str, set[str]]
    """The heading anchors of the link targets read so far, by target path relative to the repository root."""

    # Arguments of __init__
    root: Path
    """See :meth:`__init__`."""

    sibling_repos: Mapping[str, str]
    """See :meth:`__init__`."""

    def __init__(self, root: Path, sibling_repos: Mapping[str, str]) -> None:
        """Prepare the check of the links of a repository's Markdown files.

        Args:
            root: Repository root under which link targets are looked up as files. The sibling repos lie beside it.
            sibling_repos: The ``[sibling_repos]`` setting, by the names of the repos' folders: the repos that the
                text of a file may link to.
        """
        self.root = root
        self.sibling_repos = sibling_repos
        self.heading_anchors_by_target = {}

    def check(self, doc: Doc) -> list[Problem]:
        """Check that the links of a doc resolve and return the problems found.

        The body links are checked by :meth:`check_file`. A front-matter link must lead to an existing doc, and its
        anchor to a heading of that doc.

        Args:
            doc: Working-tree doc whose links are checked.
        """
        return [
            *self.check_file(doc.checked_file),
            *self._find_local_problems(doc.repo_path, DocLinks(doc).build_front_matter_refs()),
        ]

    def check_file(self, checked_file: CheckedFile) -> list[Problem]:
        """Check that the links in the text of a file resolve and return the problems found.

        A missing target or heading anchor is a problem. Link targets are looked up as files under :attr:`root`, and
        anchors among the headings of the target files, read through :meth:`read_heading_anchors`. A link to a
        directory under ``docs/`` is a link to its ``index.md``. A link to a sibling repo is checked by
        :meth:`find_sibling_problem`. ``code:`` links are not looked up.

        Args:
            checked_file: Working-tree file whose links are checked, which may lie outside ``docs/``.
        """
        text_links = TextLinks(checked_file)
        problems = [
            *text_links.collect_problems(),
            *self._find_local_problems(checked_file.repo_path, text_links.collect_local_refs()),
        ]
        for sibling_ref in text_links.collect_sibling_refs():
            sibling_problem = self.find_sibling_problem(checked_file.repo_path, sibling_ref)
            if sibling_problem is not None:
                problems.append(sibling_problem)
        return problems

    def _find_local_problems(self, repo_path: str, refs: Sequence[Ref]) -> list[Problem]:
        """Return what is wrong with the targets of a file's local links.

        Args:
            repo_path: Path of the file holding the links, from the repo root.
            refs: Local links of the file, from its text or its front matter.
        """
        problems: list[Problem] = []
        for ref in refs:
            message = self.describe_problem(ref)
            if message is not None:
                problems.append(Problem.from_repo_path(repo_path, ref.line_number, message))
        return problems

    def find_sibling_problem(self, repo_path: str, ref: SiblingRef) -> Problem | None:
        """Return what is wrong with a link to a sibling repo, or None when nothing is.

        A link to a repo that the settings do not list is a problem. In a listed repo, a missing target, a missing
        heading or a file whose headings cannot be read is a warning.

        Args:
            repo_path: Path of the file holding the link, from the repo root.
            ref: Link of the file's text to a sibling repo.
        """
        if ref.repo_name not in self.sibling_repos:
            return Problem.from_repo_path(
                repo_path,
                ref.line_number,
                OUTSIDE_REPO_MESSAGE.format(href=ref.href),
                hint=self.UNLISTED_SIBLING_HINT.format(repo_name=ref.repo_name),
            )
        message = self.describe_sibling_target_problem(ref)
        if message is None:
            return None
        return Problem.from_repo_path(repo_path, ref.line_number, message, kind_name=WarningKindName.SIBLING_TARGET)

    def describe_sibling_target_problem(self, ref: SiblingRef) -> str | None:
        """Return the warning message of a link to a listed sibling repo, or None when nothing is wrong.

        The message says that the target is missing, that it has no heading for the link's anchor, or that its headings
        cannot be read. Nothing is looked up, and the result is None, when the repo is not cloned beside :attr:`root`.
        Only the anchor of a link to a Markdown file is looked up. Symlinks are followed wherever they lead.

        Docs: architecture/history.md#links-to-sibling-repos

        Args:
            ref: Link of a file's text to a sibling repo that the settings list.
        """
        if not (self.root / f"../{ref.repo_name}").is_dir():
            return None
        target = f"../{ref.repo_name}/{ref.path}"
        target_path = self.root / target
        if not target_path.exists():
            return self.MISSING_SIBLING_TARGET_MESSAGE.format(repo_name=ref.repo_name, path=ref.path)
        if not ref.anchor or not ref.path.endswith(DOC_SUFFIX) or not target_path.is_file():
            return None
        try:
            heading_anchors = self.read_heading_anchors(target)
        except UnreadableTextError as error:
            return self.UNREADABLE_SIBLING_HEADINGS_MESSAGE.format(repo_name=ref.repo_name, path=ref.path, error=error)
        if ref.anchor not in heading_anchors:
            return self.MISSING_SIBLING_HEADING_MESSAGE.format(
                anchor=ref.anchor, repo_name=ref.repo_name, path=ref.path
            )
        return None

    def describe_problem(self, ref: Ref) -> str | None:
        """Return the problem message of a local link; None when it resolves.

        The anchor is looked up in a link to a Markdown file, under ``docs/`` or not, and to a directory with an index
        under ``docs/``.

        Args:
            ref: Link of a file, from its text or its front matter.
        """
        target_path = self.root / ref.target
        if not target_path.exists():
            return self.MISSING_MESSAGE.format(target=ref.target)
        is_markdown_target = ref.target.endswith(DOC_SUFFIX) and target_path.is_file()
        if not ref.is_body and not (is_markdown_target and ref.target.startswith(DOCS_DIR)):
            return self.NOT_A_DOC_MESSAGE.format(kind=ref.kind, target=ref.target)
        if not ref.anchor:
            return None
        anchor_target = ref.target if is_markdown_target else self.find_dir_index(ref.target)
        if anchor_target is None:
            return None
        try:
            heading_anchors = self.read_heading_anchors(anchor_target)
        except UnreadableTextError as error:
            return self.UNREADABLE_HEADINGS_MESSAGE.format(anchor=ref.anchor, target=anchor_target, error=error)
        if ref.anchor not in heading_anchors:
            return self.MISSING_HEADING_MESSAGE.format(anchor=ref.anchor, target=anchor_target)
        return None

    def find_dir_index(self, target: str) -> str | None:
        """Return the repo path of the ``index.md`` a link to a directory under ``docs/`` leads to.

        Args:
            target: Existing link target, a normalized repo path.

        Returns:
            The index's path; None when the target is no directory under ``docs/`` (``docs/`` itself counts) or has
            no ``index.md``.
        """
        index_target = posixpath.join(target, DIR_INDEX_NAME)
        if not index_target.startswith(DOCS_DIR) or not (self.root / index_target).is_file():
            return None
        return index_target

    def read_heading_anchors(self, target: str) -> set[str]:
        """Return the heading anchors of a link target's text, read from the file once per target.

        The anchors are kept in :attr:`heading_anchors_by_target`, so each file is read once.

        Args:
            target: Path of an existing Markdown file relative to the repository root.

        Raises:
            UnreadableTextError: The file cannot be read or is not valid UTF-8.
        """
        if target not in self.heading_anchors_by_target:
            target_text = MarkdownText(read_text(self.root / target))
            self.heading_anchors_by_target[target] = target_text.collect_heading_anchors()
        return self.heading_anchors_by_target[target]


class CodeLinkCheck(DocCheck):
    """The check that a doc's code links name public elements of the loaded code."""

    # Arguments of __init__
    codebase: Codebase
    """See :meth:`__init__`."""

    def __init__(self, codebase: Codebase) -> None:
        """Prepare the check of the code links of docs.

        Args:
            codebase: Loaded project code the code links are looked up in.
        """
        self.codebase = codebase

    def check(self, doc: Doc) -> list[Problem]:
        """Check that the code links of a doc name public code elements and return the problems.

        Both ``code:`` links in the body and entries of the ``code`` front-matter field are checked. A doc whose rule
        set has ``code_links = "unchecked"`` gets no problem.

        Docs: behavior/layers-and-doc-kinds.md#the-rule-options

        Args:
            doc: Working-tree doc whose code links are looked up in :attr:`codebase`.
        """
        if not doc.get_rule(CODE_LINKS_OPTION).should_report_unknown_links:
            return []
        problems: list[Problem] = []
        for ref in DocLinks(doc).collect_code_refs():
            if self.codebase.index.get(ref.dotted_path) is not None:
                continue
            if ref.is_body:
                message = f"code: link to unknown code element: {ref.dotted_path}"
            else:
                message = f'"code" entry is not a code element: {ref.dotted_path}'
            problems.append(Problem(doc.path, ref.line_number, message))
        return problems


class StatusNoteCheck(DocCheck):
    """The check that a doc's ``status`` and the status notes of its sections agree.

    Docs: behavior/status-notes.md#requirements
    """

    note_kinds: SectionNoteKinds
    """See :meth:`__init__`."""

    def __init__(self, note_kinds: SectionNoteKinds) -> None:
        """Prepare the check of status notes.

        Args:
            note_kinds: The project's kinds of section notes, which tell the status notes.
        """
        self.note_kinds = note_kinds

    def check(self, doc: Doc) -> list[Problem]:
        """Check that a doc's status notes agree with its ``status`` and return the problems found.

        A doc whose ``status`` the front-matter check rejects is not checked. Every heading but the title, the doc's
        first level-1 heading (``#`` or underlined with ``===``), opens a section of its own, up to the next heading
        of any level. A status note under the title is a problem and gives no status. Each section may have one status
        note, the first by line; each later one is a problem whose status still counts as given. A section status note
        is a problem in a doc with a single status, when its status is not listed, or when it gives the doc's first
        status. Each listed value after the first must be given by a status note. The full rules are the project's
        requirement DSR-46. A doc without a build status is not checked either: its status notes are ordinary
        notes.

        Docs: behavior/status-notes.md#requirements
        Docs: behavior/docs-format.md#docs-without-a-build-status

        Args:
            doc: Parsed doc whose ``status`` and body are compared; problems are located in its file.
        """
        if not doc.status.is_build_tracked or not is_valid_status(doc.status):
            return []
        return DocStatusNotes(doc, self.note_kinds).find_problems()


class DocStatusNotes:
    """The status notes of one doc with a valid ``status``, holding the problems of the rules they break."""

    # Found so far
    given_statuses: set[str]
    """The statuses the section status notes found so far give, later notes of a section included."""

    problems: list[Problem]
    """Problems found so far, in the order they were found."""

    status_kind_by_heading_line: dict[int, StatusNoteKind]
    """The kind of the status note of each section found so far that has one, by the line of the section's
    heading."""

    # Arguments of __init__
    doc: Doc
    """See :meth:`__init__`."""

    note_kinds: SectionNoteKinds
    """See :meth:`__init__`."""

    def __init__(self, doc: Doc, note_kinds: SectionNoteKinds) -> None:
        """Prepare the check of a doc's status notes.

        Args:
            doc: Doc with a valid ``status`` whose body holds the notes; problems are located in its file.
            note_kinds: The project's kinds of section notes, which tell the status notes.
        """
        self.doc = doc
        self.note_kinds = note_kinds
        self.given_statuses = set()
        self.problems = []
        self.status_kind_by_heading_line = {}

    def find_problems(self) -> list[Problem]:
        """Return the problems of the doc's status notes, as described in :meth:`StatusNoteCheck.check`.

        A check covers one doc once: call this a single time per :class:`DocStatusNotes`.
        """
        for note in self.doc.body_markdown.get_section_notes():
            kind = self.note_kinds.kinds_by_label.get(note.label)
            if isinstance(kind, StatusNoteKind):
                self.check_status_note(note, kind)
        self.check_listed_statuses()
        return self.problems

    def check_status_note(self, note: SectionNote, kind: StatusNoteKind) -> None:
        """Record the status a status note gives and a problem when it breaks a rule.

        A status note under the title gives no status. A later status note of a section gives only the problem of a
        second status note, but its status still counts as given.

        Args:
            note: The status note, in document order.
            kind: The status note kind of the note's label.
        """
        if note.is_title:
            message = f'{self.describe_note(kind)} right under the doc\'s title "{note.heading.first_line}"'
            self.report(message, 'set the doc\'s "status" instead', note)
            return
        self.given_statuses.add(kind.status)
        # Notes are grouped into sections by their heading's line. The first note of a section by line is its status
        # note; a later one is a problem of its own, but its status still counts as given (above).
        section_kind = self.status_kind_by_heading_line.get(note.heading.line_number)
        if section_kind is not None:
            message = (
                f'{self.describe_note(kind)} in the section "{note.heading.first_line}", '
                f"which already has the {self.describe_note(section_kind)}"
            )
            self.report(message, f'keep one status note in the section "{note.heading.first_line}"', note)
            return
        self.status_kind_by_heading_line[note.heading.line_number] = kind
        self.check_section_status(note, kind)

    def check_section_status(self, note: SectionNote, kind: StatusNoteKind) -> None:
        """Record a problem unless a section's status note gives a listed status other than the doc's first one.

        Args:
            note: The section's status note.
            kind: The status note kind of the note's label.
        """
        status = self.doc.status
        removal_hint = f'remove the status note from the section "{note.heading.first_line}"'
        added_status = status.add_value(kind.status)
        addition_hint = make_status_edit_hint(f'add "{kind.status}" to', added_status)
        if status.is_single:
            message = f'{self.describe_note(kind)} in a doc with the single status "{status.values[0]}"'
            hint = f"{addition_hint}, or {removal_hint}" if is_valid_status(added_status) else removal_hint
            self.report(message, hint, note)
            return
        if kind.status not in status.values:
            message = f'{self.describe_note(kind)} in a doc whose "status" is "{status.format_yaml()}"'
            self.report(message, f"{addition_hint}, or {removal_hint}", note)
            return
        if kind.status != status.values[0]:
            return
        message = (
            f'{self.describe_note(kind)} gives the status the section "{note.heading.first_line}" already has '
            f'from "status: {status.format_yaml()}"'
        )
        self.report(
            message, f'remove the "{kind.label}" status note from the section "{note.heading.first_line}"', note
        )

    def check_listed_statuses(self) -> None:
        """Record a problem for each value of a status list after the first that no section status note gives."""
        status = self.doc.status
        for value in status.values[1:]:
            if value in self.given_statuses:
                continue
            kind = self.note_kinds.status_note_kinds_by_status[value]
            message = f'"{value}" is in "status", but no section has a "{kind.label}" status note'
            addition_hint = f'add a "{kind.markdown}" status note to a section'
            removal_hint = make_status_edit_hint(f'remove "{value}" from', status.remove_value(value))
            self.report(message, f"{addition_hint}, or {removal_hint}")

    def report(self, message: str, hint: str, note: SectionNote | None = None) -> None:
        """Record a problem of the doc.

        Args:
            message: What is wrong, for the user.
            hint: How to fix this particular case.
            note: Section note the problem is about, whose line in the doc's file it is reported on; None for line 1.
        """
        line_number = self.doc.checked_file.get_file_line_number(note.line_number) if note is not None else 1
        self.problems.append(Problem(self.doc.path, line_number, message, hint=hint))

    @staticmethod
    def describe_note(kind: StatusNoteKind) -> str:
        """Return how problems name a status note: its label and the status it gives.

        Args:
            kind: The status note kind to name.
        """
        return f'status note "{kind.label}" ("{kind.status}")'


class MilestoneNoteCheck(DocCheck):
    """The check that the milestone notes of a doc's sections name known milestones and priorities.

    Docs: behavior/status-notes.md#requirements
    Docs: architecture/statuses.md#statuses-and-status-notes
    """

    note_kinds: SectionNoteKinds
    """See :meth:`__init__`."""

    vocab: Vocabulary
    """See :meth:`__init__`."""

    def __init__(self, note_kinds: SectionNoteKinds, vocab: Vocabulary) -> None:
        """Prepare the check of milestone notes.

        Args:
            note_kinds: The project's kinds of section notes, which tell the milestone notes.
            vocab: Milestones that the notes may name.
        """
        self.note_kinds = note_kinds
        self.vocab = vocab

    def check(self, doc: Doc) -> list[Problem]:
        """Return a problem for each unknown milestone and priority in a doc's milestone notes, on the note's line.

        The doc's ``status`` may be invalid. A doc without a build status has no milestone notes.

        Args:
            doc: Parsed doc whose section notes are checked. The problems are located in its file.
        """
        problems: list[Problem] = []
        for note in self.note_kinds.list_milestone_notes(doc):
            messages = [describe_milestone_problem(MilestoneNoteKind.get_milestone(note), self.vocab)]
            priority = MilestoneNoteKind.get_priority(note)
            if priority is not None:
                messages.append(describe_enum_problem(RoadmapField.PRIORITY, priority, Priority))
            line_number = doc.checked_file.get_file_line_number(note.line_number)
            problems.extend(Problem(doc.path, line_number, message) for message in messages if message is not None)
        return problems


class TitleCheck(DocCheck, FileCheck):
    """The check that a Markdown file, such as a doc, starts with its title and has no other level-1 heading.

    Docs: behavior/docs-format.md#requirements
    Docs: architecture/statuses.md#statuses-and-status-notes
    """

    # Constants
    NOT_TITLE_MESSAGE: str = "the file does not start with its title heading"

    def check(self, doc: Doc) -> list[Problem]:
        """Check a doc's title with :meth:`check_file` and return the problems found.

        A doc whose front matter is missing or does not load is not checked: it already has a problem. Neither is a doc
        whose rule set has ``body_checks = false``.

        Docs: behavior/layers-and-doc-kinds.md#the-rule-options

        Args:
            doc: Parsed doc whose body is checked. Its front matter's ``title`` is offered as the heading of a doc
                without one.
        """
        if doc.front_matter is None or not doc.get_rule(BODY_CHECKS_OPTION):
            return []
        return self.check_file(doc.checked_file)

    def check_file(self, checked_file: CheckedFile) -> list[Problem]:
        """Check a file's title, whatever its front matter, and return the problems found.

        The title is the file's first level-1 heading in either style. Only blank lines may come between the front
        matter and the title: any other line before it (also an HTML comment or a link reference definition) is a
        problem on the line where that text starts. A file without a title is a problem on that line too, or on the
        file's first line when the text is blank. Each later level-1 heading is a problem on its line. The full rules
        are the project's requirement DSR-52.

        Docs: behavior/docs-format.md#requirements

        Args:
            checked_file: File whose text is checked. The problems are located in it.
        """
        text = checked_file.markdown
        title = text.get_title()
        problems: list[Problem] = []
        # Lines, not tokens: markdown-it makes no token of a link reference definition.
        text_line_number = next(
            (number for number, line in enumerate(text.source_lines, start=1) if line.strip()), None
        )
        if title is None:
            line_number = checked_file.get_file_line_number(text_line_number) if text_line_number is not None else 1
            problems.append(
                Problem.from_repo_path(
                    checked_file.repo_path,
                    line_number,
                    self.NOT_TITLE_MESSAGE,
                    hint=self.make_add_hint(checked_file),
                )
            )
        # An underlined title starts at a line of Unicode spaces right above it, so its text can come after its line.
        elif text_line_number is not None and text_line_number < title.line_number:
            problems.append(
                Problem.from_repo_path(
                    checked_file.repo_path,
                    checked_file.get_file_line_number(text_line_number),
                    self.NOT_TITLE_MESSAGE,
                    hint=f'move this text below "{title.first_line}", or remove it',
                )
            )
        for heading in text.get_level_one_headings():
            if heading == title:
                continue
            message = f'"{heading.first_line}" is a second level-1 heading, while a file has only one, its title'
            problems.append(
                Problem.from_repo_path(
                    checked_file.repo_path,
                    checked_file.get_file_line_number(heading.line_number),
                    message,
                    hint=f'write it as "## {heading.content}"',
                )
            )
        return problems

    @staticmethod
    def make_add_hint(checked_file: CheckedFile) -> str:
        """Return the hint for a file without a title: add one, with the title the file offers when it has one.

        Args:
            checked_file: File with no title heading.
        """
        if checked_file.offered_title:
            return f'add the title "# {checked_file.offered_title}" right after the front matter'
        return 'add a "#" title heading at the top, after any front matter'


class RelatedOwnersCheck(DocCheck):
    """The check that a doc whose rule set has ``related_owners`` names a current doc whose rules it gives cases for.

    Such a doc names a doc of one of those layers in ``related``. A doc without a build status that it names, such as a
    glossary, may stay there but does not count.

    Docs: behavior/docs-format.md#docs-without-a-build-status
    Docs: behavior/commands/check.md#docs-without-a-build-status
    Docs: behavior/layers-and-doc-kinds.md#the-rule-options
    Docs: architecture/statuses.md#statuses-and-status-notes
    """

    # Messages
    NO_CURRENT_OWNER_MESSAGE = (
        '"related" names no {layers} doc with a build status that is neither deprecated nor redirect'
    )
    ADD_OWNERS_HINT = 'add to "related" the {layers} docs whose rules this doc gives cases for'

    # Arguments of __init__
    doc_set: DocSet
    """See :meth:`__init__`."""

    def __init__(self, doc_set: DocSet) -> None:
        """Prepare the check of the ``related`` lists of docs.

        Args:
            doc_set: The loaded docs, in which the docs that a ``related`` list names are looked up.
        """
        self.doc_set = doc_set

    def check(self, doc: Doc) -> list[Problem]:
        """Return the problems of a doc's ``related`` list: one if it names no current doc it gives cases for.

        Only a doc whose rule set lists layers in ``related_owners`` is checked. An ``index.md``, a ``deprecated`` or
        ``redirect`` doc and a doc without a ``related`` list of strings are not. A ``related`` entry counts when it
        names a doc of the loaded docs in one of those layers that has a build status and is neither ``deprecated``
        nor ``redirect``. The problem is on the doc's first line.

        Args:
            doc: Parsed doc whose ``related`` list is checked.
        """
        owner_layers = doc.get_rule(RELATED_OWNERS_OPTION)
        related = (doc.front_matter or {}).get("related")
        if not owner_layers or doc.status.is_retired or is_dir_index(doc.path) or not is_str_list(related):
            return []
        if any(not owner.status.is_retired for owner in self.find_named_owners(doc, owner_layers)):
            return []
        layers = " or ".join(owner_layers)
        return [
            Problem(
                doc.path,
                1,
                self.NO_CURRENT_OWNER_MESSAGE.format(layers=layers),
                hint=self.ADD_OWNERS_HINT.format(layers=layers),
            )
        ]

    def find_named_owners(self, doc: Doc, owner_layers: tuple[str, ...]) -> list[Doc]:
        """Return the docs with a build status of the given layers that a doc's ``related`` list names, in list order.

        An entry is read as the link check reads it. One that names no doc of :attr:`doc_set`, or a doc without a build
        status, is left out.

        Args:
            doc: Doc whose ``related`` list is read.
            owner_layers: Layers whose docs are kept.
        """
        owners: list[Doc] = []
        for ref in DocLinks(doc).build_front_matter_refs():
            path = derive_doc_path(ref.target) if ref.kind == "related" else None
            owner = self.doc_set.by_path.get(path) if path is not None else None
            if owner is not None and owner.status.is_build_tracked and owner.rules.layer in owner_layers:
                owners.append(owner)
        return owners


class OutsideFilesCheck:
    """The check of the listed outside files: the Markdown files outside ``docs/`` that ``files_outside_docs`` lists.

    Docs: behavior/commands/check.md#files-outside-docs
    Docs: architecture/check-warnings.md#listed-outside-files
    """

    WILDCARD_CHARACTERS: tuple[str, ...] = ("*", "?", "[")
    """The characters that make an entry a pattern instead of the path of one file."""

    # Problem texts
    NO_FILE_HINT: str = (
        'name a Markdown file outside "docs/", or use a wildcard for the files of a folder, as in "tools/**/*.md"'
    )

    NO_FILE_MESSAGE: str = 'check.files_outside_docs[{index}]: "{entry}" gives no file to check'

    # Arguments of __init__
    root: Path
    """See :meth:`__init__`."""

    path_globs: Sequence[RelativeGlob]
    """See :meth:`__init__`."""

    file_checks: Sequence[FileCheck]
    """See :meth:`__init__`."""

    def __init__(self, root: Path, path_globs: Sequence[RelativeGlob], file_checks: Sequence[FileCheck]) -> None:
        """Prepare the check of a repository's listed outside files.

        Args:
            root: Repository root that the globs are relative to.
            path_globs: The ``files_outside_docs`` setting.
            file_checks: The checks to run on each file.
        """
        self.root = root
        self.path_globs = path_globs
        self.file_checks = file_checks

    def check_files(self) -> list[Problem]:
        """Run each file check on each listed outside file and return the problems, with those of the entries.

        A file that several entries give is checked once. The entries are checked by :meth:`check_entry`.
        """
        problems: list[Problem] = []
        repo_paths: set[str] = set()
        for index, path_glob in enumerate(self.path_globs):
            entry_repo_paths = self.find_file_paths(path_glob)
            problems.extend(self.check_entry(index, path_glob, entry_repo_paths))
            repo_paths |= entry_repo_paths
        for repo_path in sorted(repo_paths):
            problems.extend(self.check_file(repo_path))
        return problems

    def check_entry(self, index: int, path_glob: RelativeGlob, repo_paths: set[str]) -> list[Problem]:
        """Return the problems of one entry: one on the settings file if it has no wildcard and gives no file.

        Args:
            index: 0-based place of the entry in ``files_outside_docs``.
            path_glob: The entry.
            repo_paths: The files that the entry gives, as :meth:`find_file_paths` returns them.
        """
        if repo_paths or self.has_wildcard(path_glob):
            return []
        return [
            Problem(
                ProjectConfig.CONFIG_FILE,
                None,
                self.NO_FILE_MESSAGE.format(index=index, entry=path_glob),
                under_docs=False,
                hint=self.NO_FILE_HINT,
            )
        ]

    def check_file(self, repo_path: str) -> list[Problem]:
        """Run each file check on one file and return the problems.

        A file that cannot be read is one problem on it.

        Args:
            repo_path: Path of the file from the repo root.
        """
        try:
            text = read_text(self.root / repo_path)
        except UnreadableTextError as error:
            return [Problem.from_repo_path(repo_path, None, str(error))]
        checked_file = CheckedFile.from_text(repo_path, text)
        problems: list[Problem] = []
        for file_check in self.file_checks:
            problems.extend(file_check.check_file(checked_file))
        return problems

    def find_file_paths(self, path_glob: RelativeGlob) -> set[str]:
        """Return the paths from the repo root of the files to check that one entry gives.

        A symlink counts when it leads to a file or to nothing. Folders, other files and paths below ``docs/`` are left
        out.

        Args:
            path_glob: The entry of ``files_outside_docs``.
        """
        if path_glob == ".":
            return set()  # not searched for: it names only the root folder, and Path.glob raises on it
        root = self.root.resolve()
        repo_paths: set[str] = set()
        for path in root.glob(path_glob):
            repo_path = path.relative_to(root).as_posix()
            if repo_path.endswith(DOC_SUFFIX) and not repo_path.startswith(DOCS_DIR) and not path.is_dir():
                repo_paths.add(repo_path)
        return repo_paths

    @classmethod
    def has_wildcard(cls, path_glob: RelativeGlob) -> bool:
        """Return whether an entry has a wildcard, so that it may give no file without a problem.

        Args:
            path_glob: The entry of ``files_outside_docs``.
        """
        return any(character in path_glob for character in cls.WILDCARD_CHARACTERS)


class OptionalCheck(Choice):
    """A check that runs only when asked for by name."""

    KIND = nonmember("optional check")

    CODE = "code"
    """The references in the code's docstrings: ``Docs:`` lines, roles and ``code:`` links."""


class Checker:
    """The docs checks of a repository's working tree, with its settings, docs, vocabulary and code loaded once."""

    # Checked content
    CHILDREN_HEADING = "Docs in this folder"
    """Heading of the section of an index that lists its directory's children."""

    FORBIDDEN_NAME_CHARACTERS = ("#", "%", "?")
    """Characters a file or directory name under ``docs/`` must not contain."""

    # Problem texts
    FORBIDDEN_NAME_MESSAGE = 'name contains "#", "%" or "?", which break links to the rendered page'

    KIND_CONFLICT_HINT: str = "change a match glob or give one kind a higher priority"

    KIND_CONFLICT_MESSAGE: str = (
        "doc_kinds.{first_kind} and doc_kinds.{second_kind} set {option} to {first_value} and {second_value} for {path}"
    )

    SYMLINK_HINT: str = (
        "link to the doc in the text instead, move the file to the symlink's place and put a symlink at the file's "
        "old place, or remove the symlink"
    )

    SYMLINK_MESSAGE: str = 'symlink to "{target}": {rule}'

    UNKNOWN_CODE_COMPONENT_MESSAGE = (
        '"code_components" of "{key}" has an unknown component: "{component}" (add it to architecture/components.md)'
    )

    # State
    loading_problems: list[Problem]
    """The problems found so far while loading the docs and the code."""

    # Arguments of __init__
    root: Path
    """See :meth:`__init__`."""

    def __init__(self, root: Path) -> None:
        """Prepare the checks of a repository; the settings, docs, vocabulary and code are loaded on first use.

        Invalid settings in ``docspecsite.toml``, docs that cannot be read and code that fails to load become
        problems of :meth:`run` instead of errors.

        Args:
            root: Repository root whose working-tree docs, ``docspecsite.toml`` and code are checked.
        """
        self.root = root
        self.loading_problems = []

    @cached_property
    def config(self) -> CheckProjectConfigFile:
        """The project settings, with the ``[check]`` table, read from ``docspecsite.toml`` on first use.

        Raises:
            ConfigError: A setting is invalid or unknown, or the file cannot be read or is not valid TOML.
        """
        return CheckProjectConfigFile.from_root(self.root)

    @property
    def check_settings(self) -> CheckSettings:
        """The settings that only the check has (``[check]``).

        Docs: architecture/check-warnings.md#settings

        Raises:
            ConfigError: The settings are invalid.
        """
        return self.config.check

    @cached_property
    def doc_set(self) -> DocSet:
        """The working-tree docs.

        Each doc that cannot be read is left out, and recorded as a problem on it.

        Raises:
            ConfigError: The settings are invalid.
        """
        doc_set = DocSet.load(self.root, self.config.resolver)
        self.loading_problems.extend(
            Problem(path, None, str(error)) for path, error in doc_set.read_errors_by_path.items()
        )
        return doc_set

    @cached_property
    def docs_tree(self) -> list[DocsDirectory]:
        """The directories under ``docs/`` with their children's names, read from disk once.

        The index, name and symlink checks share it. The directories come sorted by path, ``docs/`` itself first.
        Symlinks are not followed, as for the docs themselves: a symlink, also one to a directory, is listed among
        the symlinks of its parent. A directory that cannot be read has an entry with no children, ``docs/`` too when
        it is missing.
        """
        docs_dir = self.root / "docs"
        tree: list[DocsDirectory] = []

        def make_path(directory: Path) -> str:
            path = directory.relative_to(docs_dir).as_posix()
            return "" if path == "." else path

        def add_unreadable(error: OSError) -> None:
            tree.append(DocsDirectory(make_path(Path(error.filename)), (), (), ()))

        # Path.walk lists a symlink to a directory among the files, and does not enter it.
        for directory, dir_names, file_names in docs_dir.walk(on_error=add_unreadable):
            symlink_names = {name for name in file_names if (directory / name).is_symlink()}
            tree.append(
                DocsDirectory(
                    make_path(directory),
                    tuple(sorted(dir_names)),
                    tuple(sorted(set(file_names) - symlink_names)),
                    tuple(sorted(symlink_names)),
                )
            )
        return sorted(tree, key=lambda docs_directory: docs_directory.path)

    @cached_property
    def vocabulary(self) -> Vocabulary:
        """The vocabulary the front matter is validated against."""
        return Vocabulary.load(self.root)

    @cached_property
    def front_matter_validator(self) -> FrontMatterValidator:
        """The validator of the docs' front matter, against the vocabulary and the ADR prefixes of the settings.

        Raises:
            ConfigError: The settings are invalid.
        """
        return FrontMatterValidator(self.vocabulary, self.config.adr_prefixes, self.config.resolver.layers)

    @cached_property
    def link_check(self) -> LinkCheck:
        """The check of the links of the docs and of the listed files outside ``docs/``.

        It reads the heading anchors of each target once for all checks.
        """
        return LinkCheck(self.root, self.config.sibling_repos)

    @cached_property
    def section_note_kinds(self) -> SectionNoteKinds:
        """The kinds of section notes of the project, with its status note texts.

        Raises:
            ConfigError: The settings are invalid.
        """
        return SectionNoteKinds.from_config(self.config)

    @cached_property
    def codebase(self) -> Codebase | None:
        """The project code, or None when the code failed to load.

        A code failure is recorded.

        Docs: behavior/commands/index.md#code-that-cannot-be-loaded

        Raises:
            ConfigError: The settings are invalid.
        """
        try:
            return Codebase.load(self.root, self.config)
        except (CodeError, griffe.GriffeError) as error:
            self.loading_problems.append(self.make_code_problem(error))
            return None

    @staticmethod
    def make_code_problem(error: CodeError | griffe.GriffeError) -> Problem:
        """Return the problem for code that cannot be loaded or read.

        Args:
            error: Failure from loading the code or reading its ``Docs:`` lines; a
                :exc:`~docspecsite.coderef.CodeError` names the file.
        """
        file = error.file if isinstance(error, CodeError) else None
        return Problem(file or "(code)", None, f"cannot load code: {error}", under_docs=False)

    def make_doc_checks(self) -> list[DocCheck]:
        """Return the checks of single docs available for the loaded settings and code.

        The front matter, the links, the status and milestone notes, the titles and the ``related`` lists of docs
        without a build status are always checked. The lengths of lines, table cells, doc files and summaries against
        the limits of the settings, the sentences of long lines and parentheses inside others are checked for each of
        their warning kinds that the settings do not turn off. The code links are checked only when the code is loaded.

        Docs: architecture/check-warnings.md#the-text-checks
        """
        check_settings = self.check_settings
        doc_checks: list[DocCheck] = [
            self.front_matter_validator,
            self.link_check,
            StatusNoteCheck(self.section_note_kinds),
            MilestoneNoteCheck(self.section_note_kinds, self.vocabulary),
            TitleCheck(),
            RelatedOwnersCheck(self.doc_set),
        ]
        text_block_checks = DocumentTextBlockChecks(check_settings)
        if text_block_checks.parts:
            doc_checks.append(text_block_checks)
        if not check_settings.is_kind_off(WarningKindName.DOC_SIZE):
            doc_checks.append(DocSizeCheck(check_settings.get_limit(WarningKindName.DOC_SIZE)))
        if not check_settings.is_kind_off(WarningKindName.SUMMARY_LENGTH):
            doc_checks.append(SummaryLengthCheck(check_settings.get_limit(WarningKindName.SUMMARY_LENGTH)))
        if self.codebase is not None:
            doc_checks.append(CodeLinkCheck(self.codebase))
        return doc_checks

    def run(self, optional_checks: frozenset[OptionalCheck] = frozenset()) -> list[Problem]:
        """Run all checks of the docs and return the problems found, sorted and without duplicates, warnings last.

        When ``docspecsite.toml`` has invalid settings, return only its problems, one per invalid setting, and check no
        doc. Each warning gets its kind's level, and the warnings at level 0 or on a file their kind is off for are left
        out. Of problems that differ only in their hints, the first found is kept.

        The checks cover front matter, links and their heading anchors, status and milestone notes, titles, directory
        indexes, file names, symlinks, reserved paths, links from the code, the links, title and text of the listed
        files outside ``docs/``, and the settings. The full list is the project's requirements DSR-20 and DSR-59.
        A doc whose name is not valid UTF-8 gets only the problem with its name.
        The references in the docstrings (``Docs:`` lines, roles and ``code:`` links) are checked only when
        ``optional_checks`` has :attr:`OptionalCheck.CODE`, by :meth:`check_code_references`.

        Docs: behavior/commands/check.md#requirements
        Docs: architecture/check-warnings.md#the-level-step-and-the-pass-or-fail-decision

        Args:
            optional_checks: The optional checks to run as well.
        """
        try:
            check_settings = self.check_settings
        except ConfigError as error:
            # The docs would be checked against settings the project did not write, so none is checked.
            return [Problem(ProjectConfig.CONFIG_FILE, None, message, under_docs=False) for message in error.problems]
        doc_checks = self.make_doc_checks()
        # make_doc_checks has loaded the docs, which this needs.
        problems = self.check_kind_conflicts()
        for doc in self.doc_set:
            if not is_utf8_name(doc.path):
                continue  # its name is a problem of its own, and no link can name it
            for doc_check in doc_checks:
                problems.extend(doc_check.check(doc))
        problems.extend(self.check_indexes())
        problems.extend(self.check_names())
        problems.extend(self.check_symlinks())
        problems.extend(self.check_reserved_paths())
        problems.extend(self.check_code_components())
        problems.extend(
            OutsideFilesCheck(
                self.root,
                check_settings.files_outside_docs,
                [doc_check for doc_check in doc_checks if isinstance(doc_check, FileCheck)],
            ).check_files()
        )
        try:
            if OptionalCheck.CODE in optional_checks:
                problems.extend(self.check_code_references())
        except (CodeError, griffe.GriffeError) as error:
            problems.append(self.make_code_problem(error))
        # Read last: the checks above load the docs and the code, which records their problems.
        problems.extend(self.loading_problems)
        return sorted(
            dict.fromkeys(self._resolve_levels(problems, check_settings)),
            key=lambda p: (p.is_warning, p),
        )

    @staticmethod
    def _resolve_levels(problems: list[Problem], check_settings: CheckSettings) -> list[Problem]:
        """Return the problems with each warning at its kind's effective level, without those of turned-off kinds.

        A kind is off for every file at level 0, and else for the files that its ``off_for_paths`` setting matches.

        Args:
            problems: The problems and warnings of a run; the warnings' levels are not resolved yet.
            check_settings: The settings that give each kind's effective level and the paths it is off for.
        """
        resolved: list[Problem] = []
        for problem in problems:
            if problem.kind_name is not None:
                if check_settings.is_kind_off_for_path(problem.kind_name, problem.repo_path):
                    continue
                problem = replace(problem, level=check_settings.get_kind_settings(problem.kind_name).level)
            resolved.append(problem)
        return resolved

    @staticmethod
    def is_failing_result(problems: Sequence[Problem], fail_on: int) -> bool:
        """Return whether a check's result fails: it has a problem, or a warning at or above ``fail_on``.

        Docs: behavior/check-warnings.md#levels-and-fail-on
        Docs: architecture/check-warnings.md#the-level-step-and-the-pass-or-fail-decision

        Args:
            problems: The problems and warnings of a run, the warnings' levels resolved, as :meth:`run` returns them.
            fail_on: The level from which a warning fails the check, 0 or more;
                :data:`~docspecsite.warning_kinds.FAIL_ON_NO_WARNING` fails on no warning.

        Raises:
            ValueError: A warning's level is not resolved yet.
        """
        for problem in problems:
            if not problem.is_warning:
                return True
            if problem.level is None:
                raise ValueError(f"the level of a {problem.kind_name} warning is not resolved: {problem}")
            if fail_on != FAIL_ON_NO_WARNING and problem.level >= fail_on:
                return True
        return False

    def check_kind_conflicts(self) -> list[Problem]:
        """Return a problem on ``docspecsite.toml`` for each conflict between doc kinds in the paths resolved so far.

        There is one problem per pair of kinds and option. It names both kinds, the option, the two values and a doc
        that both kinds match, and its hint says how to fix the conflict. Until the conflict is fixed, the kind
        defined later gives the value.

        Call it after :attr:`doc_set` is loaded, which resolves the docs' paths, and before :meth:`check_indexes`, which
        resolves paths of index docs that may not exist.

        Docs: behavior/commands/check.md#problems-from-layers-and-doc-kinds
        Docs: behavior/layers-and-doc-kinds.md#kind-conflicts
        """
        return [
            Problem(
                ProjectConfig.CONFIG_FILE,
                None,
                self.KIND_CONFLICT_MESSAGE.format(
                    first_kind=conflict.kind_names[0],
                    second_kind=conflict.kind_names[1],
                    option=conflict.option_key,
                    first_value=conflict.values[0],
                    second_value=conflict.values[1],
                    path=f"{DOCS_DIR}{conflict.first_path}",
                ),
                under_docs=False,
                hint=self.KIND_CONFLICT_HINT,
            )
            for conflict in self.config.resolver.conflicts
        ]

    def check_code_components(self) -> list[Problem]:
        """Check that every id in the settings' ``code_components`` is in the component vocabulary; return the problems.

        Docs: behavior/configuration.md#settings

        Raises:
            ConfigError: The settings are invalid.
        """
        checked = self.config.check_code_components(self.vocabulary.components)
        return [
            Problem(
                ProjectConfig.CONFIG_FILE,
                None,
                self.UNKNOWN_CODE_COMPONENT_MESSAGE.format(key=key, component=component),
                under_docs=False,
            )
            for key, component in checked.unknown
        ]

    def check_code_references(self) -> list[Problem]:
        """Check the references in the docstrings of the code; return the problems.

        These are the ``Docs:`` lines of :meth:`check_docs_lines`, the roles that name no code element, found as the
        code reference pages find them, and every ``code:`` link, with a hint giving a role to write instead; a role
        whose target matches several elements is a warning. Without loaded code nothing is checked.

        Docs: behavior/commands/check.md#what-the-check-reports

        Raises:
            CodeError: A docstring's ``Docs:`` lines cannot be located in its file.
        """
        if self.codebase is None:
            return []
        problems = self.check_docs_lines()
        for finding in self.codebase.collect_reference_findings():
            problems.append(
                Problem(
                    finding.file,
                    finding.line_number,
                    finding.message,
                    under_docs=False,
                    kind_name=WarningKindName.CODE_AMBIGUOUS_ROLE if finding.kind.is_warning else None,
                    hint=finding.kind.hint,
                )
            )
        return problems

    def check_docs_lines(self) -> list[Problem]:
        """Check that the ``Docs:`` lines in the docstrings of the code point at existing docs; return the problems.

        A ``Docs:`` target must be one of the docs, and its anchor a heading in it; problems are reported on the code
        files. Without loaded code nothing is checked.

        Raises:
            CodeError: A docstring's ``Docs:`` lines cannot be located in its file.
        """
        if self.codebase is None:
            return []
        problems: list[Problem] = []
        for docs_line in self.codebase.collect_docs_lines():
            path, _, anchor = docs_line.target.partition("#")
            if path in self.doc_set.read_errors_by_path:
                continue  # an unreadable doc is a problem of its own
            doc = self.doc_set.by_path.get(path)
            if doc is None:
                message = f"Docs: line points to a missing doc: {path}"
            elif anchor and anchor not in self.link_check.read_heading_anchors(DOCS_DIR + path):
                message = LinkCheck.MISSING_HEADING_MESSAGE.format(anchor=anchor, target=DOCS_DIR + path)
            else:
                continue
            problems.append(Problem(docs_line.file, docs_line.line_number, message, under_docs=False))
        return problems

    def check_indexes(self) -> list[Problem]:
        """Check that each directory under ``docs/`` has an ``index.md`` listing its children, and return the problems.

        A directory needs an ``index.md`` when the rule set of the path ``<directory>/index.md`` has
        ``index_entry = "folder"``. One that has an ``index.md`` all the same is checked as any directory, and one that
        needs none and has none is not checked. Each child must be listed with a description under the
        ``## Docs in this folder`` heading: a directory that needs an index or has one, and a doc whose rule set has
        ``index_entry = "folder"``. Redirect docs need no entry, nor do drafts when ``index_must_list_drafts`` is false.
        A symlink is neither a directory that needs an index nor a child. A directory whose index cannot be read is
        not checked, and neither is a directory below ``meta/templates/``, which holds templates and no docs, nor a
        directory or child whose name is not valid UTF-8, which no link can name.
        The directories and child files come from :attr:`docs_tree`, the ``## Docs in this folder`` lists from the docs.

        Docs: behavior/layers-and-doc-kinds.md#the-rule-options
        Docs: behavior/configuration.md#check
        """
        problems: list[Problem] = []
        for directory in self.docs_tree:
            index_path = make_dir_index_path(directory.path)
            if is_template(index_path) or not is_utf8_name(directory.path):
                continue
            if index_path in self.doc_set.read_errors_by_path:
                continue  # an unreadable doc is a problem of its own
            index_doc = self.doc_set.by_path.get(index_path)
            if index_doc is None:
                if self._needs_index(directory.path):
                    problems.append(Problem(directory.path, None, "directory has no index.md"))
                continue
            problems.extend(self._check_listed_children(directory, index_doc))
        return problems

    def _check_listed_children(self, directory: DocsDirectory, index_doc: Doc) -> list[Problem]:
        """Check that a directory's index lists each child needing an entry with a description, and return the problems.

        Args:
            directory: Directory whose children are read from disk.
            index_doc: The directory's ``index.md``, on which the problems are.
        """
        problems: list[Problem] = []
        listed_children = self._read_listed_children(directory.path, index_doc)
        children = sorted(
            [*((name, True) for name in directory.dir_names), *((name, False) for name in directory.file_names)]
        )
        for name, is_dir in children:
            if not is_utf8_name(name):
                continue
            child_path = posixpath.join(directory.path, name)
            entry_name = self._get_required_entry_name(child_path, is_dir=is_dir)
            if entry_name is None:
                continue
            if child_path not in listed_children:
                problems.append(Problem(index_doc.path, None, f"child {entry_name} is not listed"))
            elif (bare_line_number := listed_children[child_path]) is not None:
                problems.append(
                    Problem(index_doc.path, bare_line_number, f"child {entry_name} is listed without a description")
                )
        return problems

    def _read_listed_children(self, directory_path: str, index_doc: Doc) -> dict[str, int | None]:
        """Return the children an index lists under ``## Docs in this folder``, by path relative to ``docs/``.

        Args:
            directory_path: Path of the index's directory relative to ``docs/``, which its links are relative to.
            index_doc: The directory's ``index.md``.

        Returns:
            For each listed child, the 1-based file line number of its first entry without a description, or None
            once any of its entries has one.
        """
        listed_children: dict[str, int | None] = {}
        for entry in index_doc.body_markdown.list_entries(self.CHILDREN_HEADING):
            for target in entry.targets:
                target_path = target.partition("#")[0].partition("?")[0]
                if not target_path or ":" in target_path:
                    continue
                listed_path = posixpath.normpath(posixpath.join(directory_path, target_path))
                listed_path = listed_path.removesuffix("/index.md")
                if entry.text:
                    listed_children[listed_path] = None
                elif listed_path not in listed_children:
                    listed_children[listed_path] = index_doc.checked_file.get_file_line_number(entry.line_number)
        return listed_children

    def _get_required_entry_name(self, child_path: str, *, is_dir: bool) -> str | None:
        """Return the name a child must be listed under in its directory's index, or None when it needs no entry.

        A directory is listed as ``<name>/`` when it needs an index or has one, and a doc by its file name when its rule
        set has ``index_entry = "folder"``. An ``index.md``, a doc whose status needs no entry
        (:meth:`_status_needs_entry`) and a file that is not a doc need none.

        Args:
            child_path: Path of the child relative to ``docs/``.
            is_dir: Whether the child is a directory.
        """
        name = posixpath.basename(child_path)
        if is_dir:
            return f"{name}/" if self._needs_index(child_path) or self._has_index(child_path) else None
        if Path(name).suffix != DOC_SUFFIX or is_dir_index(name):
            return None
        if not self._is_listed_in_folder(child_path):
            return None
        child_doc = self.doc_set.by_path.get(child_path)
        return name if child_doc is None or self._status_needs_entry(child_doc.status) else None

    def _status_needs_entry(self, status: DocStatus) -> bool:
        """Return whether a doc with this status needs an entry in its directory's index.

        A redirect doc needs none, nor does a draft when ``index_must_list_drafts`` is false.

        Args:
            status: The status of a doc that is not an ``index.md``.
        """
        if status.is_draft:
            return self.check_settings.index_must_list_drafts
        return not status.is_redirect

    def _needs_index(self, directory_path: str) -> bool:
        """Return whether a directory needs an ``index.md``: its index's rule set has ``index_entry = "folder"``.

        Args:
            directory_path: Path of the directory relative to ``docs/``, empty for ``docs/`` itself.
        """
        return self._is_listed_in_folder(make_dir_index_path(directory_path))

    def _is_listed_in_folder(self, path: str) -> bool:
        """Return whether a doc path must be listed in its directory's ``index.md``: ``index_entry = "folder"``.

        Args:
            path: Path of the doc relative to ``docs/``, which need not exist.
        """
        return self.config.resolver.resolve(path).rule_set.get(INDEX_ENTRY_OPTION) is IndexEntryRule.FOLDER

    def _has_index(self, directory_path: str) -> bool:
        """Return whether a directory has an ``index.md`` among the docs, also one that cannot be read.

        Args:
            directory_path: Path of the directory relative to ``docs/``.
        """
        index_path = make_dir_index_path(directory_path)
        return index_path in self.doc_set.by_path or index_path in self.doc_set.read_errors_by_path

    def check_names(self) -> list[Problem]:
        """Check that no name under ``docs/`` breaks links to the rendered page; return the problems.

        A file, directory or symlink name must be valid UTF-8 and have no ``#``, ``%`` or ``?``. Names are checked on
        disk, as :attr:`docs_tree` lists them; a directory with such a name is reported once, not again for anything
        inside it.
        """
        problems: list[Problem] = []
        reported_directories: list[PurePosixPath] = []
        paths = sorted(
            (PurePosixPath(directory.path, name), is_dir)
            for directory in self.docs_tree
            for names, is_dir in (
                (directory.dir_names, True),
                (directory.file_names, False),
                (directory.symlink_names, False),
            )
            for name in names
        )
        for path, is_dir in paths:
            messages: list[str] = []
            if not is_utf8_name(path.name):
                messages.append(NON_UTF8_NAME_MESSAGE)
            if any(character in path.name for character in self.FORBIDDEN_NAME_CHARACTERS):
                messages.append(self.FORBIDDEN_NAME_MESSAGE)
            if not messages or any(reported_dir in path.parents for reported_dir in reported_directories):
                continue
            if is_dir:
                reported_directories.append(path)
            problems.extend(Problem(path.as_posix(), None, message) for message in messages)
        return problems

    def check_symlinks(self) -> list[Problem]:
        """Check that every symlink under ``docs/`` is allowed, and return the problems.

        Symlinks inside ``meta/templates/`` are not checked.

        Docs: behavior/doc-symlinks.md#what-the-check-reports
        """
        follower = SymlinkFollower(DiskFiles(self.root))
        problems: list[Problem] = []
        for directory in self.docs_tree:
            for name in directory.symlink_names:
                path = posixpath.join(directory.path, name)
                repo_path = DOCS_DIR + path
                if is_in_templates_dir(path) or follower.follow(repo_path).is_allowed_in_docs:
                    continue
                problems.append(
                    Problem(
                        path,
                        None,
                        self.SYMLINK_MESSAGE.format(target=follower.files.read_link(repo_path), rule=DOCS_SYMLINK_RULE),
                        hint=self.SYMLINK_HINT,
                    )
                )
        return problems

    def check_reserved_paths(self) -> list[Problem]:
        """Check that no doc's page would take the URL of a generated page of either site renderer; return the problems.

        The generated pages of every renderer count, whatever the ``renderer`` setting, so a change of renderer never
        turns a passing check into a failing build. Docs that could not be read count too.

        Docs: architecture/site/index.md#output-layout
        """
        owners_by_path = map_reserved_owners(
            {*self.doc_set.by_path, *self.doc_set.read_errors_by_path}, frozenset(SiteRendererName)
        )
        return [Problem(path, None, RESERVED_PATH_MESSAGE % owner) for path, owner in sorted(owners_by_path.items())]
