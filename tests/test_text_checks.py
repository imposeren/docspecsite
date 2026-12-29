from pathlib import Path

import pytest
from conftest import add_files, write_config, write_doc, write_guides

from docspecsite.check import Checker, TitleCheck
from docspecsite.cli import main
from docspecsite.docs import CheckedFile
from docspecsite.text_checks import (
    DocSizeCheck,
    DocumentTextBlockChecks,
    LineLengthCheck,
    NestedParenthesesCheck,
    SentencesPerLineCheck,
    SummaryLengthCheck,
    TableCellLengthCheck,
    TextBlockCheck,
)
from docspecsite.warning_kinds import CheckSettings, WarningKindName

# write_doc's default front matter ends on line 9, so the body it writes starts on line 11.
FIRST_BODY_LINE_NUMBER = 11
# With only the fields SHORT_FRONT_MATTER leaves, the front matter ends on line 5 and the body starts on line 7.
SHORT_FIRST_BODY_LINE_NUMBER = 7
# A line length over the 120-character limit of text.sentences_per_line, and under the other kinds' limits.
SENTENCE_CHECK_LINE_LENGTH = 150
SHORT_FRONT_MATTER: dict[str, object] = {"summary": None, "components": None, "tags": None, "related": None}


def find_warnings(root: Path) -> list[str]:
    return [str(problem) for problem in Checker(root).run() if problem.is_warning]


def make_line(length: int, middle: str = "") -> str:
    """Return a line of words without punctuation, ``length`` characters long with ``middle`` in its middle.

    The line neither starts nor ends with a space, which Markdown would drop.
    """
    filler_length = length - len(middle)
    if filler_length < 0:
        raise ValueError(f"the middle is longer than the line: {middle!r}")
    word = "word "
    words = (word * (filler_length // len(word) + 1))[:filler_length]
    if words.endswith(" "):
        words = words[:-1] + "s"
    half = filler_length // 2
    return words[:half] + middle + words[half:]


def write_doc_at_lines(root: Path, path: str, lines_by_number: dict[int, str], **front_matter: object) -> Path:
    """Write a doc with ``write_doc``, each given line on its 1-based file line and empty lines between."""
    body_line_number = write_doc(root, path, "", **front_matter).read_text(encoding="utf-8").count("\n") + 1
    if min(lines_by_number) < body_line_number:
        raise ValueError(f"the front matter of {path} reaches line {body_line_number - 1}")
    body_lines = [lines_by_number.get(number, "") for number in range(body_line_number, max(lines_by_number) + 1)]
    return write_doc(root, path, "\n".join(body_lines) + "\n", **front_matter)


def write_doc_of_size(root: Path, path: str, size_chars: int, start_text: str = "") -> None:
    """Write ``docs/<path>`` as ``start_text`` padded with short filler lines to exactly ``size_chars`` characters."""
    filler_length = size_chars - len(start_text)
    if filler_length < 0:
        raise ValueError(f"the start of {path} is longer than {size_chars} characters")
    filler_line = "filler text\n"
    filler = (filler_line * (filler_length // len(filler_line) + 1))[:filler_length]
    add_files(root, {f"docs/{path}": (start_text + filler).encode()})


def test_line_at_limit_passes(tmp_path: Path):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(800)})
    assert find_warnings(tmp_path) == []


def test_line_over_limit_warns_with_share_over_limit(tmp_path: Path):
    write_doc_at_lines(tmp_path, "behavior/commands/check.md", {39: make_line(1674)})
    assert find_warnings(tmp_path) == [
        (
            "warning(level=2): text.line_length: docs/behavior/commands/check.md:39: "
            "line of 1674 characters, 109% over the limit of 800"
        )
    ]


@pytest.mark.parametrize(
    ("length", "share"),
    [(1599, "99% over the limit of 800"), (805, "just over the limit of 800")],
)
def test_share_is_rounded_down_and_under_one_percent_is_just_over(tmp_path: Path, length: int, share: str):
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {SHORT_FIRST_BODY_LINE_NUMBER: make_line(length)}, **SHORT_FRONT_MATTER
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{SHORT_FIRST_BODY_LINE_NUMBER}: "
            f"line of {length} characters, {share}"
        )
    ]


