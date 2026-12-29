"""The checks of the text warnings and of the summary's length.

They read the text blocks of a Markdown file, its size or the ``summary`` of a doc's front matter.

Docs: architecture/check-warnings.md#the-text-checks
Docs: behavior/check-warnings.md#what-the-text-warnings-read
"""

import abc
import re
from collections.abc import Callable
from typing import ClassVar, Literal, assert_never

from .docs import CheckedFile, Doc
from .markdown import SegmentMark, TextBlock, TextLine
from .problems import DocCheck, FileCheck, Problem
from .rules import BODY_CHECKS_OPTION
from .warning_kinds import EXTRA_ABBREVIATIONS_SETTING, SENTENCE_END_SETTING, CheckSettings, WarningKindName


class TextBlockCheck(abc.ABC):
    """A check of one warning kind that reads a Markdown file's text blocks one at a time.

    It runs as a part of :class:`DocumentTextBlockChecks`, which hands it each text block.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    @abc.abstractmethod
    def check_block(self, checked_file: CheckedFile, block: TextBlock) -> list[Problem]:
        """Return the warnings of one text block of a file.

        Args:
            checked_file: The file the block is in, whose path and lines the warnings name.
            block: The text block that is read.
        """


class _LengthCheck:
    """A check that warns about each part of a Markdown file whose length in characters is over a limit."""

    limit: int
    """See :meth:`__init__`."""

    def __init__(self, limit: int) -> None:
        """Set up the check with its limit.

        Args:
            limit: The most characters a part may have without a warning.
        """
        self.limit = limit

    def _describe_length(self, subject: str, length: int) -> str:
        """Return the message of a part over the limit: its length, and how far over the limit it is.

        The share over the limit is rounded down to a whole percent; under one percent, the part is "just over".

        Args:
            subject: The part the message names, such as ``line`` or ``table cell 3``.
            length: The part's number of characters, over the limit.
        """
        percent_over = (length - self.limit) * 100 // self.limit
        share = f"{percent_over}% over" if percent_over > 0 else "just over"
        return f"{subject} of {length} characters, {share} the limit of {self.limit}"


class LineLengthCheck(_LengthCheck, TextBlockCheck):
    """The check of ``text.line_length``: a line of a paragraph or heading whose visible text is over the limit.

    Docs: behavior/check-warnings.md#textline_length
    """

    def check_block(self, checked_file: CheckedFile, block: TextBlock) -> list[Problem]:
        """Return a warning for each line of a paragraph or heading whose visible text is over the limit.

        A table cell gets none.

        Args:
            checked_file: The file the block is in, whose path and lines the warnings name.
            block: The text block whose lines are measured.
        """
        if block.is_table_cell:
            return []
        problems: list[Problem] = []
        for line in block.lines:
            length = len(line.visible_text)
            if length > self.limit:
                problems.append(
                    Problem.from_repo_path(
                        checked_file.repo_path,
                        checked_file.get_file_line_number(line.line_number),
                        self._describe_length("line", length),
                        kind_name=WarningKindName.LINE_LENGTH,
                    )
                )
        return problems


class TableCellLengthCheck(_LengthCheck, TextBlockCheck):
    """The check of ``text.table_cell_length``: a table cell whose visible text is over the limit.

    Docs: behavior/check-warnings.md#texttable_cell_length
    """

    def check_block(self, checked_file: CheckedFile, block: TextBlock) -> list[Problem]:
        """Return a warning, on its row's line, when the block is a table cell whose visible text is over the limit.

        Args:
            checked_file: The file the block is in, whose path and lines the warnings name.
            block: The text block that is measured when it is a table cell.
        """
        if not block.is_table_cell:
            return []
        length = sum(len(line.visible_text) for line in block.lines)
        if length <= self.limit:
            return []
        return [
            Problem.from_repo_path(
                checked_file.repo_path,
                checked_file.get_file_line_number(block.lines[0].line_number),
                self._describe_length(f"table cell {block.column_number}", length),
                kind_name=WarningKindName.TABLE_CELL_LENGTH,
            )
        ]


class DocSizeCheck(_LengthCheck, DocCheck, FileCheck):
    """The check of ``doc.size``: a file whose whole text, front matter and code blocks included, is over the limit.

    Docs: behavior/check-warnings.md#docsize
    """

    def check(self, doc: Doc) -> list[Problem]:
        """Return the doc's problems from :meth:`check_file`, or none when its rule set has ``body_checks = false``.

        Docs: behavior/check-warnings.md#what-the-text-warnings-read

        Args:
            doc: Parsed doc whose file length is measured.
        """
        if not doc.get_rule(BODY_CHECKS_OPTION):
            return []
        return self.check_file(doc.checked_file)

    def check_file(self, checked_file: CheckedFile) -> list[Problem]:
        """Return a warning without a line number when the file has more characters than the limit.

        Args:
            checked_file: File whose length is measured.
        """
        if checked_file.char_count <= self.limit:
            return []
        return [
            Problem.from_repo_path(
                checked_file.repo_path,
                None,
                self._describe_length("file", checked_file.char_count),
                kind_name=WarningKindName.DOC_SIZE,
            )
        ]


class SummaryLengthCheck(_LengthCheck, DocCheck):
    """The check of ``front_matter.summary_length``: a doc whose front-matter ``summary`` is over the limit.

    Docs: behavior/check-warnings.md#front_mattersummary_length
    """

    def check(self, doc: Doc) -> list[Problem]:
        """Return a warning on the doc's first line when its ``summary`` has more characters than the limit.

        Spaces and line breaks around the value do not count. A doc whose rule set has ``body_checks = false`` is
        measured too. A doc without a ``summary``, or with one that is not text, gets no warning.

        Args:
            doc: Parsed doc whose front matter is read.
        """
        summary = (doc.front_matter or {}).get("summary")
        if not isinstance(summary, str):
            return []
        length = len(summary.strip())
        if length <= self.limit:
            return []
        return [
            Problem(doc.path, 1, self._describe_length("summary", length), kind_name=WarningKindName.SUMMARY_LENGTH)
        ]


class SentenceEnds:
    """Where sentences end in a line's matching text, by a regular expression, without abbreviations and bold labels.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    BUILT_IN_ABBREVIATIONS: ClassVar[frozenset[str]] = frozenset({"e.g.", "i.e.", "etc.", "vs.", "cf."})
    """The abbreviations a sentence end in never counts, whatever the settings."""

    WORD_START_MARKS: ClassVar[str] = "([{\"'\u201c\u2018"
    """The brackets and quotes stripped from a word's start before it is compared with the abbreviations: ``([{``,
    straight quotes and opening curly quotes."""

    abbreviations: frozenset[str]
    """The built-in and the extra abbreviations, lowercased, each with its final period."""

    pattern: re.Pattern[str]
    """See :meth:`__init__`."""

    def __init__(self, pattern: re.Pattern[str], extra_abbreviations: tuple[str, ...]) -> None:
        """Set up the search with its expression and the project's abbreviations.

        Args:
            pattern: The regular expression whose matches are sentence ends.
            extra_abbreviations: The abbreviations the project adds to the built-in ones, each with its final period;
                they are compared without regard to case.
        """
        self.abbreviations = frozenset(
            abbreviation.lower() for abbreviation in self.BUILT_IN_ABBREVIATIONS | set(extra_abbreviations)
        )
        self.pattern = pattern

    def compute_end_positions(self, line: TextLine) -> list[int]:
        """Return the 0-based positions where the matches that are sentence ends of the line start.

        The ends are looked for in the line's matching text, made by ``_build_matching_text``, and the positions
        are in that text. Each match is one sentence end, except one that starts at either of the last two characters
        of the bold label that starts the line, or in a word that is an abbreviation.

        Docs: behavior/check-warnings.md#where-a-sentence-ends

        Args:
            line: The line whose segments are read.
        """
        matching_text, label_end_position = self._build_matching_text(line)
        return [
            match.start()
            for match in self.pattern.finditer(matching_text)
            if not self._is_at_label_end(match.start(), label_end_position)
            and not self._is_in_abbreviation(matching_text, match.start())
        ]

    @staticmethod
    def _is_at_label_end(match_position: int, label_end_position: int | None) -> bool:
        """Return whether a match starts at either of the last two characters of the line's bold label.

        For the default expression, the end mark is then the label's last character or the one right after it, so both
        ``**Built.** Text`` and ``**Built**. Text`` hold one sentence.

        Args:
            match_position: The 0-based position where the match starts in the line's matching text.
            label_end_position: The position just after the bold label that starts the line; None when it starts with
                none.
        """
        return label_end_position is not None and label_end_position - 2 <= match_position < label_end_position

    def _is_in_abbreviation(self, matching_text: str, match_position: int) -> bool:
        """Return whether the word a match starts in is an abbreviation, without brackets and quotes at its start.

        Args:
            matching_text: The line's matching text.
            match_position: The 0-based position where the match starts in the text.
        """
        return (
            self._get_word_at(matching_text, match_position).lstrip(self.WORD_START_MARKS).lower() in self.abbreviations
        )

    @staticmethod
    def _build_matching_text(line: TextLine) -> tuple[str, int | None]:
        """Return the text sentence ends are looked for in, and the position just after the line's bold label.

        The text is the line's visible text with each code span as an empty pair of backticks, so nothing inside one
        is looked at, and each link's text in square brackets. The position is None when the line starts with no bold
        label.

        Docs: behavior/check-warnings.md#where-a-sentence-ends

        Args:
            line: The line whose segments are read.
        """
        matching_text = ""
        label_end_position: int | None = None
        for segment in line.segments:
            match segment.mark:
                case SegmentMark.TEXT:
                    matching_text += segment.text
                case SegmentMark.CODE_SPAN:
                    matching_text += "``"
                case SegmentMark.LINK_TEXT:
                    matching_text += f"[{segment.text}]"
                case unknown_mark:
                    assert_never(unknown_mark)
            if segment.is_in_label:
                label_end_position = len(matching_text)
        return matching_text, label_end_position

    @staticmethod
    def _get_word_at(text: str, position: int) -> str:
        """Return the run of characters around a position of the text, up to the spaces on each side.

        The word is empty at a space and at the end of the text.

        Args:
            text: The text the word is in.
            position: The 0-based position in the text, at most its length.
        """
        end = position
        while end < len(text) and not text[end].isspace():
            end += 1
        if end == position:
            return ""
        start = position
        while start > 0 and not text[start - 1].isspace():
            start -= 1
        return text[start:end]


