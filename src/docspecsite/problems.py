"""Problem reports of the docs checks, and the base of the checks of single docs."""

import abc
from dataclasses import dataclass, field
from functools import total_ordering

from .docs import DOCS_DIR, Doc
from .text import show_name_bytes
from .warning_kinds import WarningKindName


@total_ordering
@dataclass(frozen=True)
class Problem:
    """A problem found in a doc or source file by a docs check.

    A problem breaks a rule; a warning, which has a :attr:`kind_name`, breaks none but deserves a look. A problem
    prints as ``<path>[:<line>]: <message>``, then, when it has a hint, ``  hint: <hint>`` on the next line; a warning
    prints as ``warning(level=<level>): <kind>: <path>[:<line>]: <message>``, without a hint, and goes into the report
    only once its level is set. Bytes of a file name that are not UTF-8 (kept in :attr:`path`, :attr:`message` and
    :attr:`hint` as surrogate escapes) print as ``\\xNN``, so the report can be written to any UTF-8 stream.

    Docs: architecture/docs-tooling.md#problems-and-hints
    Docs: architecture/check-warnings.md#problems-and-warnings
    Docs: behavior/commands/check.md#what-the-check-reports
    """

    path: str
    """Path of the file with the problem, relative to ``docs/`` unless :attr:`under_docs` is false."""

    line_number: int | None
    """Line of the problem in the file, from 1; None when it is about the whole file."""

    message: str
    """What is wrong, for the user."""

    under_docs: bool = True
    """Whether :attr:`path` is relative to ``docs/`` rather than to the repo root."""

    kind_name: WarningKindName | None = None
    """The name of a warning's kind; None for a problem. Ordering ignores it, equality does not."""

    level: int | None = field(default=None, compare=False)
    """The level of a warning; None for a problem, and for a warning until the check resolves its level. Comparisons
    ignore it."""

    hint: str | None = field(default=None, compare=False)
    """How to fix this particular problem, for the user; None when there is no hint. Comparisons ignore it."""

    def __lt__(self, other: object) -> bool:
        """Return whether this problem sorts before another: by path, then line, message and whether it is under docs.

        A problem about the whole file, without a line, sorts as line 0. The kind is left out, so a problem and a
        warning at one place with one message keep their order.

        Args:
            other: The problem to compare with.
        """
        if not isinstance(other, Problem):
            return NotImplemented
        return self._sort_key < other._sort_key

    @property
    def is_warning(self) -> bool:
        """Whether this is a warning rather than a problem."""
        return self.kind_name is not None

    @property
    def repo_path(self) -> str:
        """The path of the problem's file from the repo root."""
        return f"{DOCS_DIR}{self.path}" if self.under_docs else self.path

    def __str__(self) -> str:
        """Return the problem line and, when the problem has a hint, the hint line.

        Unlike :meth:`format_report`, it also prints a warning whose level is not resolved yet, with ``?`` as its level.
        """
        if self.is_warning and self.level is None:
            return self._format_warning("?")
        return self.format_report(show_hint=True)

    def format_report(self, *, show_hint: bool) -> str:
        """Return the problem as printed: its location and message, then optionally its hint on an indented line.

        A warning starts with ``warning(level=<level>): <kind>: `` and never has a hint line.

        Docs: architecture/docs-tooling.md#problems-and-hints
        Docs: architecture/check-warnings.md#problems-and-warnings

        Args:
            show_hint: Whether to add the hint line; a problem without a hint gets none either way.

        Raises:
            ValueError: This is a warning whose level is not resolved yet.
        """
        if self.is_warning:
            if self.level is None:
                raise ValueError(f"the level of a {self.kind_name} warning is not resolved: {self._location}")
            return self._format_warning(str(self.level))
        report = f"{self._location}: {self.message}"
        if show_hint and self.hint is not None:
            report += f"\n  hint: {self.hint}"
        return show_name_bytes(report)

    @property
    def _sort_key(self) -> tuple[str, int, str, bool]:
        """The values problems are ordered by: path, line (0 without one), message and whether it is under docs."""
        return self.path, self.line_number or 0, self.message, self.under_docs

    @property
    def _location(self) -> str:
        """The path of the problem's file as printed, from the repo root, with ``:<line>`` when it has a line."""
        return self.repo_path if self.line_number is None else f"{self.repo_path}:{self.line_number}"

    def _format_warning(self, level_text: str) -> str:
        """Return the line of this warning as printed.

        Args:
            level_text: The level as the line shows it.
        """
        return show_name_bytes(f"warning(level={level_text}): {self.kind_name}: {self._location}: {self.message}")


class DocCheck(abc.ABC):
    """A check of single docs: set up once, then called for every doc."""

    @abc.abstractmethod
    def check(self, doc: Doc) -> list[Problem]:
        """Return one doc's problems from this check.

        Args:
            doc: Parsed doc whose front matter and body this check examines; the problems are located in its file.
        """
