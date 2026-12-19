"""The checks of the text warnings, which read the text blocks of a doc or the size of its file.

Docs: architecture/check-warnings.md#the-text-checks
Docs: behavior/check-warnings.md#what-the-text-warnings-read
"""

import abc
import re
from collections.abc import Callable
from typing import ClassVar, Literal, assert_never

from .docs import Doc
from .markdown import SegmentMark, TextBlock, TextLine
from .problems import DocCheck, Problem
from .rules import BODY_CHECKS_OPTION
from .warning_kinds import EXTRA_ABBREVIATIONS_SETTING, SENTENCE_END_SETTING, CheckSettings, WarningKindName


class TextBlockCheck(abc.ABC):
    """A check of one warning kind that reads a doc's text blocks one at a time.

    It runs as a part of :class:`DocumentTextBlockChecks`, which hands it each text block.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    SHOULD_WARN_ONCE_PER_LINE: ClassVar[bool] = False
    """Whether a file line keeps only the first of the check's warnings on it, also across the cells of a table row."""

    @abc.abstractmethod
    def check_block(self, doc: Doc, block: TextBlock) -> list[Problem]:
        """Return the warnings of one text block of a doc, in text order.

        Args:
            doc: The doc the block is in, whose path and file lines the warnings name.
            block: The text block that is read.
        """


class _LengthCheck:
    """A check that warns about each part of a doc whose length in characters is over a limit."""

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

    def check_block(self, doc: Doc, block: TextBlock) -> list[Problem]:
        """Return a warning for each line of a paragraph or heading whose visible text is over the limit.

        A table cell gets none.

        Args:
            doc: The doc the block is in, whose path and file lines the warnings name.
            block: The text block whose lines are measured.
        """
        if block.is_table_cell:
            return []
        problems: list[Problem] = []
        for line in block.lines:
            length = len(line.visible_text)
            if length > self.limit:
                problems.append(
                    Problem(
                        doc.path,
                        doc.get_file_line_number(line.line_number),
                        self._describe_length("line", length),
                        kind_name=WarningKindName.LINE_LENGTH,
                    )
                )
        return problems


class TableCellLengthCheck(_LengthCheck, TextBlockCheck):
    """The check of ``text.table_cell_length``: a table cell whose visible text is over the limit.

    Docs: behavior/check-warnings.md#texttable_cell_length
    """

    def check_block(self, doc: Doc, block: TextBlock) -> list[Problem]:
        """Return a warning, on its row's line, when the block is a table cell whose visible text is over the limit.

        Args:
            doc: The doc the block is in, whose path and file lines the warnings name.
            block: The text block that is measured when it is a table cell.
        """
        if not block.is_table_cell:
            return []
        length = sum(len(line.visible_text) for line in block.lines)
        if length <= self.limit:
            return []
        return [
            Problem(
                doc.path,
                doc.get_file_line_number(block.lines[0].line_number),
                self._describe_length(f"table cell {block.column_number}", length),
                kind_name=WarningKindName.TABLE_CELL_LENGTH,
            )
        ]


class DocSizeCheck(_LengthCheck, DocCheck):
    """The check of ``doc.size``: a doc whose whole file, front matter and code blocks included, is over the limit.

    Docs: behavior/check-warnings.md#docsize
    """

    def check(self, doc: Doc) -> list[Problem]:
        """Return a warning without a line number when the doc's file has more characters than the limit.

        A doc whose rule set has ``body_checks = false`` gets none.

        Docs: behavior/check-warnings.md#what-the-text-warnings-read

        Args:
            doc: Parsed doc whose file length is measured.
        """
        if not doc.get_rule(BODY_CHECKS_OPTION) or doc.file_char_count <= self.limit:
            return []
        return [
            Problem(
                doc.path, None, self._describe_length("doc", doc.file_char_count), kind_name=WarningKindName.DOC_SIZE
            )
        ]