class SentencesPerLineCheck(_LengthCheck, TextBlockCheck):
    """The check of ``text.sentences_per_line``: a line over the limit that holds more than one sentence.

    Docs: behavior/check-warnings.md#textsentences_per_line
    """

    sentence_ends: SentenceEnds
    """See :meth:`__init__`."""

    def __init__(self, limit: int, sentence_ends: SentenceEnds) -> None:
        """Set up the check with its limit and how it finds sentence ends.

        Args:
            limit: The most characters a line may have and still hold several sentences without a warning.
            sentence_ends: The search for the sentence ends of a line.
        """
        super().__init__(limit)
        self.sentence_ends = sentence_ends

    def check_block(self, checked_file: CheckedFile, block: TextBlock) -> list[Problem]:
        """Return a warning for each line of a paragraph or heading over the limit that holds several sentences.

        A table cell gets none.

        Args:
            checked_file: The file the block is in, whose path and lines the warnings name.
            block: The text block whose lines are read.
        """
        if block.is_table_cell:
            return []
        problems: list[Problem] = []
        for line in block.lines:
            length = len(line.visible_text)
            if length <= self.limit:
                continue
            end_positions = self.sentence_ends.compute_end_positions(line)
            if end_positions:
                problems.append(
                    Problem.from_repo_path(
                        checked_file.repo_path,
                        checked_file.get_file_line_number(line.line_number),
                        f"{len(end_positions) + 1} sentences on one line of {length} characters; "
                        f"a line over {self.limit} characters holds one sentence",
                        kind_name=WarningKindName.SENTENCES_PER_LINE,
                    )
                )
        return problems


