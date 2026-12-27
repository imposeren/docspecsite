"""Command-line entry point of docspecsite.

Docs: behavior/commands/index.md
Docs: architecture/docs-tooling.md
"""

import argparse
import os
import sys
import warnings
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from typing import ClassVar, TextIO, override

from . import __version__
from .build import BuildError, run_build
from .check import Checker, OptionalCheck
from .choices import Choice
from .config import ConfigError, ProjectConfig, SiteRendererName
from .docs import DOCS_DIR
from .docset import DocSet
from .errors import DOCSPECSITE_WARNINGS
from .git import Git, GitError, UnknownRefError
from .parts import Part
from .query import (
    Filters,
    format_backlinks,
    format_list,
    resolve_doc_path,
)
from .site_renderers import RendererError
from .text import UnreadableTextError, show_name_bytes
from .warning_kinds import FAIL_ON_NO_WARNING


class CommandParser:
    """Builder of the argument parser of the ``docspecsite`` command."""

    STRICT_FAIL_ON: ClassVar[int] = 1
    """The fail-on that ``check --strict`` stands for."""

    class HelpFormatter(argparse.ArgumentDefaultsHelpFormatter):
        """Help formatter of the command and its subcommands; it shows each option's default unless it is unset."""

        @override
        def _get_help_string(self, action: argparse.Action) -> str | None:
            if action.default is None or action.default == frozenset():
                return action.help
            return super()._get_help_string(action)

    @staticmethod
    def parse_choices[C: Choice](choice_type: type[C], text: str) -> frozenset[C]:
        """Return the options of a choice type named in a comma-separated command-line value.

        Args:
            choice_type: The kind of options the value names.
            text: Option names separated by commas, e.g. ``docs,code``.

        Raises:
            argparse.ArgumentTypeError: The text is empty or names an unknown option; the message is the one of
                :meth:`Choice.parse_list <docspecsite.choices.Choice.parse_list>`, so the usage error shows it.
        """
        try:
            return choice_type.parse_list(text)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from exc

    @staticmethod
    def parse_fail_on(text: str) -> int:
        """Return the fail-on level given on the command line.

        Args:
            text: The command-line value: a whole number of 0 or more, in ASCII digits.

        Raises:
            argparse.ArgumentTypeError: The text is not a whole number of 0 or more.
        """
        # int() alone would also take signs, spaces and underscores ("+1", " 1", "1_0")
        if not (text.isascii() and text.isdigit()):
            raise argparse.ArgumentTypeError("must be a whole number of 0 or more")
        return int(text)

    @staticmethod
    def parse_repo(text: str) -> Path:
        """Return the checked repo's directory given on the command line.

        Args:
            text: The command-line value: the path of an existing directory.

        Raises:
            argparse.ArgumentTypeError: The path is empty, nothing is at it, or something other than a directory is.
        """
        if not text:
            # Path("") is the current directory, which would hide an unset variable in a script.
            raise argparse.ArgumentTypeError('not a directory: "" (an empty path)')
        repo = Path(text)
        if not repo.is_dir():
            raise argparse.ArgumentTypeError(f"not a directory: {show_name_bytes(text)}")
        return repo

    @staticmethod
    def build() -> argparse.ArgumentParser:
        """Build the argument parser of the ``docspecsite`` command, with its subcommands."""
        parser = argparse.ArgumentParser(
            prog="docspecsite",
            description="Check docs and render every version of every doc from git history.",
            formatter_class=CommandParser.HelpFormatter,
        )
        parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
        parser.add_argument(
            "--repo",
            type=CommandParser.parse_repo,
            default=Path("."),
            help="top level of the git repository containing docs/",
        )
        commands = parser.add_subparsers(dest="command", metavar="command")

        check_parser = commands.add_parser(
            "check", help="validate the docs", formatter_class=CommandParser.HelpFormatter
        )
        check_parser.add_argument(
            "--optional-checks",
            metavar="C,…",
            type=partial(CommandParser.parse_choices, OptionalCheck),
            default=frozenset(),
            help="optional checks to run as well, comma-separated: code (the references in the code: Docs: lines, "
            "roles and code: links in docstrings)",
        )
        check_parser.add_argument(
            "--no-hints",
            dest="show_hints",
            action="store_false",
            help="leave out the hint lines under the problems",
        )
        # argparse rejects --strict and --fail-on together as a command-line error (exit code 2)
        fail_on_options = check_parser.add_mutually_exclusive_group()
        fail_on_options.add_argument(
            "--fail-on",
            metavar="N",
            type=CommandParser.parse_fail_on,
            help="fail on warnings at level N or above; 0 fails on none (default: the [check] setting, else 0)",
        )
        fail_on_options.add_argument(
            "--strict",
            dest="fail_on",
            action="store_const",
            const=CommandParser.STRICT_FAIL_ON,
            help="same as --fail-on 1 (for CI)",
        )
        check_parser.set_defaults(handler=run_check_command, needs_docs_on_disk=True)

        list_parser = commands.add_parser(
            "list", help="list the docs that match every filter", formatter_class=CommandParser.HelpFormatter
        )
        for name in ("layer", "status", "component", "tag", "milestone", "priority"):
            list_parser.add_argument(f"--{name}", metavar=name[0].upper())
        CommandParser.add_format_option(list_parser)
        list_parser.set_defaults(handler=partial(run_list_command, list_parser), needs_docs_on_disk=True)

        backlinks_parser = commands.add_parser(
            "backlinks", help="list the docs that link to a doc", formatter_class=CommandParser.HelpFormatter
        )
        backlinks_parser.add_argument(
            "path", help="the doc: docs/x.md (from the repo root), x.md (relative to docs/) or an absolute path"
        )
        CommandParser.add_format_option(backlinks_parser)
        backlinks_parser.set_defaults(handler=run_backlinks_command, needs_docs_on_disk=True)

        build_parser = commands.add_parser(
            "build", help="render the static site from a ref's history", formatter_class=CommandParser.HelpFormatter
        )
        build_parser.add_argument(
            "--ref", help="the git ref to build: a branch, tag or commit (default: HEAD, the one checked out)"
        )
        build_parser.add_argument("--out", default="site", help="output directory, relative to the current directory")
        build_parser.add_argument(
            "--include-worktree",
            action="store_true",
            help="add uncommitted doc changes as a 'working copy' version, and read the code and the files under "
            "docs/ from the working tree",
        )
        build_parser.add_argument(
            "--strict",
            action="store_true",
            help="stop at the first page error without writing anything, and fail on warnings too (for CI)",
        )
        build_parser.add_argument(
            "--parts",
            type=partial(CommandParser.parse_choices, Part),
            help="parts to build, comma-separated: docs, code (default: all the repo has)",
        )
        build_parser.add_argument(
            "--renderer",
            choices=list(SiteRendererName),
            help=(
                "the site renderer that draws the site (default: the renderer setting of docspecsite.toml, else sphinx)"
            ),
        )
        # The build looks for docs/ in the revision it builds, which can have docs that the working tree lacks.
        build_parser.set_defaults(handler=run_build_command, needs_docs_on_disk=False)
        return parser

    @staticmethod
    def add_format_option(parser: argparse.ArgumentParser) -> None:
        """Add the ``--format`` option (text or JSON output) to a command's parser.

        Args:
            parser: Parser of a command whose output can be printed as JSON.
        """
        parser.add_argument("--format", choices=["text", "json"], default="text", help="output format")