def test_limit_setting_changes_limit(tmp_path: Path):
    write_config(tmp_path, "[check.warnings.text.line_length]\nlimit = 100\n")
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(101)})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 101 characters, 1% over the limit of 100"
        )
    ]


@pytest.mark.parametrize(
    "prefix",
    [pytest.param("# ", id="heading"), pytest.param("- ", id="list item"), pytest.param("> ", id="block quote")],
)
def test_heading_list_item_and_block_quote_line_are_measured_without_their_marks(tmp_path: Path, prefix: str):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: prefix + make_line(900)})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 900 characters, 12% over the limit of 800"
        )
    ]


def test_every_line_of_paragraph_is_measured_on_its_own(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: make_line(500),
            FIRST_BODY_LINE_NUMBER + 1: make_line(500),
            FIRST_BODY_LINE_NUMBER + 2: make_line(500),
        },
    )
    assert find_warnings(tmp_path) == []


@pytest.mark.parametrize("line_break", [pytest.param("\\", id="backslash"), pytest.param("  ", id="two spaces")])
def test_hard_line_break_ends_measured_line(tmp_path: Path, line_break: str):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: make_line(500) + line_break, FIRST_BODY_LINE_NUMBER + 1: make_line(500)},
    )
    assert find_warnings(tmp_path) == []


def test_link_target_does_not_count(tmp_path: Path):
    link = "[here](https://example.com/" + "t" * 580 + ")"  # 4 characters of text, a target of 600
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(496 + len(link), link)})
    assert find_warnings(tmp_path) == []


def test_code_span_counts(tmp_path: Path):
    code_span = "`" + "c" * 600 + "`"
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(300 + len(code_span), code_span)}
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 900 characters, 12% over the limit of 800"
        )
    ]


def test_link_text_and_image_alt_text_count(tmp_path: Path):
    link_and_image = "[" + "l" * 300 + "](https://example.com/a) ![" + "a" * 200 + "](https://example.com/i.png)"
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(400 + len(link_and_image), link_and_image)}
    )
    # 400 of text, 300 of link text, the space between and 200 of alternative text
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 901 characters, 12% over the limit of 800"
        )
    ]


def test_image_alt_text_counts_without_its_marks_and_link_targets(tmp_path: Path):
    image = "![**bold** [link](https://example.com/" + "t" * 580 + ")](https://example.com/i.png)"  # alt "bold link"
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(791 + len(image), image)})
    assert find_warnings(tmp_path) == []


def test_address_of_autolink_counts(tmp_path: Path):
    autolink = "<https://example.com/" + "t" * 480 + ">"  # an address of 500 characters
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(400 + len(autolink), autolink)})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 900 characters, 12% over the limit of 800"
        )
    ]


def test_table_row_is_not_measured_as_line(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b | c | d | e |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - | - | - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| " + " | ".join([make_line(180)] * 5) + " |",
        },
    )
    assert find_warnings(tmp_path) == []


@pytest.mark.parametrize(
    "file_text",
    [
        pytest.param("---\ntitle: setup\n---\n\n```\n" + make_line(900) + "\n```\n", id="fenced code block"),
        pytest.param("---\ntitle: setup\n---\n\nIntro.\n\n    " + make_line(900) + "\n", id="indented code block"),
        pytest.param("---\ntitle: " + make_line(900) + "\n---\n\n# Setup\n", id="front matter"),
        pytest.param(
            "---\ntitle: setup\n---\n\n[ref]: https://example.com/" + "t" * 873 + "\n", id="link target definition"
        ),
    ],
)
def test_parts_reader_does_not_see_as_lines_are_not_measured(tmp_path: Path, file_text: str):
    add_files(tmp_path, {"docs/guides/setup.md": file_text.encode()})
    assert find_warnings(tmp_path) == []


def test_length_counts_characters_not_bytes(tmp_path: Path):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: "é" * 801})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "line of 801 characters, just over the limit of 800"
        )
    ]


@pytest.mark.parametrize(
    ("start_text", "line_number"),
    [pytest.param("", 3, id="no front matter"), pytest.param("---\ntitle: [\n---\n\n", 7, id="invalid YAML")],
)
def test_doc_whose_front_matter_does_not_load_is_measured_on_its_file_lines(
    tmp_path: Path, start_text: str, line_number: int
):
    add_files(tmp_path, {"docs/guides/setup.md": f"{start_text}# Setup\n\n{make_line(900)}\n".encode()})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.line_length: docs/guides/setup.md:{line_number}: "
            "line of 900 characters, 12% over the limit of 800"
        )
    ]