class NestedParenthesesCheck(TextBlockCheck):
    """The check of ``text.nested_parentheses``: a pair of parentheses inside another, in one text block.

    Each text block, table cells included, is matched on its own.

    Docs: behavior/check-warnings.md#textnested_parentheses
    """

    LOOKED_AT_MARKS: ClassVar[frozenset[SegmentMark]] = frozenset({SegmentMark.TEXT, SegmentMark.LINK_TEXT})
    """The segments whose parentheses are looked at. Those of code spans are not."""

    def check_block(self, checked_file: CheckedFile, block: TextBlock) -> list[Problem]:
        """Return a warning for each pair of parentheses that closes while another parenthesis is still open.

        Pairs on one line inside the same outer parenthesis give equal warnings, which the check prints once.

        Args:
            checked_file: The file the block is in, whose path and lines the warnings name.
            block: The text block whose parentheses are matched.
        """
        problems: list[Problem] = []
        # The line, within the file's text, of each "(" still open, the outermost first.
        open_line_numbers: list[int] = []
        for char, line_number in self._list_parentheses(block):
            if char == "(":
                open_line_numbers.append(line_number)
                continue
            if not open_line_numbers:
                continue  # a ")" with no "(" open, as after a list number, is passed over
            inner_line_number = open_line_numbers.pop()
            if open_line_numbers:
                problems.append(
                    Problem.from_repo_path(
                        checked_file.repo_path,
                        checked_file.get_file_line_number(inner_line_number),
                        "a parenthesis inside another: "
                        f"the outer one opens on line {checked_file.get_file_line_number(open_line_numbers[0])}",
                        kind_name=WarningKindName.NESTED_PARENTHESES,
                    )
                )
        return problems

    @classmethod
    def _list_parentheses(cls, block: TextBlock) -> list[tuple[Literal["(", ")"], int]]:
        """Return each ``(`` and ``)`` of the block's looked-at segments, in text order, with its line number.

        The line numbers are those within the file's text, after its front matter.

        Args:
            block: The text block whose segments are read.
        """
        parentheses: list[tuple[Literal["(", ")"], int]] = []
        for line in block.lines:
            for segment in line.segments:
                if segment.mark in cls.LOOKED_AT_MARKS:
                    for char in segment.text:
                        if char == "(" or char == ")":
                            parentheses.append((char, line.line_number))
        return parentheses