class SentenceEnds:
    """Where sentences end in a line's matching text, by a regular expression, without abbreviations and bold labels.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    BUILT_IN_ABBREVIATIONS: ClassVar[frozenset[str]] = frozenset({"e.g.", "i.e.", "etc.", "vs.", "cf."})
    """The abbreviations a sentence end in never counts, whatever the settings."""

    END_MARKS: ClassVar[str] = ".?!"
    """The end marks the default expression knows; the last of them in a match is the match's end mark."""

    NEXT_SENTENCE_START_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"[^\W_]|`")
    """What shows that a sentence follows an end mark: a letter, a digit, or the backtick of a code span."""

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
            pattern: The regular expression whose matches are sentence ends, which must not match the empty string.
            extra_abbreviations: The abbreviations the project adds to the built-in ones, each with its final period;
                they are compared without regard to case.
        """
        self.abbreviations = frozenset(
            abbreviation.lower() for abbreviation in self.BUILT_IN_ABBREVIATIONS | set(extra_abbreviations)
        )
        self.pattern = pattern

    def compute_end_positions(self, line: TextLine) -> list[int]:
        """Return the 0-based positions of the end marks of the line's sentences that another one follows.

        The ends are looked for in the line's matching text, made by ``_build_matching_text``, and the positions
        are in that text. Matches may overlap, so an expression that also takes the next sentence's first letter
        misses no end. A match's end mark is its last ``.``, ``?`` or ``!``; in a match with none of them, as with an
        expression for other end marks, its last character that is not a space. A match is not counted when no
        letter, digit or code span follows its end mark, when its end mark is the last character of the bold label
        that starts the line or the one right after it, or when the word the end mark lies in is an abbreviation.

        Docs: behavior/check-warnings.md#where-a-sentence-ends

        Args:
            line: The line whose segments are read.
        """
        matching_text, label_end_position = self._build_matching_text(line)
        end_positions: list[int] = []
        last_mark_position = -1  # overlapping matches may find an end mark again
        match = self.pattern.search(matching_text)
        while match is not None:
            mark_position = self._compute_mark_position(match)
            if mark_position is not None and mark_position > last_mark_position:
                last_mark_position = mark_position
                if self._should_count(matching_text, mark_position, label_end_position):
                    end_positions.append(mark_position)
            match = self.pattern.search(matching_text, match.start() + 1)
        return end_positions

    def _should_count(self, matching_text: str, mark_position: int, label_end_position: int | None) -> bool:
        """Return whether an end mark ends a sentence another one follows, outside the label and an abbreviation.

        Args:
            matching_text: The line's matching text.
            mark_position: The 0-based position of the end mark in the text.
            label_end_position: The position just after the bold label that starts the line; None when it starts with
                none.
        """
        if not self.NEXT_SENTENCE_START_PATTERN.search(matching_text, mark_position + 1):
            return False  # a line's last sentence end is never counted
        # The label's last character, or the one right after it, ends the label and not a sentence: both
        # "**Built.** Text" and "**Built**. Text" hold one sentence.
        if label_end_position is not None and mark_position in (label_end_position - 1, label_end_position):
            return False
        word = self._get_word_around(matching_text, mark_position).lstrip(self.WORD_START_MARKS)
        return word.lower() not in self.abbreviations

    @classmethod
    def _compute_mark_position(cls, match: re.Match[str]) -> int | None:
        """Return the 0-based position of a match's end mark in the searched text; None when the match is all spaces.

        Args:
            match: A match of the sentence end expression.
        """
        found_text = match.group()
        mark_offset = max(found_text.rfind(end_mark) for end_mark in cls.END_MARKS)
        if mark_offset < 0:  # a project's expression for other end marks, such as a semicolon
            mark_offset = len(found_text.rstrip()) - 1
        return match.start() + mark_offset if mark_offset >= 0 else None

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
    def _get_word_around(text: str, position: int) -> str:
        """Return the run of characters around a position of the text, up to the spaces on each side.

        Args:
            text: The text the word is in.
            position: The 0-based position of a character of the word, not a space.
        """
        start = position
        while start > 0 and not text[start - 1].isspace():
            start -= 1
        end = position + 1
        while end < len(text) and not text[end].isspace():
            end += 1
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

    def check_block(self, doc: Doc, block: TextBlock) -> list[Problem]:
        """Return a warning for each line of a paragraph or heading over the limit that holds several sentences.

        A table cell gets none.

        Args:
            doc: The doc the block is in, whose path and file lines the warnings name.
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
                    Problem(
                        doc.path,
                        doc.get_file_line_number(line.line_number),
                        f"{len(end_positions) + 1} sentences on one line of {length} characters; "
                        f"a line over {self.limit} characters holds one sentence",
                        kind_name=WarningKindName.SENTENCES_PER_LINE,
                    )
                )
        return problems