def test_cell_at_limit_passes(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b | c |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| x | y | " + make_line(200) + " |",
        },
    )
    assert find_warnings(tmp_path) == []


def test_cell_over_limit_warns_on_line_of_its_row(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "architecture/statuses.md",
        {39: "| a | b | c |", 40: "| - | - | - |", 41: "| x | y | " + make_line(203) + " |"},
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=1): text.table_cell_length: docs/architecture/statuses.md:41: "
            "table cell 3 of 203 characters, 1% over the limit of 200"
        )
    ]


def test_cell_one_character_over_limit_warns_just_over(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            SHORT_FIRST_BODY_LINE_NUMBER: "| a | b |",
            SHORT_FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            SHORT_FIRST_BODY_LINE_NUMBER + 2: "| " + make_line(201) + " | y |",
        },
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=1): text.table_cell_length: docs/guides/setup.md:{SHORT_FIRST_BODY_LINE_NUMBER + 2}: "
            "table cell 1 of 201 characters, just over the limit of 200"
        )
    ]


def test_row_with_two_cells_over_limit_gets_warning_for_each_on_its_line(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {7: "| a | b | c |", 8: "| - | - | - |", 9: "| " + make_line(201) + " | y | " + make_line(300) + " |"},
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=1): text.table_cell_length: docs/guides/setup.md:9: "
            "table cell 1 of 201 characters, just over the limit of 200"
        ),
        (
            "warning(level=1): text.table_cell_length: docs/guides/setup.md:9: "
            "table cell 3 of 300 characters, 50% over the limit of 200"
        ),
    ]


def test_spaces_around_cell_do_not_count(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| x |" + " " * 5 + make_line(200) + " " * 5 + "|",  # 10 spaces around the text
        },
    )
    assert find_warnings(tmp_path) == []


def test_header_cell_is_measured(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | " + make_line(250) + " |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| x | y |",
        },
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=1): text.table_cell_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "table cell 2 of 250 characters, 25% over the limit of 200"
        )
    ]


def test_empty_cell_keeps_column_numbers(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| | " + make_line(250) + " |",
        },
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=1): text.table_cell_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER + 2}: "
            "table cell 2 of 250 characters, 25% over the limit of 200"
        )
    ]


def test_link_target_in_cell_does_not_count(tmp_path: Path):
    link = "[here](https://example.com/" + "t" * 280 + ")"  # 4 characters of text, a target of 300
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| x | " + make_line(96 + len(link), link) + " |",
        },
    )
    assert find_warnings(tmp_path) == []


def test_doc_at_size_limit_passes(tmp_path: Path):
    write_doc_of_size(tmp_path, "guides/big.md", 30000)
    assert find_warnings(tmp_path) == []


@pytest.mark.parametrize(
    ("path", "size_chars", "share"),
    [
        ("architecture/docs-tooling.md", 56012, "86% over the limit of 30000"),
        ("guides/big.md", 30100, "just over the limit of 30000"),
    ],
)
def test_doc_over_size_limit_warns_without_line_number(tmp_path: Path, path: str, size_chars: int, share: str):
    write_doc_of_size(tmp_path, path, size_chars)
    assert find_warnings(tmp_path) == [
        f"warning(level=2): doc.size: docs/{path}: file of {size_chars} characters, {share}"
    ]


def test_front_matter_and_code_blocks_count_toward_size(tmp_path: Path):
    front_matter_text = "---\ntitle: " + make_line(4984) + "\n---\n"  # 5000 characters
    code_block_text = "```\n" + "code line\n" * 599 + "```\n"  # about 6000 characters
    write_doc_of_size(tmp_path, "guides/big.md", 31000, front_matter_text + code_block_text)  # and 20000 of text
    assert find_warnings(tmp_path) == [
        "warning(level=2): doc.size: docs/guides/big.md: file of 31000 characters, 3% over the limit of 30000"
    ]


def test_size_warning_comes_before_line_warnings_of_its_doc(tmp_path: Path):
    write_doc_of_size(tmp_path, "guides/big.md", 31000, "# Big\n\n" + make_line(900) + "\n\n")
    assert find_warnings(tmp_path) == [
        "warning(level=2): doc.size: docs/guides/big.md: file of 31000 characters, 3% over the limit of 30000",
        "warning(level=2): text.line_length: docs/guides/big.md:3: line of 900 characters, 12% over the limit of 800",
    ]


