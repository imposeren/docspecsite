"""The warnings of Sphinx, MyST-Parser and docutils during a build, re-issued as docspecsite's build warnings.

Docs: architecture/site/sphinx.md#errors-and-warnings
Docs: behavior/commands/build.md#what-the-build-does
"""

import logging
import re
import warnings
from collections.abc import Container, Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol, cast

from sphinx.application import Sphinx
from sphinx.util.logging import (
    LogCollector,
    OnceFilter,
    SphinxWarningLogRecord,
    WarningLogRecordTranslator,
    WarningSuppressor,
)

from docspecsite.docs import DOCS_DIR
from docspecsite.errors import DocspecsiteWarning

# A warning to issue: where it points (None for nowhere) and the tool's message.
type ToolWarning = tuple[str | None, str]


class SphinxSources(Protocol):
    """The sources of a Sphinx run, which its warnings are mapped back to."""

    @property
    def source_dir(self) -> Path:
        """Sphinx's source directory, a resolved path; a location in it is mapped back to the doc under ``docs/``."""
        ...

    @property
    def made_page_paths(self) -> Container[str]:
        """Paths relative to ``docs/`` of the docs whose latest version is a source.

        A warning about any other source in the source tree is dropped.
        """
        ...


class CodeSources(Protocol):
    """The generated code page sources of a Sphinx run, the code files they show, and the code reference's warnings.

    Warnings at the sources are mapped back to the code files.
    """

    @property
    def warning_list(self) -> Sequence[ToolWarning]:
        """The code reference's own warnings, in order."""
        ...

    def is_code_source(self, source_path: str) -> bool:
        """Return whether a source is a generated code page's.

        Args:
            source_path: Path of the source relative to Sphinx's source directory.
        """
        ...

    def locate_source_line(self, source_path: str, line_number: int | None) -> str | None:
        """Return where a warning at a line of a generated code page source points.

        That is the code file and line, the code file alone, or None for nowhere.

        Args:
            source_path: Path of the source relative to Sphinx's source directory.
            line_number: The 1-based line in the source; None for the source as a whole.
        """
        ...

    def replace_copy_paths(self, message: str) -> str:
        """Return a message with the paths of the copied code files replaced by their repo paths.

        Args:
            message: A warning's text, which may name a copied code file.
        """
        ...


