import pytest
from conftest import make_doc, resolve_rules

from docspecsite.docs import CheckedFile, Doc, DocStatus, is_doc, is_redirect
from docspecsite.problems import Problem
from docspecsite.rules import RuleSet
from docspecsite.warning_kinds import WarningKindName


def _resolve_rule_set(path: str) -> RuleSet:
    return resolve_rules(path).rule_set


def test_problem_str() -> None:
    assert str(Problem("a/b.md", 3, "broken link")) == "docs/a/b.md:3: broken link"
    assert str(Problem("a", None, "no index.md")) == "docs/a: no index.md"


def test_problem_str_outside_docs() -> None:
    assert str(Problem("tools/x.py", 3, "m", under_docs=False)) == "tools/x.py:3: m"


@pytest.mark.parametrize(
    ("repo_path", "path", "under_docs"),
    [
        ("docs/meta/a.md", "meta/a.md", True),
        ("tools/a.md", "tools/a.md", False),
        ("docs-old/a.md", "docs-old/a.md", False),
        ("tools/docs/a.md", "tools/docs/a.md", False),
    ],
)
def test_problem_from_repo_path_knows_whether_file_is_under_docs(repo_path: str, path: str, *, under_docs: bool):
    problem = Problem.from_repo_path(repo_path, 3, "m", kind_name=WarningKindName.SIBLING_TARGET, hint="h")
    assert problem == Problem(path, 3, "m", under_docs=under_docs, kind_name=WarningKindName.SIBLING_TARGET)
    assert problem.hint == "h"
    assert problem.repo_path == repo_path


def test_problem_with_hint() -> None:
    problem = Problem("import.md", 12, 'status note "Built." ("implemented") …', hint='set the doc\'s "status" instead')
    assert str(problem) == (
        'docs/import.md:12: status note "Built." ("implemented") …\n  hint: set the doc\'s "status" instead'
    )
    assert problem.format_report(show_hint=False) == 'docs/import.md:12: status note "Built." ("implemented") …'
    assert problem == Problem("import.md", 12, problem.message)


def test_warning_prints_with_its_level_and_kind_without_its_hint() -> None:
    warning = Problem(
        "scenarios/import.md", 1, "ignored", kind_name=WarningKindName.IGNORED_BUILD_STATUS, level=2, hint="h"
    )
    assert str(warning) == "warning(level=2): front_matter.ignored_build_status: docs/scenarios/import.md:1: ignored"


def test_warning_without_level_shows_unknown_level_but_cannot_be_reported() -> None:
    warning = Problem("x.md", 1, "m", kind_name=WarningKindName.DOC_SIZE)
    assert str(warning) == "warning(level=?): doc.size: docs/x.md:1: m"
    with pytest.raises(ValueError):
        warning.format_report(show_hint=False)


def test_problems_and_warnings_sort_by_place_and_message_only() -> None:
    later_problem = Problem("a.md", 2, "m")
    warning = Problem("a.md", 1, "m", kind_name=WarningKindName.DOC_SIZE, level=2)
    unresolved_warning = Problem("a.md", 1, "m", kind_name=WarningKindName.LINE_LENGTH)
    problem = Problem("a.md", 1, "m")
    ordered = sorted([later_problem, warning, unresolved_warning, problem])
    # the three at line 1 keep their given order: sorting compares neither the kind (None for the problem) nor the level
    assert [(p.line_number, p.kind_name, p.level) for p in ordered] == [
        (1, WarningKindName.DOC_SIZE, 2),
        (1, WarningKindName.LINE_LENGTH, None),
        (1, None, None),
        (2, None, None),
    ]


def test_problems_sort_by_path_from_repo_root():
    problem_in_doc = Problem("usage.md", 1, "m")
    problem_before_docs = Problem("CLAUDE.md", 1, "m", under_docs=False)
    problem_after_docs = Problem("tools/README.md", 1, "m", under_docs=False)
    ordered = sorted([problem_after_docs, problem_in_doc, problem_before_docs])
    assert ordered == [problem_before_docs, problem_in_doc, problem_after_docs]


def test_warning_and_problem_with_one_place_and_message_differ():
    problem = Problem("a.md", 1, "m")
    warning = Problem("a.md", 1, "m", kind_name=WarningKindName.DOC_SIZE, level=2)
    assert len({problem, warning}) == 2