def run_check_command(args: argparse.Namespace) -> int:
    """Run the ``check`` command and print its problems, then its warnings, and their counts on stderr.

    Returns exit status 1 when problems are found or when a warning's level is at or above the run's fail-on, else 0.
    The fail-on is ``fail_on`` when given, else the ``[check]`` setting, else 0.

    Docs: behavior/commands/check.md#what-the-check-reports
    Docs: architecture/check-warnings.md#the-check-command

    Args:
        args: Parsed ``check`` options; ``repo``, ``optional_checks`` (the set of
            :class:`~docspecsite.check.OptionalCheck` to run as well), ``show_hints`` (whether to print the hint
            lines under the problems) and ``fail_on`` (the level from which a warning fails the check; None when the
            command line gives none) are used.
    """
    checker = Checker(args.repo)
    problems = checker.run(optional_checks=args.optional_checks)
    for problem in problems:
        print(problem.format_report(show_hint=args.show_hints))
    warning_count = sum(problem.is_warning for problem in problems)
    problem_count = len(problems) - warning_count
    if problem_count:
        print(f"{problem_count} problem(s)", file=sys.stderr)
    if warning_count:
        print(f"{warning_count} warning(s)", file=sys.stderr)
    if problem_count:
        # A problem fails the check at any fail-on. Invalid settings always give one, so the settings read below are
        # valid, and the run has already read them.
        return 1
    fail_on = args.fail_on if args.fail_on is not None else checker.check_settings.fail_on
    if fail_on is None:
        fail_on = FAIL_ON_NO_WARNING
    return 1 if Checker.is_failing_result(problems, fail_on) else 0