def test_summary_at_limit_passes(tmp_path: Path):
    write_doc(tmp_path, "guides/setup.md", summary=make_line(200))
    warnings = find_warnings(tmp_path)
    assert warnings == []


def test_summary_over_limit_warns_on_first_line_of_doc(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_guides(docs_tree)
    write_doc(docs_tree, "guides/setup.md", "# Setup\n", summary=make_line(361))
    exit_code = main(["--repo", str(docs_tree), "check"])
    assert exit_code == 0
    assert capsys.readouterr() == (
        (
            "warning(level=1): front_matter.summary_length: docs/guides/setup.md:1: "
            "summary of 361 characters, 80% over the limit of 200\n"
        ),
        "1 warning(s)\n",
    )


def test_line_breaks_around_summary_do_not_count(tmp_path: Path):
    # The YAML block keeps the line break after its last line as a part of the value.
    add_files(tmp_path, {"docs/guides/setup.md": f"---\nsummary: |\n  {make_line(200)}\n---\n".encode()})
    warnings = find_warnings(tmp_path)
    assert warnings == []


def test_backticks_count_toward_summary_length(tmp_path: Path):
    write_doc(tmp_path, "guides/setup.md", summary=make_line(201, "`code`"))
    warnings = find_warnings(tmp_path)
    assert warnings == [
        (
            "warning(level=1): front_matter.summary_length: docs/guides/setup.md:1: "
            "summary of 201 characters, just over the limit of 200"
        )
    ]


def test_summary_is_measured_where_body_is_not_checked(tmp_path: Path):
    write_config(tmp_path, '[doc_kinds.raw]\nmatch = ["guides/raw/*"]\nbody_checks = false\n')
    write_doc(tmp_path, "guides/raw/log.md", summary=make_line(361))
    warnings = find_warnings(tmp_path)
    assert warnings == [
        (
            "warning(level=1): front_matter.summary_length: docs/guides/raw/log.md:1: "
            "summary of 361 characters, 80% over the limit of 200"
        )
    ]


def test_limit_setting_changes_summary_limit(tmp_path: Path):
    write_config(tmp_path, "[check.warnings.front_matter.summary_length]\nlimit = 100\n")
    write_doc(tmp_path, "guides/setup.md", summary=make_line(150))
    warnings = find_warnings(tmp_path)
    assert warnings == [
        (
            "warning(level=1): front_matter.summary_length: docs/guides/setup.md:1: "
            "summary of 150 characters, 50% over the limit of 100"
        )
    ]


def test_summary_that_is_not_text_gets_only_problem(tmp_path: Path):
    write_doc(tmp_path, "guides/setup.md", "# Setup\n", summary=[make_line(361)])
    summary_problem_lines = [line for line in map(str, Checker(tmp_path).run()) if "summary" in line]
    assert summary_problem_lines == ['docs/guides/setup.md:1: "summary" must be a non-empty string']


def test_kind_off_for_doc_leaves_other_kinds_on_for_it(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.doc.size]\noff_for_paths = ["docs/scenarios/**"]\n')
    write_doc_of_size(tmp_path, "behavior/export.md", 31000)
    write_doc_of_size(tmp_path, "scenarios/export.md", 31000, "# Export\n\n" + make_line(900) + "\n\n")
    assert find_warnings(tmp_path) == [
        "warning(level=2): doc.size: docs/behavior/export.md: file of 31000 characters, 3% over the limit of 30000",
        (
            "warning(level=2): text.line_length: docs/scenarios/export.md:3: "
            "line of 900 characters, 12% over the limit of 800"
        ),
    ]


def test_long_line_with_one_sentence_passes(tmp_path: Path):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(399) + "."})
    assert find_warnings(tmp_path) == []


def test_two_sentences_on_line_at_limit_pass(tmp_path: Path):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(120, " It ends here. Then ")})
    assert find_warnings(tmp_path) == []


def test_two_sentences_on_line_one_character_over_limit_warn(tmp_path: Path):
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(121, " It ends here. Then ")})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            "2 sentences on one line of 121 characters; a line over 120 characters holds one sentence"
        )
    ]


