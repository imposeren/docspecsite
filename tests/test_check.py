import codecs
import os
from collections import Counter
from dataclasses import replace
from functools import cached_property
from pathlib import Path

import pytest
from conftest import (
    IGNORED_IMPLEMENTED_MESSAGE,
    ROOT_INDEX_WITH_GUIDES,
    ROOT_INDEX_WITH_LAB,
    edit_text,
    move_sample_package_to_root,
    write_config,
    write_doc,
    write_guides,
    write_roles_module,
    write_scenario_docs,
)
from markdown_it.token import Token

from docspecsite.check import Checker, CodeLinkCheck, OptionalCheck
from docspecsite.config import ProjectConfig
from docspecsite.docset import DocSet
from docspecsite.markdown import MarkdownText
from docspecsite.problems import Problem
from docspecsite.warning_kinds import WarningKindName

RELATED_PROBLEM = (
    'docs/scenarios/import.md:1: "related" names no behavior or ui doc with a build status that is neither deprecated '
    "nor redirect"
)
RELATED_HINT = '  hint: add to "related" the behavior or ui docs whose rules this doc gives cases for'


def find_link_problems(root: Path) -> list[str]:
    link_check = Checker(root).link_check
    return [str(p) for doc in Checker(root).doc_set for p in link_check.check(doc)]


def find_index_problems(root: Path) -> list[str]:
    return [str(p) for p in Checker(root).check_indexes()]


def test_fixture_tree_is_clean(docs_tree: Path) -> None:
    assert find_link_problems(docs_tree) == []
    assert find_index_problems(docs_tree) == []