@pytest.mark.parametrize(
    ("raw", "values"),
    [
        ("specified", ("specified",)),
        (["specified"], ("specified",)),
        (["implemented", "specified"], ("implemented", "specified")),
        (5, ()),
        ({"a": 1}, ()),
        ([], ()),
        (["implemented", 1], ()),
        (None, ()),
    ],
)
def test_doc_status_from_front_matter(raw: object, values: tuple[str, ...]):
    front_matter: dict[str, object] = {} if raw is None else {"status": raw}
    assert DocStatus.from_front_matter(front_matter, _resolve_rule_set("meta/x.md")).values == values


@pytest.mark.parametrize("path", ["scenarios/import.md", "scenarios/sub/import.md"])
def test_implemented_status_is_left_out_of_values(path: str):
    status = DocStatus.from_front_matter(
        {"status": "implemented", "milestone": "later", "priority": "must"}, _resolve_rule_set(path)
    )
    assert (status.values, status.ignored_values, status.milestone, status.priority) == (
        (),
        ("implemented",),
        None,
        None,
    )
    assert (status.is_written, status.is_build_tracked) == (False, False)


@pytest.mark.parametrize(
    ("raw", "values", "ignored_values"),
    [
        (["draft", "specified"], ("draft",), ("specified",)),
        (["implemented", "changed"], (), ("implemented", "changed")),
        ("deprecated", ("deprecated",), ()),
        (["draft"], ("draft",), ()),
    ],
)
def test_what_is_left_of_status_is_checked_as_in_any_doc(
    raw: object, values: tuple[str, ...], ignored_values: tuple[str, ...]
) -> None:
    status = DocStatus.from_front_matter({"status": raw}, _resolve_rule_set("scenarios/import.md"))
    assert (status.values, status.ignored_values) == (values, ignored_values)
    assert status.is_written is bool(values)


@pytest.mark.parametrize("raw", [[], None, 5])
def test_status_written_with_no_value_counts_as_written(raw: object):
    assert DocStatus.from_front_matter({"status": raw}, _resolve_rule_set("scenarios/import.md")).is_written is True


def test_directory_decides_layer():
    front_matter = {"status": "implemented", "layer": "behavior"}
    assert DocStatus.from_front_matter(front_matter, _resolve_rule_set("scenarios/import.md")).values == ()
    assert DocStatus.from_front_matter(
        {**front_matter, "layer": "scenarios"}, _resolve_rule_set("behavior/import.md")
    ).values == ("implemented",)


@pytest.mark.parametrize(
    "path",
    [
        "glossary.md",
        "behavior/glossary.md",
        "scenarios/glossary.md",
        "behavior/glossary/terms.md",
        "behavior/glossary/sub/terms.md",
        "glossary/terms.md",
    ],
)
def test_glossary_path_leaves_out_build_status(path: str):
    status = DocStatus.from_front_matter(
        {"status": "implemented", "milestone": "later", "priority": "must"}, _resolve_rule_set(path)
    )
    assert (status.values, status.ignored_values, status.milestone, status.priority) == (
        (),
        ("implemented",),
        None,
        None,
    )
    assert (status.is_written, status.is_build_tracked) == (False, False)


@pytest.mark.parametrize(
    "path", ["behavior/glossary-old.md", "behavior/my-glossary.md", "behavior/glossaries/terms.md", "glossary.txt.md"]
)
def test_path_only_resembling_glossary_keeps_build_status(path: str):
    status = DocStatus.from_front_matter({"status": "implemented"}, _resolve_rule_set(path))
    assert (status.values, status.is_build_tracked) == (("implemented",), True)


def test_docs_of_other_layers_keep_milestone_and_priority():
    status = DocStatus.from_front_matter(
        {"status": "specified", "milestone": "later", "priority": "must"}, _resolve_rule_set("behavior/x.md")
    )
    assert (status.milestone, status.priority, status.is_build_tracked) == ("later", "must", True)


def test_null_milestone_is_kept_as_written_but_reads_as_none():
    status = DocStatus.from_front_matter({"status": "specified", "milestone": None}, _resolve_rule_set("behavior/x.md"))
    assert (dict(status.roadmap_front_matter), status.milestone) == ({"status": "specified", "milestone": None}, None)


def test_doc_status_is_hashable():
    front_matter = {"status": "specified", "milestone": "m"}
    assert hash(DocStatus.from_front_matter(front_matter, _resolve_rule_set("behavior/x.md"))) == hash(
        DocStatus.from_front_matter(dict(front_matter), _resolve_rule_set("behavior/x.md"))
    )