def test_long_line_with_three_sentences_warns(tmp_path: Path):
    write_doc_at_lines(tmp_path, "behavior/site.md", {55: make_line(412, " It ends here. Then it ends again. Then ")})
    assert find_warnings(tmp_path) == [
        (
            "warning(level=2): text.sentences_per_line: docs/behavior/site.md:55: "
            "3 sentences on one line of 412 characters; a line over 120 characters holds one sentence"
        )
    ]


@pytest.mark.parametrize(
    ("middle", "hidden_length"),
    [
        ("It ends here. Then", 0),
        ("It ends here? Then", 0),
        ("It ends here! Then", 0),
        ("the end. the next", 0),
        pytest.param("It ends here. `code` starts one", 2, id="code span"),  # the two backticks
        pytest.param("It ends here. [a link](x.md)", 8, id="link"),  # the brackets and "(x.md)"
    ],
)
def test_sentence_end_is_found(tmp_path: Path, middle: str, hidden_length: int):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH + hidden_length, f" {middle} ")},
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"2 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


@pytest.mark.parametrize(
    "middle",
    [
        "version 3.5 is",
        "see Fig. 3",
        "it works.) Then",
        "e.g. a list",
        "i.e. a list",
        "etc. and more",
        "vs. the old way",
        "cf. the other page",
        "E.g. a list",
        "(e.g. a list",
        "\u201ce.g. a list",
        "`one. two`",
    ],
)
def test_no_sentence_end_is_counted(tmp_path: Path, middle: str):
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH, f" {middle} ")}
    )
    assert find_warnings(tmp_path) == []


def test_replaced_sentence_end_that_matches_empty_string_at_end_of_line_is_counted(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.text.sentences_per_line]\nsentence_end = "$"\n')
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH - 1) + "."}
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"2 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


@pytest.mark.parametrize(
    "start", ["**Changed, not built yet.** The old form works", "**Changed, not built yet**. The old form works"]
)
def test_bold_label_at_start_of_line_is_not_sentence(tmp_path: Path, start: str):
    visible_start_length = len(start.replace("**", ""))
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: start + " " + make_line(SENTENCE_CHECK_LINE_LENGTH - visible_start_length - 1)},
    )
    assert find_warnings(tmp_path) == []


def test_sentence_ends_inside_and_after_bold_label_are_counted(tmp_path: Path):
    start = "**One. Two.** It ends here. "
    write_doc_at_lines(tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: start + make_line(126)})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"3 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


def test_sentence_ends_in_bold_run_in_middle_of_line_are_counted(tmp_path: Path):
    # the two pairs of asterisks make the source 4 characters longer than the visible text
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH + 4, " Some text. **A bold run.** More text ")},
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"3 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


@pytest.mark.parametrize("entry", ["approx.", "approx"])
def test_project_adds_abbreviation(tmp_path: Path, entry: str):
    write_config(tmp_path, f'[check.warnings.text.sentences_per_line]\nextra_abbreviations = ["{entry}"]\n')
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH, " approx. a hundred ")},
    )
    assert find_warnings(tmp_path) == []


def test_without_setting_abbreviation_ends_sentence(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH, " approx. a hundred ")},
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"2 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


def test_project_replaces_sentence_end(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.text.sentences_per_line]\nsentence_end = "\\\\S;\\\\s+"\n')
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH, " one; two ")}
    )
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=2): text.sentences_per_line: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER}: "
            f"2 sentences on one line of {SENTENCE_CHECK_LINE_LENGTH} characters; "
            "a line over 120 characters holds one sentence"
        )
    ]


def test_abbreviations_apply_to_replaced_sentence_end(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.text.sentences_per_line]\nsentence_end = "\\\\S[.?!]\\\\s+"\n')
    write_doc_at_lines(
        tmp_path, "guides/setup.md", {FIRST_BODY_LINE_NUMBER: make_line(SENTENCE_CHECK_LINE_LENGTH, " e.g. 12 items ")}
    )
    assert find_warnings(tmp_path) == []


def test_sentences_in_table_cell_are_not_counted(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "| a | b |",
            FIRST_BODY_LINE_NUMBER + 1: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 2: "| x | "
            + make_line(SENTENCE_CHECK_LINE_LENGTH, " It ends here. Then it ends again. Then ")
            + " |",
        },
    )
    assert find_warnings(tmp_path) == []