def test_check_links_missing_file(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/a.md", "See [b](b.md).\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.startswith("docs/meta/a.md:")
    assert "docs/meta/b.md does not exist" in problem


def test_check_links_missing_anchor(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/a.md", "# A\n\n## Real\n\n[x](vocabulary.md#tags) [y](#real) [z](#fake)\n")
    [problem] = find_link_problems(docs_tree)
    assert 'no heading "#fake" in docs/meta/a.md' in problem


def test_check_links_directory_and_repo_file_targets_ok(docs_tree: Path) -> None:
    (docs_tree / "compose.yaml").write_text("services: {}\n")
    write_doc(docs_tree, "meta/a.md", "[d](../architecture/) [c](../../compose.yaml#x)\n")
    assert find_link_problems(docs_tree) == []


def test_check_links_front_matter_must_be_doc(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / "data.yaml").write_text("a: 1\n")
    write_doc(docs_tree, "meta/a.md", related=["meta/missing.md", "meta/data.yaml", "meta"])
    problems = find_link_problems(docs_tree)
    assert len(problems) == 3
    assert all(p.startswith("docs/meta/a.md:1: ") for p in problems)
    assert "docs/meta/missing.md does not exist" in problems[0]
    assert "must be a doc" in problems[1]
    assert "must be a doc" in problems[2]


def test_check_links_line_numbers(docs_tree: Path) -> None:
    file = write_doc(docs_tree, "meta/a.md", "# A\n\n[x](nope.md)\n")
    line = file.read_text().splitlines().index("[x](nope.md)") + 1
    [problem] = find_link_problems(docs_tree)
    assert problem.startswith(f"docs/meta/a.md:{line}: ")


def test_check_links_in_doc_with_broken_front_matter(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / "bad.md").write_text("# Bad\n\n[x](nope.md)\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.startswith("docs/meta/bad.md:3: ")


def test_check_indexes_missing_index(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/sub/a.md")
    assert "docs/meta/sub: directory has no index.md" in find_index_problems(docs_tree)


def test_check_indexes_children(docs_tree: Path) -> None:
    write_doc(
        docs_tree,
        "guides/index.md",
        "# Guides\n\n"
        "Prose mentioning [prose.md](prose.md) does not count.\n\n"
        "- [early.md](early.md) — A list before the section does not count.\n\n"
        "## Docs in this folder\n\n"
        "- [listed.md](listed.md) — Has a description.\n"
        "- [bare.md](bare.md)\n"
        "- [one/](one/) — A directory linked as a directory.\n"
        "- [two/](two/index.md) — Linked via its index.\n\n"
        "| Doc | About |\n|---|---|\n| [row.md](row.md) | A table row does not count. |\n\n"
        "### Notes\n\n- [sub.md](sub.md) — A subsection still belongs to the docs list.\n\n"
        "## See also\n\n- [after.md](after.md) — After the section does not count.\n",
    )
    for name in ("listed", "bare", "row", "prose", "early", "after", "sub", "unlisted"):
        write_doc(docs_tree, f"guides/{name}.md")
    write_doc(docs_tree, "guides/old.md", status="redirect", redirect_kind="removed", reason="R.")
    for sub in ("one", "two", "three"):
        write_doc(docs_tree, f"guides/{sub}/index.md")
    write_doc(
        docs_tree,
        "index.md",
        "## Docs in this folder\n\n- [roadmap.md](roadmap.md) — M.\n- [meta/index.md](meta/index.md) — R.\n"
        "- [architecture/index.md](architecture/index.md) — A.\n- [guides/](guides/index.md) — G.\n",
    )
    problems = find_index_problems(docs_tree)
    file = docs_tree / "docs" / "guides" / "index.md"
    bare_line = file.read_text().splitlines().index("- [bare.md](bare.md)") + 1
    assert sorted(problems) == sorted(
        [
            f"docs/guides/index.md:{bare_line}: child bare.md is listed without a description",
            "docs/guides/index.md: child after.md is not listed",
            "docs/guides/index.md: child early.md is not listed",
            "docs/guides/index.md: child prose.md is not listed",
            "docs/guides/index.md: child row.md is not listed",
            "docs/guides/index.md: child unlisted.md is not listed",
            "docs/guides/index.md: child three/ is not listed",
        ]
    )


def test_check_indexes_without_children_section(docs_tree: Path) -> None:
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_GUIDES)
    write_doc(docs_tree, "guides/index.md", "# Guides\n\n- [a.md](a.md) — Listed, but not under the docs list.\n")
    write_doc(docs_tree, "guides/a.md")
    assert find_index_problems(docs_tree) == ["docs/guides/index.md: child a.md is not listed"]


def test_check_indexes_empty_directory_needs_no_children_section(docs_tree: Path) -> None:
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_GUIDES)
    write_doc(docs_tree, "guides/index.md", "# Guides\n\n## Docs in this folder\n\n- [empty/](empty/index.md) — E.\n")
    write_doc(docs_tree, "guides/empty/index.md", "# Nothing below\n")
    assert find_index_problems(docs_tree) == []


def test_run_clean_tree(docs_tree: Path) -> None:
    assert Checker(docs_tree).run() == []


@pytest.mark.parametrize("hints", [("first", "second"), ("second", "first"), (None, "first")])
def test_run_keeps_first_hint_of_repeated_problem(docs_tree: Path, hints: tuple[str | None, str]) -> None:
    checker = Checker(docs_tree)
    checker.loading_problems.extend(Problem("meta/x.md", 1, "same", hint=hint) for hint in hints)
    assert [p.hint for p in checker.run()] == [hints[0]]


def test_run_uses_project_status_note_texts(docs_tree: Path) -> None:
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(
        '[status_notes]\nspecified = "Ще не зроблено."\n', encoding="utf-8"
    )
    body = "# S\n\n## A\n\n> **Ще не зроблено.**\n\n## B\n\n> **Not built yet.**\n"
    write_doc(docs_tree, "meta/s.md", body, status=["implemented", "specified"])
    # The default text alone in a single-status doc: a problem only if the defaults still counted.
    write_doc(docs_tree, "meta/t.md", "# T\n\n## A\n\n> **Not built yet.**\n", status="implemented")
    problems = Checker(docs_tree).run()
    assert [p for p in problems if p.path in ("meta/s.md", "meta/t.md")] == []


def test_run_bad_front_matter_still_checks_links(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / "bad.md").write_text("# Bad\n\n- [x](nope.md) — x\n")
    messages = [str(p) for p in Checker(docs_tree).run()]
    assert "docs/meta/bad.md: no front matter" in messages
    assert any(m.startswith("docs/meta/bad.md:3: broken link") for m in messages)
    assert messages == sorted(messages)


@pytest.mark.parametrize("optional_checks", [frozenset(), frozenset({OptionalCheck.CODE})])
def test_run_reports_unknown_code_component(docs_tree: Path, optional_checks: frozenset[OptionalCheck]) -> None:
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('[code_components]\n"example.api" = ["core", "backned"]\n')
    problems = Checker(docs_tree).run(optional_checks=optional_checks)
    assert (
        'docspecsite.toml: "code_components" of "example.api" has an unknown component: "backned" '
        "(add it to architecture/components.md)"
    ) in [str(p) for p in problems]
    assert not [p for p in problems if "unknown component" in p.message and '"core"' in p.message]


def test_run_reports_invalid_config(docs_tree: Path):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text("[code_components\n")
    (docs_tree / "docs" / "meta" / "bad.md").write_text("# Bad\n")
    [problem] = Checker(docs_tree).run()  # the doc's missing front matter is not reported
    assert (problem.path, problem.line_number, problem.under_docs) == (ProjectConfig.CONFIG_FILE, None, False)
    assert str(problem).startswith("docspecsite.toml: not valid TOML: ")


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_run_reports_unreadable_config_naming_it_once(docs_tree: Path) -> None:
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr_prefix = "DSS"\n')
    (docs_tree / ProjectConfig.CONFIG_FILE).chmod(0)
    [bad] = [str(p) for p in Checker(docs_tree).run() if p.path == ProjectConfig.CONFIG_FILE]
    assert bad.startswith("docspecsite.toml: cannot be read: ")
    assert bad.count(ProjectConfig.CONFIG_FILE) == 2  # the location, and the path in the OS error


def test_run_reports_undecodable_code_as_code_problem(code_tree: Path) -> None:
    (code_tree / "tools/sample/src/sample/__init__.py").write_bytes(b'"""Bad \xff."""\n')
    problems = Checker(code_tree).run()
    assert not [p for p in problems if p.path == ProjectConfig.CONFIG_FILE]
    [bad] = [p for p in problems if "cannot load code" in p.message]
    assert bad.path in ("(code)", "tools/sample/src/sample/bad.py")
    assert not bad.under_docs


def test_run_reports_code_value_error_as_code_problem(code_tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_value_error(*args: object, **kwargs: object) -> None:
        raise ValueError("bad code")

    monkeypatch.setattr("docspecsite.coderef.griffe.load", raise_value_error)
    [bad] = [p for p in Checker(code_tree).run() if "cannot load code" in p.message]
    assert bad.message == "cannot load code: cannot load the code of package sample: bad code"


def test_run_reports_code_outside_its_package_dir_as_code_problem(code_tree: Path, tmp_path: Path) -> None:
    checker = Checker(code_tree)
    assert checker.codebase is not None
    package = checker.codebase.packages_by_name["sample"]
    checker.codebase.packages_by_name["sample"] = replace(package, package_dir=tmp_path / "elsewhere" / "sample")
    [bad] = [p for p in checker.run(optional_checks=frozenset({OptionalCheck.CODE})) if "cannot load code" in p.message]
    assert "outside" in bad.message
    assert "sample" in bad.message


def test_run_reports_undecodable_doc_and_checks_others(docs_tree: Path) -> None:
    (docs_tree / "docs/meta/latin.md").write_bytes(b"---\ntitle: Caf\xe9\n---\n")
    _list_in_meta_index(docs_tree, "latin")
    write_doc(docs_tree, "meta/a.md", "# A\n\n[x](nope.md)\n")
    _list_in_meta_index(docs_tree, "a")
    messages = [str(p) for p in Checker(docs_tree).run()]
    assert "docs/meta/latin.md: not valid UTF-8 (invalid continuation byte at byte 14)" in messages
    assert any(m.startswith("docs/meta/a.md:") and "nope.md does not exist" in m for m in messages)


def test_check_indexes_skips_undecodable_index(docs_tree: Path) -> None:
    index_file = docs_tree / "docs/meta/index.md"
    index_file.write_bytes(index_file.read_bytes() + b"\xff\n")
    assert find_index_problems(docs_tree) == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_run_reports_unreadable_doc(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/locked.md")
    _list_in_meta_index(docs_tree, "locked")
    (docs_tree / "docs/meta/locked.md").chmod(0)
    messages = [str(p) for p in Checker(docs_tree).run()]
    assert messages == ["docs/meta/locked.md: cannot be read: Permission denied"]


def test_run_reports_undecodable_vocabulary_doc(docs_tree: Path) -> None:
    vocabulary_file = docs_tree / "docs/meta/vocabulary.md"
    vocabulary_file.write_bytes(vocabulary_file.read_bytes() + b"\xff\n")
    messages = [str(p) for p in Checker(docs_tree).run()]
    assert any(m.startswith("docs/meta/vocabulary.md: not valid UTF-8 (invalid start byte at byte ") for m in messages)


@pytest.mark.parametrize(("prefix", "offset"), [(b"", 3), (codecs.BOM_UTF8, 6)], ids=["plain", "bom"])
def test_check_links_to_undecodable_target_with_anchor(docs_tree: Path, prefix: bytes, offset: int) -> None:
    (docs_tree / "docs/meta/templates").mkdir()
    (docs_tree / "docs/meta/templates/x.md").write_bytes(prefix + b"# T\xff\n")
    write_doc(docs_tree, "meta/a.md", "# A\n\n[t](templates/x.md#t)\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.startswith("docs/meta/a.md:")
    assert problem.endswith(
        f': cannot check heading "#t": docs/meta/templates/x.md: not valid UTF-8 (invalid start byte at byte {offset})'
    )


def test_run_reports_package_in_two_code_dirs(code_tree: Path) -> None:
    other = code_tree / "tools/other/src/sample"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text('"""Other sample."""\n', encoding="utf-8")
    messages = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert messages == [
        "(code): cannot load code: package sample is in more than one code directory: tools/other/src, tools/sample/src"
    ]


def test_package_dir_with_dot_is_problem_and_left_out(code_tree: Path) -> None:
    package_dir = code_tree / "tools/sample/src/a.b"
    package_dir.mkdir()
    (package_dir / "__init__.py").write_text('"""See :meth:`nope`."""\n', encoding="utf-8")
    write_roles_module(code_tree, 'def f() -> None:\n    """See :meth:`gone`."""\n')
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert 'tools/sample/src/a.b: directory name "a.b" is not a valid Python package name' in problems
    assert any(problem.startswith("tools/sample/src/sample/roles.py:2:") for problem in problems), problems
    assert not any("nope" in problem for problem in problems), problems


def test_run_reports_docs_at_reserved_paths(docs_tree: Path) -> None:
    write_doc(docs_tree, "status.md")
    write_doc(docs_tree, "meta/a.md")
    write_doc(docs_tree, "meta/a/v/x.md")
    write_doc(docs_tree, "reference/code/index.md")
    write_doc(docs_tree, "reference/code/pkg/api/index.md")
    message = "reserved path: the doc's page would take the URL of"
    reserved = [str(p) for p in Checker(docs_tree).run() if "reserved path" in p.message]
    assert reserved == [
        f"docs/meta/a/v/x.md: {message} the version pages of docs/meta/a.md",
        f"docs/reference/code/pkg/api/index.md: {message} the code reference pages",
        f"docs/status.md: {message} the status board",
    ]


@pytest.mark.parametrize(
    ("renderer_name", "path", "owner"),
    [
        ("sphinx", "search.md", "the search page"),
        ("internal", "search.md", "the search page"),
        ("internal", "genindex.md", "the general index"),
        ("internal", "_static/notes.md", "the site's static files"),
        ("sphinx", "status.md", "the status board"),
    ],
)
def test_run_reports_docs_at_reserved_paths_of_either_renderer(
    docs_tree: Path, renderer_name: str, path: str, owner: str
):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(f'[site]\nrenderer = "{renderer_name}"\n')
    write_doc(docs_tree, path)
    reserved = [str(p) for p in Checker(docs_tree).run() if "reserved path" in p.message]
    assert reserved == [f"docs/{path}: reserved path: the doc's page would take the URL of {owner}"]


def test_run_reports_schema_problems(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/a.md", components=["nope"])
    messages = [str(p) for p in Checker(docs_tree).run()]
    assert any('unknown component "nope"' in m for m in messages)


def test_templates_are_not_docs(docs_tree: Path):
    write_doc(
        docs_tree,
        "meta/index.md",
        "# Meta\n\n## Docs in this folder\n\n"
        "- [vocabulary.md](vocabulary.md) — Words.\n- [templates/](templates/index.md) — Templates.\n",
    )
    write_doc(
        docs_tree, "meta/templates/index.md", "# Templates\n\n## Docs in this folder\n\n- [x.md](x.md) — A template.\n"
    )
    (docs_tree / "docs" / "meta" / "templates" / "x.md").write_text(
        "---\ntitle: <Name>\nsummary: <One sentence: what.>\nlayer: behavior\n---\n\n[s](<same/path>.md)\n"
    )
    assert Checker(docs_tree).run() == []
    paths = [d.path for d in DocSet.load(docs_tree, ProjectConfig().resolver)]
    assert "meta/templates/x.md" not in paths
    assert "meta/templates/index.md" in paths


def _list_in_meta_index(root: Path, name: str) -> None:
    edit_text(root / "docs/meta/index.md", lambda text: text + f"- [{name}]({name}.md) — A test doc.\n")


def test_run_resolves_code_links(code_tree: Path) -> None:
    write_doc(code_tree, "meta/x.md", "# X\n\nSee [t](code:sample.mod.Thing).\n", code=["sample.mod"])
    _list_in_meta_index(code_tree, "x")
    assert [str(p) for p in Checker(code_tree).run()] == []


def test_check_code_links_unknown(code_tree: Path) -> None:
    write_doc(code_tree, "meta/x.md", "# X\n\nSee [t](code:sample.nope).\n", code=["sample.gone"])
    checker = Checker(code_tree)
    assert checker.codebase is not None
    problems = [str(p) for p in CodeLinkCheck(checker.codebase).check(checker.doc_set.by_path["meta/x.md"])]
    assert "docs/meta/x.md:15: code: link to unknown code element: sample.nope" in problems
    assert 'docs/meta/x.md:1: "code" entry is not a code element: sample.gone' in problems


def _break_docs_line(code_tree: Path) -> str:
    """Point the ``Docs:`` line of ``sample.mod`` to a missing doc; return the problem a check reports for it."""
    mod = code_tree / "tools/sample/src/sample/mod.py"
    source = mod.read_text(encoding="utf-8")
    mod.write_text(source.replace("Docs: meta/vocabulary.md", "Docs: meta/missing.md"), encoding="utf-8")
    line = mod.read_text(encoding="utf-8").splitlines().index("Docs: meta/missing.md") + 1
    return f"tools/sample/src/sample/mod.py:{line}: Docs: line points to a missing doc: meta/missing.md"


def test_check_docs_lines(code_tree: Path) -> None:
    expected = _break_docs_line(code_tree)
    assert expected in [str(p) for p in Checker(code_tree).check_docs_lines()]


def test_check_ignores_docs_lines(code_tree: Path) -> None:
    expected = _break_docs_line(code_tree)
    assert expected not in [str(p) for p in Checker(code_tree).run()]


def test_check_code_reports_docs_lines(code_tree: Path) -> None:
    expected = _break_docs_line(code_tree)
    assert expected in [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]


def test_check_code_reports_unknown_references(code_tree: Path) -> None:
    write_roles_module(
        code_tree,
        "class Thing:\n"
        "    def go(self) -> None:\n"
        '        """Go.\n'
        "\n"
        "        Known :meth:`.go`, unknown :meth:`.nope`, and [x](code:sample.gone).\n"
        '        """\n',
    )
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    file = "tools/sample/src/sample/roles.py"
    assert f'{file}:{5}: unknown code element: ":meth:`.nope`"' in problems
    assert (
        f"{file}:{5}: code: link in a docstring; docstrings refer to code with roles\n"
        '  hint: write it as a role, such as ":obj:`sample.gone`"'
    ) in problems
    assert not any(".go`" in p for p in problems)


def test_check_code_reports_empty_code_target_in_docstring(code_tree: Path) -> None:
    write_roles_module(code_tree, 'def f() -> None:\n    """Go.\n\n    See [this](code:).\n    """\n')
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert (
        "tools/sample/src/sample/roles.py:4: code: link in a docstring; docstrings refer to code with roles\n"
        "  hint: write a role that names the code element, or remove the link"
    ) in problems


def test_run_reports_unknown_code_link(code_tree: Path) -> None:
    write_doc(code_tree, "meta/x.md", "# X\n\nSee [t](code:sample.nope).\n")
    _list_in_meta_index(code_tree, "x")
    [problem] = Checker(code_tree).run()
    assert str(problem).endswith("code: link to unknown code element: sample.nope")


def test_check_docs_lines_missing_anchor(code_tree: Path) -> None:
    mod = code_tree / "tools/sample/src/sample/mod.py"
    mod.write_text(
        mod.read_text(encoding="utf-8").replace("meta/vocabulary.md", "meta/vocabulary.md#nope"), encoding="utf-8"
    )
    problems = [str(p) for p in Checker(code_tree).check_docs_lines()]
    assert 'tools/sample/src/sample/mod.py:3: no heading "#nope" in docs/meta/vocabulary.md' in problems


def test_check_docs_lines_to_undecodable_doc(code_tree: Path) -> None:
    module_file = code_tree / "tools/sample/src/sample/mod.py"
    module_file.write_text(
        module_file.read_text(encoding="utf-8").replace("meta/vocabulary.md", "meta/vocabulary.md#nope"),
        encoding="utf-8",
    )
    vocabulary_file = code_tree / "docs/meta/vocabulary.md"
    vocabulary_file.write_bytes(vocabulary_file.read_bytes() + b"\xff\n")
    assert [str(p) for p in Checker(code_tree).check_docs_lines()] == []


def test_run_reports_unlocatable_docs_line(code_tree: Path) -> None:
    mod = code_tree / "tools/sample/src/sample/mod.py"
    mod.write_text(
        mod.read_text(encoding="utf-8") + "\n\ndef f() -> None:\n    'Title.\\n\\nDocs: meta/vocabulary.md'\n",
        encoding="utf-8",
    )
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert any(p.startswith("tools/sample/src/sample/mod.py") and "cannot locate Docs: lines" in p for p in problems)


def test_check_docs_lines_with_relative_root(code_tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(code_tree)
    root = Path()
    checker = Checker(root)
    assert checker.codebase is not None
    assert checker.loading_problems == []
    assert checker.check_docs_lines() == []


def test_check_names_file_and_directory(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / "c#sharp").mkdir()
    (docs_tree / "docs" / "meta" / "c#sharp" / "a.md").write_text("x\n")
    (docs_tree / "docs" / "meta" / "100%.md").write_text("x\n")
    (docs_tree / "docs" / "meta" / "fine.md").write_text("x\n")
    assert [str(p) for p in Checker(docs_tree).check_names()] == [
        f"docs/meta/100%.md: {Checker.FORBIDDEN_NAME_MESSAGE}",
        f"docs/meta/c#sharp: {Checker.FORBIDDEN_NAME_MESSAGE}",
    ]


def test_check_names_clean_tree(docs_tree: Path) -> None:
    assert Checker(docs_tree).check_names() == []


def test_run_takes_adr_prefix_from_config(docs_tree: Path) -> None:
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr_prefix = "DSS"\nexternal_adr_prefixes = ["BASE", "PYRF"]\n')
    for name in ("BASE-0001-a.md", "DSS-0001-b.md", "APP-0001-c.md", "PYRF-0001-d.md"):
        write_doc(docs_tree, f"architecture/decisions/{name}", decision="accepted", date="2026-11-18")
    found = [p for p in Checker(docs_tree).run() if "ADR file name" in p.message]
    assert [(p.path, p.message) for p in found] == [
        (
            "architecture/decisions/APP-0001-c.md",
            "ADR file name must be <PREFIX>-NNNN-<slug>.md with PREFIX one of: BASE, PYRF, DSS",
        )
    ]


@pytest.mark.parametrize(
    ("text", "messages"),
    [
        pytest.param('[site]\ntheme = "furo"\n', ["site.theme: unknown setting"], id="unknown nested key"),
        pytest.param(
            "toc_min_headings = true\n", ["toc_min_headings: Input should be a valid integer"], id="wrong type"
        ),
        pytest.param(
            'code_dirs = ["/abs/src"]\n',
            ['code_dirs[0]: must be a non-empty relative path without ".."'],
            id="broken validator rule",
        ),
    ],
)
def test_run_reports_config_problems(docs_tree: Path, text: str, messages: list[str]):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(text)
    (docs_tree / "docs" / "meta" / "bad.md").write_text("# Bad\n")  # a doc that would have a problem if checked
    problems = Checker(docs_tree).run()
    assert [(p.path, p.line_number, p.message, p.under_docs) for p in problems] == [
        (ProjectConfig.CONFIG_FILE, None, message, False) for message in messages
    ]


def test_run_finds_code_in_repo_root(code_tree: Path) -> None:
    move_sample_package_to_root(code_tree)
    write_doc(code_tree, "meta/x.md", "# X\n\nSee [t](code:sample.mod.Thing).\n", code=["sample.mod"])
    _list_in_meta_index(code_tree, "x")
    assert [str(p) for p in Checker(code_tree).run()] == []


def write_vendor_shared(root: Path, *names: str) -> None:
    (root / "vendor" / "shared").mkdir(parents=True)
    for name in names:
        (root / "vendor" / "shared" / name).write_text("x\n")


def run_check(root: Path) -> str:
    return "\n".join(str(p) for p in Checker(root).run())


def find_problems_at(root: Path, path: str) -> list[str]:
    """Return the problems on a path relative to ``docs/`` or below it."""
    return [str(p) for p in Checker(root).run() if p.under_docs and (p.path == path or p.path.startswith(f"{path}/"))]


@pytest.mark.parametrize(
    ("symlink", "target", "where", "linked"),
    [
        ("guides/alias.md", "setup.md", "to a doc", "docs/guides/setup.md"),
        ("guides/setup.png", "setup.md", "to a doc", "docs/guides/setup.md"),
        ("guides/alias.md", "other-alias.md", "to a doc", "docs/guides/setup.md"),
        ("howto", "guides", "to a directory with docs", "docs/guides"),
    ],
)
def test_check_symlink_to_docs_inside_docs(docs_tree: Path, symlink: str, target: str, where: str, linked: str) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "other-alias.md").symlink_to("setup.md")
    (docs_tree / "docs" / symlink).symlink_to(target)
    assert (
        f'docs/{symlink}: symlink to "{target}" leads {where}\n'
        f'  hint: link to "{linked}" in the text instead, and remove the symlink'
    ) in run_check(docs_tree)


@pytest.mark.parametrize(
    ("symlink", "target", "where", "old_place"),
    [
        ("reference/shared.md", "../../vendor/shared.md", "to a doc", "vendor/shared.md"),
        ("shared", "../vendor/shared", "to a directory with docs", "vendor/shared"),
    ],
)
def test_check_symlink_to_docs_outside_docs(
    docs_tree: Path, symlink: str, target: str, where: str, old_place: str
) -> None:
    write_vendor_shared(docs_tree, "index.md", "notes.md")
    (docs_tree / "vendor" / "shared.md").write_text("x\n")
    (docs_tree / "docs" / "reference").mkdir()
    (docs_tree / "docs" / symlink).symlink_to(target)
    assert (
        f'docs/{symlink}: symlink to "{target}" leads {where}\n'
        f'  hint: move "{old_place}" to "docs/{symlink}", and put the symlink at "{old_place}" instead'
    ) in run_check(docs_tree)


def test_check_symlink_hint_to_move_doc_adds_md(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "vendor").mkdir()
    (docs_tree / "vendor" / "shared.md").write_text("x\n")
    (docs_tree / "docs" / "guides" / "setup-copy").symlink_to("../../vendor/shared.md")
    assert (
        'docs/guides/setup-copy: symlink to "../../vendor/shared.md" leads to a doc\n'
        '  hint: move "vendor/shared.md" to "docs/guides/setup-copy.md", and put the symlink at "vendor/shared.md" '
        "instead"
    ) in run_check(docs_tree)


def test_check_symlink_to_nothing(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "old.md").symlink_to("gone.md")
    assert (
        'docs/guides/old.md: symlink to "gone.md" leads to nothing\n'
        "  hint: remove the symlink; its target does not exist"
    ) in run_check(docs_tree)


def test_check_symlink_out_of_repo_has_no_hint(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "notes.md").symlink_to("/srv/notes/setup.md")
    assert find_problems_at(docs_tree, "guides/notes.md") == [
        'docs/guides/notes.md: symlink to "/srv/notes/setup.md" leads out of the repo'
    ]


def test_symlink_needs_no_index_entry(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "alias.md").symlink_to("setup.md")
    assert find_index_problems(docs_tree) == []


@pytest.mark.parametrize(
    ("symlink", "directory", "names"),
    [("shared", "vendor/shared", ["notes.md"]), ("img", "static/img", ["flow.png", "logo.png"])],
)
def test_symlinked_directory_needs_no_index(docs_tree: Path, symlink: str, directory: str, names: list[str]) -> None:
    (docs_tree / directory).mkdir(parents=True)
    for name in names:
        (docs_tree / directory / name).write_text("x\n")
    (docs_tree / "docs" / symlink).symlink_to(f"../{directory}")
    assert find_index_problems(docs_tree) == []


@pytest.mark.parametrize(
    ("name", "target"),
    [
        ("note.md", "behavior-doc.md"),
        ("shared", "../../../vendor/templates"),
        ("extra", "/srv/templates"),
        ("old.md", "gone.md"),
    ],
)
def test_check_symlink_inside_templates_not_reported(docs_tree: Path, name: str, target: str) -> None:
    templates = docs_tree / "docs" / "meta" / "templates"
    templates.mkdir()
    (templates / "behavior-doc.md").write_text("---\ntitle: <Name>\n---\n")
    (docs_tree / "vendor" / "templates").mkdir(parents=True)
    (docs_tree / "vendor" / "templates" / "a.md").write_text("x\n")
    (templates / name).symlink_to(target)
    assert find_problems_at(docs_tree, f"meta/templates/{name}") == []


@pytest.mark.parametrize(
    ("link", "message"),
    [
        ("guides/alias.md", "docs/guides/alias.md is a symlink, not a doc"),
        ("shared/", "docs/shared is a symlinked directory of docs"),
        ("shared/notes.md", "docs/shared/notes.md is inside a symlinked directory, not a doc"),
    ],
)
def test_check_link_to_doc_through_symlink(docs_tree: Path, link: str, message: str) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "alias.md").symlink_to("setup.md")
    write_vendor_shared(docs_tree, "notes.md", "diagram.png")
    (docs_tree / "docs" / "shared").symlink_to("../vendor/shared")
    file = write_doc(docs_tree, "index.md", f"{ROOT_INDEX_WITH_GUIDES}\nSee [it]({link}).\n")
    line = file.read_text().splitlines().index(f"See [it]({link}).") + 1
    assert f"docs/index.md:{line}: broken link: {message}" in find_link_problems(docs_tree)


@pytest.mark.parametrize("field", ["related", "redirect_to"])
def test_check_front_matter_link_to_symlinked_doc(docs_tree: Path, field: str) -> None:
    (docs_tree / "docs" / "meta" / "alias.md").symlink_to("vocabulary.md")
    front_matter: dict[str, object] = {field: ["meta/alias.md"]}
    write_doc(docs_tree, "meta/a.md", "", **front_matter)
    assert find_link_problems(docs_tree) == [
        "docs/meta/a.md:1: broken link: docs/meta/alias.md is a symlink, not a doc"
    ]


@pytest.mark.parametrize(
    ("link", "message"),
    [
        ("img/notes", "docs/img/notes is a symlink, not a doc"),
        ("img/shared", "docs/img/shared is a symlinked directory of docs"),
    ],
)
def test_check_link_to_symlink_inside_symlinked_directory(docs_tree: Path, link: str, message: str) -> None:
    write_vendor_shared(docs_tree, "notes.md")
    (docs_tree / "vendor" / "notes.md").write_text("x\n")
    (docs_tree / "static" / "img").mkdir(parents=True)
    (docs_tree / "static" / "img" / "notes").symlink_to("../../vendor/notes.md")
    (docs_tree / "static" / "img" / "shared").symlink_to("../../vendor/shared")
    (docs_tree / "docs" / "img").symlink_to("../static/img")
    write_doc(docs_tree, "meta/a.md", f"[x](../{link})\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.endswith(f": broken link: {message}")


def test_check_link_to_another_file_inside_symlinked_directory_resolves(docs_tree: Path) -> None:
    write_vendor_shared(docs_tree, "notes.md", "diagram.png")
    (docs_tree / "docs" / "shared").symlink_to("../vendor/shared")
    write_doc(docs_tree, "meta/a.md", "[d](../shared/diagram.png)\n")
    assert find_link_problems(docs_tree) == []


def test_check_link_to_symlink_to_nothing_is_broken(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "old.png").symlink_to("gone.png")
    write_doc(docs_tree, "meta/a.md", "[o](../guides/old.png)\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.endswith(": broken link: docs/guides/old.png does not exist")


def test_check_symlinked_directory_with_docs_is_one_problem(docs_tree: Path) -> None:
    write_vendor_shared(docs_tree, "index.md", "notes.md", "diagram.png")
    (docs_tree / "vendor" / "shared" / "gone.png").symlink_to("nowhere.png")
    (docs_tree / "docs" / "shared").symlink_to("../vendor/shared")
    [problem] = find_problems_at(docs_tree, "shared")
    assert problem.startswith('docs/shared: symlink to "../vendor/shared" leads to a directory with docs\n')


def test_check_symlink_to_doc_inside_symlinked_directory_counts_as_doc(docs_tree: Path) -> None:
    (docs_tree / "vendor").mkdir()
    (docs_tree / "vendor" / "notes.md").write_text("x\n")
    (docs_tree / "static" / "img").mkdir(parents=True)
    (docs_tree / "static" / "img" / "flow.png").write_text("x\n")
    (docs_tree / "static" / "img" / "notes").symlink_to("../../vendor/notes.md")
    (docs_tree / "docs" / "img").symlink_to("../static/img")
    [problem] = find_problems_at(docs_tree, "img")
    assert problem.startswith('docs/img: symlink to "../static/img" leads to a directory with docs\n')


def test_check_symlink_to_image_inside_symlinked_directory_is_allowed(docs_tree: Path) -> None:
    (docs_tree / "static" / "img").mkdir(parents=True)
    (docs_tree / "static" / "logo.png").write_text("x\n")
    (docs_tree / "static" / "img" / "flow.png").write_text("x\n")
    (docs_tree / "static" / "img" / "logo.png").symlink_to("../logo.png")
    (docs_tree / "docs" / "img").symlink_to("../static/img")
    assert find_problems_at(docs_tree, "img") == []


@pytest.mark.parametrize(("target", "where"), [("/srv/logo.png", "out of the repo"), ("gone.png", "to nothing")])
def test_check_symlink_inside_allowed_symlinked_directory(docs_tree: Path, target: str, where: str) -> None:
    (docs_tree / "static" / "img" / "sub").mkdir(parents=True)
    (docs_tree / "static" / "img" / "flow.png").write_text("x\n")
    (docs_tree / "static" / "img" / "logo.png").symlink_to(target)
    (docs_tree / "static" / "img" / "sub" / "logo.png").symlink_to(target)
    (docs_tree / "docs" / "img").symlink_to("../static/img")
    problem_lines = [p.partition("\n")[0] for p in find_problems_at(docs_tree, "img")]
    assert problem_lines == [
        f'docs/img/logo.png: symlink to "{target}" leads {where}',
        f'docs/img/sub/logo.png: symlink to "{target}" leads {where}',
    ]


def test_check_symlinked_directory_that_links_back_to_docs(docs_tree: Path) -> None:
    write_vendor_shared(docs_tree, "logo.png")
    (docs_tree / "vendor" / "shared" / "back").symlink_to("../../docs")
    (docs_tree / "docs" / "shared").symlink_to("../vendor/shared")
    hint = "remove the symlink; its target does not exist"
    assert find_problems_at(docs_tree, "shared") == [
        f'docs/shared/back: symlink to "../../docs" leads to nothing\n  hint: {hint}'
    ]


def test_check_symlink_to_directory_it_lies_in(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "up").symlink_to("..")
    assert find_problems_at(docs_tree, "guides/up") == [
        'docs/guides/up: symlink to ".." leads to nothing\n  hint: remove the symlink; its target does not exist'
    ]


def test_check_symlinks_that_point_to_each_other(docs_tree: Path) -> None:
    (docs_tree / "docs" / "a.md").symlink_to("b.md")
    (docs_tree / "docs" / "b.md").symlink_to("a.md")
    hint = "\n  hint: remove the symlink; its target does not exist"
    assert find_problems_at(docs_tree, "a.md") == [f'docs/a.md: symlink to "b.md" leads to nothing{hint}']
    assert find_problems_at(docs_tree, "b.md") == [f'docs/b.md: symlink to "a.md" leads to nothing{hint}']


def test_check_names_question_mark(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/faq?.md")
    write_doc(docs_tree, "what?/index.md")
    message = 'name contains "#", "%" or "?", which break links to the rendered page'
    assert [str(p) for p in Checker(docs_tree).check_names()] == [
        f"docs/meta/faq?.md: {message}",
        f"docs/what?: {message}",
    ]


def test_check_non_utf8_name_under_docs(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / os.fsdecode(b"caf\xe9.md")).write_text("no front matter\n")
    (docs_tree / "docs" / os.fsdecode(b"caf\xe9.png")).write_text("x\n")
    message = "name is not valid UTF-8, which breaks links to the rendered page"
    assert run_check(docs_tree).splitlines() == [
        f"docs/caf\\xe9.png: {message}",
        f"docs/meta/caf\\xe9.md: {message}",
    ]


def test_template_subdirectory_index_not_required(docs_tree: Path) -> None:
    write_doc(
        docs_tree,
        "meta/index.md",
        "# Meta\n\n## Docs in this folder\n\n"
        "- [vocabulary.md](vocabulary.md) — Words.\n- [templates/](templates/index.md) — Templates.\n",
    )
    write_doc(
        docs_tree,
        "meta/templates/index.md",
        "# Templates\n\n## Docs in this folder\n\n- [adr/](adr/index.md) — ADRs.\n",
    )
    (docs_tree / "docs" / "meta" / "templates" / "adr").mkdir()
    (docs_tree / "docs" / "meta" / "templates" / "adr" / "index.md").write_text("<Index>\n")
    (docs_tree / "docs" / "meta" / "templates" / "adr" / "x.md").write_text("<Template>\n")
    (docs_tree / "docs" / "meta" / "templates" / "deeper" / "more").mkdir(parents=True)
    assert [str(p) for p in Checker(docs_tree).run()] == ["docs/meta/templates/index.md: child deeper/ is not listed"]


@pytest.mark.parametrize("link", ["guides/#setup", "guides#setup"])
def test_directory_link_anchor_found(docs_tree: Path, link: str) -> None:
    write_guides(docs_tree)
    write_doc(docs_tree, "import.md", f"# Import\n\nSee [g]({link}).\n")
    assert find_link_problems(docs_tree) == []


@pytest.mark.parametrize("link", ["guides/#x", "guides#x"])
def test_directory_link_anchor_checked(docs_tree: Path, link: str) -> None:
    write_guides(docs_tree)
    file = write_doc(docs_tree, "import.md", f"# Import\n\nSee [g]({link}).\n")
    line = file.read_text().splitlines().index(f"See [g]({link}).") + 1
    assert find_link_problems(docs_tree) == [f'docs/import.md:{line}: no heading "#x" in docs/guides/index.md']


def test_directory_link_anchor_to_docs_root(docs_tree: Path) -> None:
    write_doc(docs_tree, "meta/a.md", "[r](../#docs) [x](../#x)\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.endswith(': no heading "#x" in docs/index.md')


def test_body_parsed_once_with_code_check(code_tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    parsed_texts: Counter[str] = Counter()
    parse_tokens = MarkdownText.tokens.func

    def count_parse(text: MarkdownText) -> list[Token]:
        parsed_texts[text.text] += 1
        return parse_tokens(text)

    counting_tokens = cached_property(count_parse)
    counting_tokens.__set_name__(MarkdownText, "tokens")
    monkeypatch.setattr(MarkdownText, "tokens", counting_tokens)
    write_doc(code_tree, "meta/x.md", "# X\n\nSee [t](code:sample.mod.Thing) and [v](vocabulary.md).\n")
    _list_in_meta_index(code_tree, "x")
    checker = Checker(code_tree)
    assert checker.codebase is not None
    assert checker.run() == []
    bodies = Counter(doc.body for doc in checker.doc_set)
    assert {body: parsed_texts[body] for body in bodies} == bodies


def find_scenario_problems(root: Path) -> list[str]:
    return find_problems_at(root, "scenarios/import.md")


@pytest.mark.parametrize(
    "related",
    [
        ["behavior/import.md"],
        ["ui/import.md"],
        ["architecture/components.md", "behavior/import.md"],
        ["behavior/import.md#import"],
        ["behavior/draft.md"],
    ],
)
def test_current_behavior_or_ui_doc_in_related_passes(docs_tree: Path, related: list[str]) -> None:
    write_scenario_docs(docs_tree, related=related)
    write_doc(docs_tree, "ui/import.md", "# Import\n")
    write_doc(docs_tree, "behavior/draft.md", "# Draft\n", status="draft")
    assert find_scenario_problems(docs_tree) == []


@pytest.mark.parametrize("status", ["draft", "parked-draft"])
def test_empty_related_list(docs_tree: Path, status: str):
    write_scenario_docs(docs_tree, status=status, related=[])
    assert find_scenario_problems(docs_tree) == [f"{RELATED_PROBLEM}\n{RELATED_HINT}"]


def test_related_list_with_docs_of_other_layers_only(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related=["architecture/components.md", "scenarios/export.md"])
    write_doc(docs_tree, "scenarios/export.md", "# Export\n", status=None, related=["behavior/import.md"])
    assert [p.splitlines()[0] for p in find_scenario_problems(docs_tree)] == [RELATED_PROBLEM]


@pytest.mark.parametrize("glossary_status", [pytest.param(None, id="current"), "deprecated"])
def test_related_list_with_glossary_only(docs_tree: Path, glossary_status: str | None) -> None:
    write_scenario_docs(docs_tree, related=["behavior/glossary.md"])
    write_doc(docs_tree, "behavior/glossary.md", "# Glossary\n", status=glossary_status)
    problems = find_scenario_problems(docs_tree)
    assert problems == [f"{RELATED_PROBLEM}\n{RELATED_HINT}"]


def test_related_list_with_deprecated_behavior_doc_only(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related=["behavior/old.md"])
    write_doc(docs_tree, "behavior/old.md", "# Old\n", status="deprecated")
    assert find_scenario_problems(docs_tree) == [
        f'{RELATED_PROBLEM}\n{RELATED_HINT}, or write "status: deprecated" if they are all deprecated'
    ]


def test_related_list_with_redirect_behavior_doc_only(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related=["behavior/old.md"])
    write_doc(docs_tree, "behavior/old.md", "# Old\n", status="redirect", redirect_kind="removed", reason="Gone.")
    assert find_scenario_problems(docs_tree) == [f"{RELATED_PROBLEM}\n{RELATED_HINT}"]


def test_related_entry_that_is_not_doc_does_not_count(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related=["behavior/gone.md"])
    problems = [p.splitlines()[0] for p in find_scenario_problems(docs_tree)]
    assert RELATED_PROBLEM in problems
    assert any("behavior/gone.md does not exist" in p for p in problems)


def test_missing_related_list_is_missing_field(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related=None)
    assert find_scenario_problems(docs_tree) == ['docs/scenarios/import.md:1: missing required field "related"']


def test_related_field_that_is_not_list(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree, related="behavior/import.md")
    assert find_scenario_problems(docs_tree) == ['docs/scenarios/import.md:1: "related" must be a list of strings']


@pytest.mark.parametrize("case", ["deprecated", "redirect", "index", "behavior", "rejected status"])
def test_docs_rule_does_not_apply_to(docs_tree: Path, case: str) -> None:
    write_scenario_docs(docs_tree)
    path = {"index": "scenarios/index.md", "behavior": "behavior/import.md"}.get(case, "scenarios/import.md")
    front_matter_by_case = {
        "deprecated": {"status": "deprecated"},
        "redirect": {"status": "redirect", "redirect_kind": "removed", "reason": "Gone."},
        "rejected status": {"status": ["draft", "deprecated"]},
    }
    front_matter = front_matter_by_case.get(case, {})
    file = write_doc(docs_tree, path, "# Doc\n", related=[], **front_matter)
    if case == "index":
        edit_text(file, lambda text: text + "\n## Docs in this folder\n\n- [import.md](import.md) — Import.\n")
    assert not any('"related" names' in p for p in find_problems_at(docs_tree, path))


@pytest.mark.parametrize("related", [["behavior/"], ["../README.md"]])
def test_related_entry_naming_directory_or_path_outside_docs_does_not_count(
    docs_tree: Path, related: list[str]
) -> None:
    write_scenario_docs(docs_tree, related=related)
    (docs_tree / "README.md").write_text("Readme.\n", encoding="utf-8")
    assert RELATED_PROBLEM in [p.splitlines()[0] for p in find_scenario_problems(docs_tree)]


def test_glossary_in_scenarios_directory_is_read_as_glossary(docs_tree: Path):
    write_scenario_docs(docs_tree)
    write_doc(docs_tree, "scenarios/glossary.md", "# Glossary\n", status="implemented", related=[])
    problems = find_problems_at(docs_tree, "scenarios/glossary.md")
    assert problems == [
        "warning(level=2): front_matter.ignored_build_status: docs/scenarios/glossary.md:1: "
        + IGNORED_IMPLEMENTED_MESSAGE
    ]


@pytest.mark.parametrize("related", [[], ["architecture/components.md"]])
def test_glossary_below_scenarios_need_not_name_docs_it_gives_cases_for(docs_tree: Path, related: list[str]):
    write_scenario_docs(docs_tree)
    write_doc(docs_tree, "scenarios/glossary/terms.md", "# Terms\n", status=None, related=related)
    problems = find_problems_at(docs_tree, "scenarios/glossary/terms.md")
    assert problems == []


def test_scenario_doc_whose_front_matter_does_not_load_gets_only_its_loading_problem(docs_tree: Path) -> None:
    write_scenario_docs(docs_tree)
    (docs_tree / "docs/scenarios/import.md").write_text("---\nstatus: [\n---\n\n# Import\n", encoding="utf-8")
    problems = find_scenario_problems(docs_tree)
    assert len(problems) == 1
    assert "front matter is not valid YAML" in problems[0]


def test_is_failing_result_refuses_warning_whose_level_is_not_resolved():
    warning = Problem("meta/x.md", 1, "line too long", kind_name=WarningKindName.LINE_LENGTH)
    with pytest.raises(ValueError, match="the level of a text.line_length warning is not resolved"):
        Checker.is_failing_result([warning], 2)


def test_custom_status_listed_with_build_status_in_untracked_doc_gets_no_problem(docs_tree: Path):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(
        '[layers.lab]\nstatuses = ["running"]\nbuild_tracked = false\n'
        'required_fields = ["title", "summary", "layer"]\n',
        encoding="utf-8",
    )
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_LAB)
    write_doc(docs_tree, "lab/index.md", "# Lab\n\n## Docs in this folder\n\n- [a.md](a.md) — A.\n", status="running")
    write_doc(docs_tree, "lab/a.md", "# A\n", status=["running", "specified"])
    assert find_problems_at(docs_tree, "lab") == []


def test_unchecked_code_links_give_no_problem(code_tree: Path):
    edit_text(code_tree / ProjectConfig.CONFIG_FILE, lambda text: text + '\n[layers.lab]\ncode_links = "unchecked"\n')
    write_doc(code_tree, "index.md", ROOT_INDEX_WITH_LAB)
    write_doc(code_tree, "lab/index.md", "# Lab\n\n## Docs in this folder\n\n- [x.md](x.md) — X.\n")
    write_doc(code_tree, "lab/x.md", "# X\n\nSee [t](code:sample.gone).\n", code=["sample.gone"])
    assert [str(p) for p in Checker(code_tree).run()] == []


def test_kind_index_entry_none_frees_directory_from_index(docs_tree: Path):
    write_config(docs_tree, '[layers.lab]\n\n[doc_kinds.log]\nmatch = ["lab/*/log/**"]\nindex_entry = "none"\n')
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_LAB)
    write_doc(docs_tree, "lab/index.md", "# Lab\n\n## Docs in this folder\n\n- [e/](e/index.md) — E.\n")
    write_doc(docs_tree, "lab/e/index.md", "# E\n")
    write_doc(docs_tree, "lab/e/log/2026-01-01-a.md", "# A\n")
    assert find_index_problems(docs_tree) == []

    write_doc(docs_tree, "lab/e/log/index.md", "# Log\n")
    assert find_index_problems(docs_tree) == ["docs/lab/e/index.md: child log/ is not listed"]


def test_folder_doc_in_directory_that_needs_no_index_needs_no_entry(docs_tree: Path):
    write_config(
        docs_tree,
        '[layers.lab]\n\n[doc_kinds.log]\nmatch = ["lab/*/log/*"]\nindex_entry = "none"\n\n'
        '[doc_kinds.summary]\nmatch = ["lab/*/log/summary.md"]\nindex_entry = "folder"\npriority = 1\n',
    )
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_LAB)
    write_doc(docs_tree, "lab/index.md", "# Lab\n\n## Docs in this folder\n\n- [e/](e/index.md) — E.\n")
    write_doc(docs_tree, "lab/e/index.md", "# E\n")
    write_doc(docs_tree, "lab/e/log/summary.md", "# Summary\n")
    assert find_index_problems(docs_tree) == []


def test_kind_conflict_is_reported_once_per_pair_and_option_and_check_goes_on(docs_tree: Path):
    write_config(
        docs_tree,
        '[layers.experiments]\n\n[doc_kinds.log]\nmatch = ["experiments/**"]\nindex_entry = "none"\n\n'
        '[doc_kinds.entry]\nmatch = ["experiments/*/log/**"]\nindex_entry = "folder"\n',
    )
    write_doc(docs_tree, "experiments/a/log/one.md", "# One\n")
    write_doc(docs_tree, "experiments/a/log/two.md", "# Two\n", summary=None)
    assert [str(p) for p in Checker(docs_tree).run()] == [
        (
            "docspecsite.toml: doc_kinds.log and doc_kinds.entry set index_entry to none and folder for "
            "docs/experiments/a/log/one.md\n"
            "  hint: change a match glob or give one kind a higher priority"
        ),
        # The kind defined later gives the value: the docs of log/ need an index.
        "docs/experiments/a/log: directory has no index.md",
        'docs/experiments/a/log/two.md:1: missing required field "summary"',
    ]