def run_list_command(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    """Run the ``list`` command and print the matching docs.

    Returns exit status 1 when ``docspecsite.toml`` is not valid TOML or has an invalid value, or when a doc cannot be
    read or is not valid UTF-8, else 0. Unknown settings are printed as warnings. A layer or status that
    neither the method nor the project defines is a command-line error, which exits with status 2.

    Docs: behavior/commands/list.md#options-and-output

    Args:
        parser: Parser of the ``list`` command. It reports a layer or status that is not defined.
        args: Parsed ``list`` options; ``repo``, the filters and ``format`` are used.
    """
    try:
        with WarningPrinter.print_warnings():
            config = ProjectConfig.load(args.repo)
    except ConfigError as error:
        print(f"docspecsite list: {show_name_bytes(str(error))}", file=sys.stderr)
        return 1
    # A project can define layers and statuses in its settings, so argparse cannot check these two options.
    for option, value, valid_values in (
        ("--layer", args.layer, config.resolver.layers),
        ("--status", args.status, config.resolver.statuses),
    ):
        if value is not None and value not in valid_values:
            # The wording is that of argparse's own error for a wrong choice.
            valid_values_text = ", ".join(repr(valid_value) for valid_value in valid_values)
            parser.error(f"argument {option}: invalid choice: {value!r} (choose from {valid_values_text})")
    filters = Filters(
        layer=args.layer,
        status=args.status,
        component=args.component,
        tag=args.tag,
        milestone=args.milestone,
        priority=args.priority,
    )
    try:
        doc_set = DocSet.load(args.repo, config.resolver).require_readable()
    except UnreadableTextError as error:
        print(f"docspecsite list: {show_name_bytes(str(error))}", file=sys.stderr)
        return 1
    sys.stdout.write(format_list(doc_set.select(filters, config), args.format))
    return 0


def run_backlinks_command(args: argparse.Namespace) -> int:
    """Run the ``backlinks`` command and print the result.

    Returns exit status 1 when ``docspecsite.toml`` cannot be read, is not valid TOML or has an invalid value, or when
    a doc cannot be read or is not valid UTF-8, 2 when the argument is not a doc, else 0. Unknown settings are printed
    as warnings.

    Docs: behavior/commands/backlinks.md#options-and-output

    Args:
        args: Parsed ``backlinks`` options; ``repo``, ``path`` (the doc to find links to) and ``format`` are used.
    """
    try:
        with WarningPrinter.print_warnings():
            config = ProjectConfig.load(args.repo)
    except ConfigError as error:
        print(f"docspecsite backlinks: {show_name_bytes(str(error))}", file=sys.stderr)
        return 1
    try:
        doc_set = DocSet.load(args.repo, config.resolver).require_readable()
    except UnreadableTextError as error:
        print(f"docspecsite backlinks: {show_name_bytes(str(error))}", file=sys.stderr)
        return 1
    target = resolve_doc_path(args.repo, args.path)
    if target is None:
        print(f"not a doc: {show_name_bytes(args.path)}", file=sys.stderr)
        return 2
    sys.stdout.write(format_backlinks(doc_set.backlinks_by_target.get(target, ()), args.format))
    return 0


class WarningPrinter:
    """Printer of docspecsite's warnings as ``warning: <message>`` lines on stderr."""

    # Signature of ``warnings.showwarning``: message, category, filename, line number, file and source line.
    type ShowWarning = Callable[[Warning | str, type[Warning], str, int, TextIO | None, str | None], None]

    @staticmethod
    def show(
        show_other: ShowWarning,
        message: Warning | str,
        category: type[Warning],
        filename: str,
        lineno: int,
        file: TextIO | None = None,
        line: str | None = None,
    ) -> None:
        """Print docspecsite's warnings as ``warning: <message>`` on stderr, and pass any other warning on.

        Args:
            show_other: Shows the warnings of other categories; the ``warnings.showwarning`` in place before.
            message: The warning, or its text.
            category: Class of the warning; those in :data:`~docspecsite.errors.DOCSPECSITE_WARNINGS` are printed
                here.
            filename: File the warning was issued from, passed on for other warnings.
            lineno: Line the warning was issued from, passed on for other warnings.
            file: Stream to print to; None means stderr.
            line: Source line of the warning, passed on for other warnings.
        """
        if issubclass(category, DOCSPECSITE_WARNINGS):
            print(show_name_bytes(f"warning: {message}"), file=file if file is not None else sys.stderr)
        else:
            show_other(message, category, filename, lineno, file, line)

    @staticmethod
    @contextmanager
    def print_warnings() -> Generator[None]:
        """Print docspecsite's warnings issued inside the block as ``warning: <message>`` on stderr."""
        with warnings.catch_warnings():
            warnings.showwarning = partial(WarningPrinter.show, warnings.showwarning)
            yield


def run_build_command(args: argparse.Namespace) -> int:
    """Run the ``build`` command and print its warnings, errors and summary.

    Warnings are printed as they are issued. Returns exit status 2 for an unknown ref, 1 for a failed build or failed
    pages, else 0.

    Args:
        args: Parsed ``build`` options; ``repo``, ``ref``, ``out``, ``include_worktree``, ``strict``, ``parts`` (the
            set of :class:`~docspecsite.parts.Part` to build; None means every part the repo has) and ``renderer``
            (None means the setting's) are used; a ``ref`` of None builds ``HEAD``, the checked-out commit.
    """
    # Without --ref the build shows what is checked out; the option stays None so a default can be told from a choice.
    ref = args.ref if args.ref is not None else "HEAD"
    with WarningPrinter.print_warnings():
        try:
            build_result = run_build(
                args.repo,
                ref,
                Path(args.out),
                include_worktree=args.include_worktree,
                is_strict=args.strict,
                parts=args.parts,
                renderer=SiteRendererName(args.renderer) if args.renderer is not None else None,
            )
        except UnknownRefError:
            print(f"docspecsite build: unknown ref: {ref}", file=sys.stderr)
            return 2
        except RendererError as exc:
            print(show_name_bytes(f"error: {exc}"), file=sys.stderr)
            return 1
        except (BuildError, GitError, OSError) as exc:
            print(show_name_bytes(f"docspecsite build: {exc}"), file=sys.stderr)
            return 1
    for error in build_result.errors:
        print(show_name_bytes(f"error: {error}"), file=sys.stderr)
    count_texts = [f"{page_count.count} {page_count.label}" for page_count in build_result.counts]
    if build_result.failed_count:
        count_texts.append(f"{build_result.failed_count} failed")
    print(f"built {build_result.page_count} pages ({', '.join(count_texts)}) → {args.out}")
    return 1 if build_result.failed_count else 0


def main(argv: list[str] | None = None) -> int:
    """Run the ``docspecsite`` command line and return the exit status.

    Every command stops with exit status 1 when the checked repo is a subdirectory of a git repository, and those that
    read the docs from disk also when the repo has no ``docs/`` directory (a symlink is not one).
    When the reader of stdout closes the pipe, the command stops writing quietly and returns its own exit status.

    Docs: behavior/commands/index.md#running-a-command
    Docs: behavior/commands/index.md#output-into-a-pipe-that-closes-early

    Args:
        argv: Arguments after the program name, e.g. ``["check", "--strict"]``; None reads ``sys.argv``.
    """
    parser = CommandParser.build()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_usage()
        return 0
    try:
        Git(args.repo).require_top_level()
    except GitError as error:
        print(f"docspecsite: {show_name_bytes(str(error))}", file=sys.stderr)
        return 1
    if args.needs_docs_on_disk and not (args.repo / DOCS_DIR).is_dir(follow_symlinks=False):
        print(f"docspecsite: no {DOCS_DIR} in {show_name_bytes(str(args.repo.resolve()))}", file=sys.stderr)
        return 1
    with ClosedPipeTolerantStdout.install():
        return handler(args)


class ClosedPipeTolerantStdout:
    """Standard output that drops what is written once the reader has closed the pipe.

    The command goes on to its end and returns its own exit status; only the output stops. After the first
    ``BrokenPipeError``, the file descriptor points at the null device, so the flush at interpreter exit cannot fail.

    Docs: architecture/docs-tooling.md#closed-output-pipe
    """

    def __init__(self, stream: TextIO) -> None:
        """Wrap a stream.

        Args:
            stream: The text stream to write to, normally ``sys.stdout``.
        """
        self._stream = stream
        self._closed = False

    @classmethod
    @contextmanager
    def install(cls) -> Iterator[None]:
        """Replace ``sys.stdout`` for the block and flush it at the end, inside the guard."""
        original = sys.stdout
        wrapper = cls(original)
        sys.stdout = wrapper  # type: ignore[assignment]
        try:
            yield
            wrapper.flush()
        finally:
            sys.stdout = original

    def write(self, text: str) -> int:
        """Write text, or drop it when the pipe is closed; return the length of the text.

        Args:
            text: Text to write to the wrapped stream.
        """
        if not self._closed:
            try:
                self._stream.write(text)
            except BrokenPipeError:
                self._silence()
        return len(text)

    def flush(self) -> None:
        """Flush the stream, or do nothing when the pipe is closed."""
        if not self._closed:
            try:
                self._stream.flush()
            except BrokenPipeError:
                self._silence()

    def __getattr__(self, name: str) -> object:
        """Give the wrapped stream's other attributes, such as ``encoding``.

        Args:
            name: Name of an attribute this class does not define.
        """
        return getattr(self._stream, name)

    def _silence(self) -> None:
        """Drop all later output: point the stream's file descriptor at the null device."""
        self._closed = True
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, self._stream.fileno())
        os.close(devnull)


if __name__ == "__main__":
    raise SystemExit(main())