def test_strict_fails_on_table_cell_warning_of_level_1(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_guides(docs_tree)
    write_doc_at_lines(
        docs_tree,
        "guides/setup.md",
        {
            FIRST_BODY_LINE_NUMBER: "# Setup",
            FIRST_BODY_LINE_NUMBER + 2: "| a | b |",
            FIRST_BODY_LINE_NUMBER + 3: "| - | - |",
            FIRST_BODY_LINE_NUMBER + 4: "| x | " + make_line(250) + " |",
        },
    )
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == 1
    assert capsys.readouterr() == (
        (
            f"warning(level=1): text.table_cell_length: docs/guides/setup.md:{FIRST_BODY_LINE_NUMBER + 4}: "
            "table cell 2 of 250 characters, 25% over the limit of 200\n"
        ),
        "1 warning(s)\n",
    )


def test_big_doc_does_not_fail_with_fail_on_3(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_guides(docs_tree)
    write_config(docs_tree, "[check]\nfail_on = 3\n")
    write_doc_of_size(
        docs_tree, "guides/setup.md", 31000, (docs_tree / "docs/guides/setup.md").read_text(encoding="utf-8") + "\n"
    )
    assert main(["--repo", str(docs_tree), "check"]) == 0
    assert capsys.readouterr() == (
        "warning(level=2): doc.size: docs/guides/setup.md: file of 31000 characters, 3% over the limit of 30000\n",
        "1 warning(s)\n",
    )


def test_pair_inside_pair_warns(tmp_path: Path):
    write_doc_at_lines(tmp_path, "x.md", {20: "A sentence (with an aside (and a second one) in it) ends here"})
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:20: "
            "a parenthesis inside another: the outer one opens on line 20"
        )
    ]


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("A sentence (with one aside) and (another one) ends here", id="pairs next to each other"),
        pytest.param("Step 1) comes first and (an aside) follows", id="list number in the text"),
        pytest.param("- a) the first choice (b) later", id="list letter before a pair"),
        pytest.param("A sentence (see [the guide](guide.md)) ends here", id="link inside a pair"),
        pytest.param("A sentence (it calls `f(g(x))` once) ends here", id="code span"),
        pytest.param("A sentence (see [the page](page_(2).md)) ends here", id="link target"),
        pytest.param("A sentence (with an aside (that never closes", id="unclosed inside unclosed"),
    ],
)
def test_no_nested_parenthesis_is_found(tmp_path: Path, line: str):
    write_doc_at_lines(tmp_path, "x.md", {FIRST_BODY_LINE_NUMBER: line})
    assert find_warnings(tmp_path) == []


def test_pair_inside_table_cell_warns(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {7: "| a | b |", 8: "| - | - |", 9: "| x | an aside (and (another one)) |"},
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:9: "
            "a parenthesis inside another: the outer one opens on line 9"
        )
    ]


def test_line_gets_one_warning_however_many_inner_pairs(tmp_path: Path):
    write_doc_at_lines(tmp_path, "x.md", {7: "A (b (c) and (d) and (e)) f"}, **SHORT_FRONT_MATTER)
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:7: "
            "a parenthesis inside another: the outer one opens on line 7"
        )
    ]


@pytest.mark.parametrize(
    ("line", "warnings"),
    [
        pytest.param(
            make_line(900, " an aside (and (another one)) "),
            [
                (
                    "warning(level=3): text.nested_parentheses: docs/x.md:7: "
                    "a parenthesis inside another: the outer one opens on line 7"
                ),
                "warning(level=2): text.line_length: docs/x.md:7: line of 900 characters, 12% over the limit of 800",
            ],
            id="line length",
        ),
        pytest.param(
            make_line(150, " an aside (and (another one)). Then "),
            [
                (
                    "warning(level=2): text.sentences_per_line: docs/x.md:7: "
                    "2 sentences on one line of 150 characters; a line over 120 characters holds one sentence"
                ),
                (
                    "warning(level=3): text.nested_parentheses: docs/x.md:7: "
                    "a parenthesis inside another: the outer one opens on line 7"
                ),
            ],
            id="sentences per line",
        ),
    ],
)
def test_line_over_limit_with_nested_pair_gets_both_warnings(tmp_path: Path, line: str, warnings: list[str]):
    write_doc_at_lines(tmp_path, "x.md", {7: line}, **SHORT_FRONT_MATTER)
    assert find_warnings(tmp_path) == warnings