def test_doc_status_edits_keep_other_fields():
    assert (
        DocStatus.from_front_matter({"status": "draft", "milestone": "m"}, _resolve_rule_set("meta/x.md"))
        .remove_value("draft")
        .milestone
        == "m"
    )


def test_doc_status_edits() -> None:
    status = DocStatus(("implemented", "specified", "specified"))
    assert status.remove_duplicates().values == ("implemented", "specified")
    assert status.remove_value("specified").values == ("implemented",)
    assert DocStatus(("implemented",)).add_value("changed").values == ("implemented", "changed")


def test_doc_without_loaded_front_matter_has_no_status():
    status = Doc(
        "x.md",
        None,
        "",
        1,
        Doc.NO_FRONT_MATTER_ERROR,
        has_front_matter_block=False,
        file_char_count=0,
        rules=resolve_rules("x.md"),
    ).status
    assert (status.values, status.is_written) == ((), False)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("redirect", True), (["redirect"], True), (["implemented", "redirect"], False), ("implemented", False)],
)
def test_is_redirect_reads_one_value_lists(raw: object, expected: bool):
    assert is_redirect({"status": raw}, _resolve_rule_set("meta/x.md")) is expected


def test_redirect_scenario_doc_with_build_status_is_redirect():
    assert is_redirect({"status": ["redirect", "implemented"]}, _resolve_rule_set("scenarios/old.md")) is True


def test_status_yaml_and_json_forms() -> None:
    one, two, none = DocStatus(("implemented",)), DocStatus(("implemented", "specified")), DocStatus(())
    assert [s.format_yaml() for s in (one, two)] == ["implemented", "[implemented, specified]"]
    assert [s.make_json_value() for s in (one, two, none)] == ["implemented", ["implemented", "specified"], None]


@pytest.mark.parametrize(("values", "expected"), [(("deprecated",), True), (("redirect",), True), (("draft",), False)])
def test_retired_status(values: tuple[str, ...], expected: bool) -> None:
    assert DocStatus(values).is_retired is expected


@pytest.mark.parametrize(
    ("values", "expected"),
    [(("draft",), True), (("parked-draft",), True), (("specified",), False), (("draft", "implemented"), False)],
)
def test_status_is_draft_only_for_lone_draft_or_parked_draft(values: tuple[str, ...], expected: bool):
    assert DocStatus(values).is_draft is expected


@pytest.mark.parametrize(
    ("path", "is_symlink", "expected"),
    [
        pytest.param("guides/setup.md", False, True, id="plain doc"),
        pytest.param("meta/templates/index.md", False, True, id="templates index"),
        pytest.param("meta/templates/behavior.md", False, False, id="template"),
        pytest.param("guides/alias.md", True, False, id="symlink"),
        pytest.param("img/logo.png", False, False, id="not markdown"),
    ],
)
def test_is_doc(path: str, is_symlink: bool, expected: bool):
    result = is_doc(path, is_symlink=is_symlink)
    assert result is expected


@pytest.mark.parametrize(
    ("text", "body", "first_line_number"),
    [
        pytest.param("---\nname: x\n---\n\n# Tools\n", "\n# Tools\n", 4, id="front-matter"),
        pytest.param("---\ntitle: [\n---\n# Tools\n", "# Tools\n", 4, id="front-matter-of-bad-yaml"),
        pytest.param("# Tools\n", "# Tools\n", 1, id="no-front-matter"),
        pytest.param("", "", 1, id="empty"),
    ],
)
def test_checked_file_from_text_leaves_front_matter_out(text: str, body: str, first_line_number: int):
    checked_file = CheckedFile.from_text("tools/README.md", text)
    assert checked_file.repo_path == "tools/README.md"
    assert checked_file.markdown.text == body
    assert checked_file.first_line_number == first_line_number
    assert checked_file.char_count == len(text)


def test_checked_file_turns_line_of_text_into_line_of_file():
    checked_file = CheckedFile.from_text("tools/README.md", "---\nname: x\n---\n# Tools\nText.\n")
    line_numbers = [checked_file.get_file_line_number(number) for number in (1, 2)]
    assert line_numbers == [4, 5]


def test_checked_file_of_doc_shares_parsed_body():
    doc = make_doc("meta/x.md", "# X\n", 8, title="X")
    assert doc.checked_file.markdown is doc.body_markdown