class NestedParenthesesCheck(TextBlockCheck):
    """The check of ``text.nested_parentheses``: a pair of parentheses inside another, in one text block.

    Each text block, table cells included, is matched on its own. A line gets one warning, the one that names the
    outermost parenthesis around the first inner pair that opens on it, also when several cells of a table row on it
    hold inner pairs.

    Docs: behavior/check-warnings.md#textnested_parentheses
    """

    LOOKED_AT_MARKS: ClassVar[frozenset[SegmentMark]] = frozenset({SegmentMark.TEXT, SegmentMark.LINK_TEXT})
    """The segments whose parentheses are looked at; those of code spans and autolink addresses are not."""

    SHOULD_WARN_ONCE_PER_LINE: ClassVar[bool] = True

    def check_block(self, doc: Doc, block: TextBlock) -> list[Problem]:
        """Return the warnings of one text block: one for each closed pair inside another, in opening order.

        Args:
            doc: The doc the block is in, whose path and file lines the warnings name.
            block: The text block whose parentheses are matched.
        """
        parentheses = self._list_parentheses(block)  # each "(" or ")", in text order, with its body line number
        # A parenthesis is known by its index in the list. Each ")" closes the nearest "(" before it that is still
        # open, the top of the stack; the bottom of the stack is the outermost "(" still open.
        open_stack: list[int] = []
        # a "(" opened inside another -> the outermost "(" open at that point
        outer_index_by_inner_index: dict[int, int] = {}
        close_line_number_by_open_index: dict[int, int] = {}  # a closed "(" -> the body line of its ")"
        for index, (char, line_number) in enumerate(parentheses):
            if char == "(":
                if open_stack:
                    outer_index_by_inner_index[index] = open_stack[0]
                open_stack.append(index)
            elif open_stack:  # a ")" with no "(" open, as after a list number, is passed over
                close_line_number_by_open_index[open_stack.pop()] = line_number
        problems: list[Problem] = []
        for inner_index, outer_index in outer_index_by_inner_index.items():
            if inner_index not in close_line_number_by_open_index:
                continue  # only a closed "(" is an inner pair
            _, line_number = parentheses[inner_index]
            _, outer_line_number = parentheses[outer_index]
            if outer_index in close_line_number_by_open_index:
                close_file_line_number = doc.get_file_line_number(close_line_number_by_open_index[outer_index])
                end_phrase = f"closes on line {close_file_line_number}"
            else:
                last_file_line_number = doc.get_file_line_number(block.lines[-1].line_number)
                end_phrase = f"is not closed before its text block ends on line {last_file_line_number}"
            problems.append(
                Problem(
                    doc.path,
                    doc.get_file_line_number(line_number),
                    "a parenthesis inside another: "
                    f"the outer one opens on line {doc.get_file_line_number(outer_line_number)} and {end_phrase}",
                    kind_name=WarningKindName.NESTED_PARENTHESES,
                )
            )
        return problems

    @classmethod
    def _list_parentheses(cls, block: TextBlock) -> list[tuple[Literal["(", ")"], int]]:
        """Return each ``(`` and ``)`` of the block's looked-at segments, in text order, with its body line number.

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


class DocumentTextBlockChecks(DocCheck):
    """The checks of the four kinds that read text blocks, run as one walk over a doc's text blocks.

    Docs: architecture/check-warnings.md#the-text-checks
    """

    parts: tuple[TextBlockCheck, ...]
    """The checks each text block is handed to, one for each of the four kinds that is not turned off."""

    def __init__(self, check_settings: CheckSettings) -> None:
        """Set up a part for each kind that is not turned off, with the kind's effective limit and extra settings.

        Args:
            check_settings: The effective settings of the check's warnings.
        """
        sentences_settings = check_settings.get_kind_settings(WarningKindName.SENTENCES_PER_LINE)
        # A part is built only when its kind is on, so a turned-off kind costs no work.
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
        """Return the warnings of every part for the doc, walking its text blocks once.

        A doc whose rule set has ``body_checks = false`` gets none.

        Docs: behavior/check-warnings.md#what-the-text-warnings-read

        Args:
            doc: Parsed doc whose body is read; the warnings are on the lines of its file.
        """
        if not doc.get_rule(BODY_CHECKS_OPTION):
            return []
        problems: list[Problem] = []
        # (a part, a file line) that has a warning of a part that warns once per line
        warned_part_line_numbers: set[tuple[TextBlockCheck, int | None]] = set()
        for block in doc.body_markdown.text_blocks:  # in document order, so a row's first cell keeps its warning
            for part in self.parts:
                for problem in part.check_block(doc, block):
                    if part.SHOULD_WARN_ONCE_PER_LINE:
                        warned_part_line_number = (part, problem.line_number)
                        if warned_part_line_number in warned_part_line_numbers:
                            continue
                        warned_part_line_numbers.add(warned_part_line_number)
                    problems.append(problem)
        return problems