def test_cell_over_limit_with_nested_pair_gets_both_warnings(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {7: "| a | b |", 8: "| - | - |", 9: "| x | " + make_line(250, " an aside (and (another one)) ") + " |"},
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:9: "
            "a parenthesis inside another: the outer one opens on line 9"
        ),
        (
            "warning(level=1): text.table_cell_length: docs/x.md:9: "
            "table cell 2 of 250 characters, 25% over the limit of 200"
        ),
    ]


def test_outer_pair_closed_on_later_line_is_named_by_line_it_opens_on(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {20: "An aside (that opens here and", 21: "holds a (second one) before it closes) ends here"},
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:21: "
            "a parenthesis inside another: the outer one opens on line 20"
        )
    ]


def test_line_gets_warning_for_each_line_outer_parenthesis_opens_on(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {7: "An aside (that opens here and", 8: "holds a (pair)) before (another (pair)) here"},
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:8: "
            "a parenthesis inside another: the outer one opens on line 7"
        ),
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:8: "
            "a parenthesis inside another: the outer one opens on line 8"
        ),
    ]


def test_unclosed_outer_parenthesis_is_named_by_its_line(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {
            9: "A paragraph (whose aside never closes",
            10: "runs on",
            11: "and on",
            12: "past a (pair) here",
            13: "and on",
            14: "to its end.",
            16: "A next paragraph (with a pair) is a text block of its own.",
        },
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:12: "
            "a parenthesis inside another: the outer one opens on line 9"
        )
    ]


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(
            ["- The first paragraph (whose aside never closes", "", "  The second paragraph holds a (pair) here."],
            id="list item paragraphs",
        ),
        pytest.param(
            ["> The first paragraph (whose aside never closes", ">", "> The second paragraph holds a (pair) here."],
            id="block quote paragraphs",
        ),
        pytest.param(
            ["# A heading (whose aside never closes", "The paragraph below holds a (pair) here."],
            id="heading and paragraph",
        ),
    ],
)
def test_unclosed_parenthesis_ends_with_its_paragraph_or_heading(tmp_path: Path, lines: list[str]):
    write_doc_at_lines(tmp_path, "x.md", {FIRST_BODY_LINE_NUMBER + offset: line for offset, line in enumerate(lines)})
    assert find_warnings(tmp_path) == []


def test_three_levels_name_outermost_parenthesis(tmp_path: Path):
    write_doc_at_lines(
        tmp_path,
        "x.md",
        {
            7: "One (outer aside that opens here and",
            8: "holds (a second (and a third) one) before",
            9: "the outer one closes) ends here",
        },
        **SHORT_FRONT_MATTER,
    )
    assert find_warnings(tmp_path) == [
        (
            "warning(level=3): text.nested_parentheses: docs/x.md:8: "
            "a parenthesis inside another: the outer one opens on line 7"
        )
    ]


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("Read [see (a (b))](x.md) now", id="link text"),
        pytest.param("Read this (see <https://example.com/a_(b)>) now", id="address in angle brackets"),
    ],
)
def test_parentheses_in_link_text_are_looked_at(tmp_path: Path, line: str):
    write_doc_at_lines(tmp_path, "x.md", {FIRST_BODY_LINE_NUMBER: line})
    assert find_warnings(tmp_path) == [
        (
            f"warning(level=3): text.nested_parentheses: docs/x.md:{FIRST_BODY_LINE_NUMBER}: "
            f"a parenthesis inside another: the outer one opens on line {FIRST_BODY_LINE_NUMBER}"
        )
    ]