class DocumentTextBlockChecks(DocCheck, FileCheck):
    """The checks of the four kinds that read text blocks, run as one walk over a Markdown file's text blocks.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    parts: tuple[TextBlockCheck, ...]
    """The checks each text block is handed to, one for each of the four kinds that is not at level 0."""

    def __init__(self, check_settings: CheckSettings) -> None:
        """Set up a part for each kind that is not at level 0, with the kind's effective limit and extra settings.

        Args:
            check_settings: The effective settings of the check's warnings.
        """
        sentences_settings = check_settings.get_kind_settings(WarningKindName.SENTENCES_PER_LINE)
        # A part is built only when its kind is not at level 0, so a kind at level 0 costs no work.
        part_factory_by_kind: dict[WarningKindName, Callable[[], TextBlockCheck]] = {
            WarningKindName.LINE_LENGTH: lambda: LineLengthCheck(check_settings.get_limit(WarningKindName.LINE_LENGTH)),
            WarningKindName.TABLE_CELL_LENGTH: lambda: TableCellLengthCheck(
                check_settings.get_limit(WarningKindName.TABLE_CELL_LENGTH)
            ),
            WarningKindName.SENTENCES_PER_LINE: lambda: SentencesPerLineCheck(
                check_settings.get_limit(WarningKindName.SENTENCES_PER_LINE),
                SentenceEnds(
                    sentences_settings.get_extra(SENTENCE_END_SETTING),
                    sentences_settings.get_extra(EXTRA_ABBREVIATIONS_SETTING),
                ),
            ),
            WarningKindName.NESTED_PARENTHESES: NestedParenthesesCheck,
        }
        self.parts = tuple(
            part_factory()
            for kind_name, part_factory in part_factory_by_kind.items()
            if not check_settings.is_kind_off(kind_name)
        )

    def check(self, doc: Doc) -> list[Problem]:
        """Return the doc's problems from :meth:`check_file`, or none when its rule set has ``body_checks = false``.

        Docs: behavior/check-warnings.md#what-the-text-warnings-read

        Args:
            doc: Parsed doc whose body is read; the warnings are on the lines of its file.
        """
        if not doc.get_rule(BODY_CHECKS_OPTION):
            return []
        return self.check_file(doc.checked_file)

    def check_file(self, checked_file: CheckedFile) -> list[Problem]:
        """Return the warnings of every part for the file, walking its text blocks once.

        Args:
            checked_file: File whose text is read. The warnings are on its lines.
        """
        problems: list[Problem] = []
        for block in checked_file.markdown.text_blocks:
            for part in self.parts:
                problems.extend(part.check_block(checked_file, block))
        return problems