class SphinxWarnings:
    """The warnings of one Sphinx run, collected while it runs and issued after it returns.

    Issuing them outside Sphinx's own exception handling lets ``--strict`` and the warning filters stop the build on
    one with its own message.
    """

    # Patterns
    COLOUR_CODE_PATTERN = re.compile(r"\x1b\[[0-9;]*m")
    """A terminal colour code, which Sphinx may write around a warning on its warning stream."""

    LOCATION_LINE_PATTERN = re.compile(r"^(?P<path>.*?):(?P<line>\d*)$")
    """A location as Sphinx gives it: a path, then ``:`` and a line number, which may be missing."""

    # Prefixes
    INIT_WARNING_PREFIX = "WARNING: "
    """Start of a warning that Sphinx writes to its warning stream while the application is made; a line without it
    goes on the warning before."""

    # Sphinx's placeholders
    UNKNOWN_LOCATION = "<unknown>"
    """Location Sphinx gives a warning whose source it does not know."""

    # Collected
    warning_list: list[ToolWarning]
    """The warnings to issue, in the order Sphinx gave them, each once."""

    # Arguments of __init__
    sources: SphinxSources
    """See :meth:`__init__`."""

    build_dir: Path
    """See :meth:`__init__`."""

    code_sources: CodeSources | None
    """See :meth:`__init__`."""

    def __init__(self, sources: SphinxSources, build_dir: Path, code_sources: CodeSources | None = None) -> None:
        """Prepare to collect the warnings of a Sphinx run.

        Args:
            sources: The run's sources, which locations are mapped back to.
            build_dir: The Sphinx build directory, a resolved path; any other location in it is left out of the
                warning.
            code_sources: The run's code page sources, which their locations are mapped back to; None without code
                pages.
        """
        self.sources = sources
        self.build_dir = build_dir
        self.code_sources = code_sources
        self.warning_list = []

    def add_init_text(self, text: str) -> None:
        """Collect the warnings Sphinx wrote to its warning stream while the application was made.

        They have no source, so they point nowhere.

        Args:
            text: What Sphinx wrote: each warning starts a line, and may go on over the lines after it.
        """
        messages: list[str] = []
        for line in self.COLOUR_CODE_PATTERN.sub("", text).splitlines():
            if line.startswith(self.INIT_WARNING_PREFIX) or not messages:
                messages.append(line.removeprefix(self.INIT_WARNING_PREFIX))
            elif line.strip():
                messages[-1] = f"{messages[-1]} {line.strip()}"
        for message in messages:
            if message.strip():
                self.add(None, message)

    @contextmanager
    def collect(self, app: Sphinx) -> Generator[None]:
        """Collect the warnings Sphinx logs in the block.

        The collector and the filters are Sphinx 9.2's own, of ``sphinx.util.logging``: ``LogCollector``, and the
        ``WarningSuppressor``, ``WarningLogRecordTranslator`` and ``OnceFilter`` that its ``setup`` gives the warning
        handler, which Sphinx does not document as an interface; a guard test pins them. Fallback: Sphinx's warning
        output read as text from the run's warning stream, as :meth:`add_init_text` reads it.

        They are filtered and translated as Sphinx's own warning output is: suppressed warnings are left out, a
        location is made a path and a line, and the message gets its ``[type.subtype]`` suffix.

        Args:
            app: The application whose run the block holds.
        """
        collector = LogCollector()
        try:
            with collector.collect():
                yield
        finally:
            suppressor, translator, once_filter = WarningSuppressor(app), WarningLogRecordTranslator(app), OnceFilter()
            # A record that Sphinx's pending warnings passed on again comes twice.
            for record in dict.fromkeys(collector.logs):
                # The filters of Sphinx's own warning handler; the translator makes the record Sphinx's own class.
                sphinx_record = cast(SphinxWarningLogRecord, record)
                if (
                    record.levelno >= logging.WARNING
                    and suppressor.filter(sphinx_record)
                    and translator.filter(sphinx_record)
                    and once_filter.filter(sphinx_record)
                ):
                    location = getattr(record, "location", None)
                    # The base class's message: Sphinx's own record class puts the location in front.
                    self.add_located(str(location) if location else None, logging.LogRecord.getMessage(record))

    def add_located(self, location: str | None, message: str) -> None:
        """Collect a warning with Sphinx's location, mapped back to where its cause is.

        Args:
            location: Sphinx's location, a path with an optional ``:<line>``; None for none.
            message: The tool's message.
        """
        if location is None or location == self.UNKNOWN_LOCATION:
            self.add(None, message)
            return
        match = self.LOCATION_LINE_PATTERN.match(location)
        path, line = (match["path"], match["line"]) if match else (location, "")
        source_prefix = f"{self.sources.source_dir}/"
        if path.startswith(source_prefix):
            doc_path = path.removeprefix(source_prefix)
            if self.code_sources is not None and self.code_sources.is_code_source(doc_path):
                self.add(self.code_sources.locate_source_line(doc_path, int(line) if line else None), message)
                return
            if doc_path not in self.sources.made_page_paths:
                return  # a version or diff source: its doc's latest version warns instead
            self.add(f"{DOCS_DIR}{doc_path}:{line}" if line else f"{DOCS_DIR}{doc_path}", message)
        elif path.startswith(f"{self.build_dir}/") or not path:
            self.add(None, message)
        else:
            self.add(location, message)

    def add(self, where: str | None, message: str) -> None:
        """Collect a warning once.

        Args:
            where: Where the warning points; None for nowhere.
            message: The tool's message; its lines are joined into one.
        """
        if self.code_sources is not None:
            message = self.code_sources.replace_copy_paths(message)
        tool_warning = (where, " ".join(message.split("\n")))
        if tool_warning not in self.warning_list:
            self.warning_list.append(tool_warning)

    def issue(self) -> None:
        """Issue the collected warnings, in order, then those of the code reference.

        Each is a :exc:`~docspecsite.errors.DocspecsiteWarning`.
        """
        code_warnings = self.code_sources.warning_list if self.code_sources is not None else ()
        for where, message in dict.fromkeys([*self.warning_list, *code_warnings]):
            if where is not None:
                warnings.warn(DocspecsiteWarning("%s: %s", where, message), stacklevel=1)
            else:
                warnings.warn(DocspecsiteWarning("%s", message), stacklevel=1)