def test_nested_parenthesis_fails_with_fail_on_3(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_guides(docs_tree)
    write_config(docs_tree, "[check]\nfail_on = 3\n")
    write_doc_at_lines(
        docs_tree,
        "guides/setup.md",
        {FIRST_BODY_LINE_NUMBER: "# Setup", 12: "Install it (see the note (below) first) before you start"},
    )
    assert main(["--repo", str(docs_tree), "check"]) == 1
    assert capsys.readouterr() == (
        (
            "warning(level=3): text.nested_parentheses: docs/guides/setup.md:12: "
            "a parenthesis inside another: the outer one opens on line 12\n"
        ),
        "1 warning(s)\n",
    )


@pytest.mark.parametrize(
    ("kind_name", "part_type"),
    [
        ("text.line_length", LineLengthCheck),
        ("text.table_cell_length", TableCellLengthCheck),
        ("text.sentences_per_line", SentencesPerLineCheck),
        ("text.nested_parentheses", NestedParenthesesCheck),
    ],
)
def test_text_kind_at_level_0_has_no_part_in_text_block_checks(
    tmp_path: Path, kind_name: str, part_type: type[TextBlockCheck]
):
    write_config(tmp_path, f"[check.warnings.{kind_name}]\nlevel = 0\n")
    [text_block_checks] = [
        doc_check for doc_check in Checker(tmp_path).make_doc_checks() if isinstance(doc_check, DocumentTextBlockChecks)
    ]
    assert {type(part) for part in text_block_checks.parts} == {
        LineLengthCheck,
        TableCellLengthCheck,
        SentencesPerLineCheck,
        NestedParenthesesCheck,
    } - {part_type}


def test_with_every_length_and_text_kind_at_level_0_none_of_their_checks_is_made(tmp_path: Path):
    write_config(
        tmp_path,
        "[check.warnings.text.line_length]\nlevel = 0\n"
        "[check.warnings.text.table_cell_length]\nlevel = 0\n"
        "[check.warnings.text.sentences_per_line]\nlevel = 0\n"
        "[check.warnings.text.nested_parentheses]\nlevel = 0\n"
        "[check.warnings.doc.size]\nlevel = 0\n"
        "[check.warnings.front_matter.summary_length]\nlevel = 0\n",
    )
    assert not any(
        isinstance(doc_check, (DocumentTextBlockChecks, DocSizeCheck, SummaryLengthCheck))
        for doc_check in Checker(tmp_path).make_doc_checks()
    )


def test_text_warnings_of_file_outside_docs_are_on_its_path_and_lines():
    text = (
        f"---\nname: x\n---\n{make_line(900)}\n\n| a |\n| - |\n| {make_line(900)} |\n\nAn (outer (inner)) pair.\n"
        f"\n{make_line(SENTENCE_CHECK_LINE_LENGTH, 'end. Then')}\n"
    )
    problems = DocumentTextBlockChecks(CheckSettings()).check_file(CheckedFile.from_text("tools/README.md", text))
    assert [(p.repo_path, p.line_number, p.kind_name) for p in problems] == [
        ("tools/README.md", 4, WarningKindName.LINE_LENGTH),
        ("tools/README.md", 8, WarningKindName.TABLE_CELL_LENGTH),
        ("tools/README.md", 10, WarningKindName.NESTED_PARENTHESES),
        ("tools/README.md", 12, WarningKindName.SENTENCES_PER_LINE),
    ]


@pytest.mark.parametrize(
    ("limit", "expected_paths"),
    [pytest.param(26, [], id="at-limit"), pytest.param(25, ["tools/README.md"], id="over-limit")],
)
def test_size_of_file_outside_docs_counts_front_matter(limit: int, expected_paths: list[str]):
    text = "---\nname: x\n---\n# Tools\n\nA"  # 26 characters, 16 of them front matter
    checked_file = CheckedFile.from_text("tools/README.md", text)
    problems = DocSizeCheck(limit).check_file(checked_file)
    assert [p.repo_path for p in problems] == expected_paths


def test_body_checks_off_skips_title_rule_and_text_warnings(tmp_path: Path):
    write_config(tmp_path, '[doc_kinds.raw]\nmatch = ["guides/raw/*"]\nbody_checks = false\n')
    untitled_long_body = make_line(900) + "\n\n" + "filler text\n" * 2600  # over 30000 characters
    write_doc(tmp_path, "guides/log.md", untitled_long_body)
    write_doc(tmp_path, "guides/raw/log.md", untitled_long_body)
    problems = Checker(tmp_path).run()
    assert {problem.kind_name or problem.message for problem in problems if problem.path == "guides/log.md"} == {
        TitleCheck.NOT_TITLE_MESSAGE,
        WarningKindName.LINE_LENGTH,
        WarningKindName.DOC_SIZE,
    }
    assert [str(problem) for problem in problems if problem.path == "guides/raw/log.md"] == []
