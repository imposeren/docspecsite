import codecs
import os
from collections import Counter
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path

import pytest
from conftest import (
    IGNORED_IMPLEMENTED_MESSAGE,
    ROOT_INDEX_WITH_GUIDES,
    ROOT_INDEX_WITH_LAB,
    add_files,
    edit_text,
    move_sample_package_to_root,
    write_config,
    write_doc,
    write_guides,
    write_roles_module,
    write_scenario_docs,
)
from markdown_it.token import Token

from docspecsite.check import Checker, CodeLinkCheck, LinkCheck, OptionalCheck, OutsideFilesCheck, TitleCheck
from docspecsite.cli import main
from docspecsite.config import ProjectConfig
from docspecsite.docs import CheckedFile
from docspecsite.docset import DocSet
from docspecsite.markdown import MarkdownText
from docspecsite.problems import Problem
from docspecsite.warning_kinds import WarningKindName

# Lines of the report
RELATED_PROBLEM = (
    'docs/scenarios/import.md:1: "related" names no behavior or ui doc with a build status that is neither deprecated '
    "nor redirect"
)
RELATED_HINT = '  hint: add to "related" the behavior or ui docs whose rules this doc gives cases for'

# Settings files
DRAFTS_UNLISTED_CONFIG = "[check]\nindex_must_list_drafts = false\n"

OUTSIDE_FILES_CONFIG = '[check]\nfiles_outside_docs = ["CLAUDE.md", "tools/**/*.md"]\n'

# For trees without a CLAUDE.md, whose entry would be a problem there
TOOLS_FILES_CONFIG = '[check]\nfiles_outside_docs = ["tools/**/*.md"]\n'


def find_link_problems(root: Path) -> list[str]:
    link_check = Checker(root).link_check
    return [str(p) for doc in Checker(root).doc_set for p in link_check.check(doc)]


def find_index_problems(root: Path) -> list[str]:
    return [str(p) for p in Checker(root).check_indexes()]


def add_link(root: Path, href: str) -> str:
    """Add a link to the end of ``docs/roadmap.md`` and return its place as the check prints it."""
    doc_path = root / "docs/roadmap.md"
    text = f"{doc_path.read_text(encoding='utf-8')}\n[link]({href})\n"
    doc_path.write_text(text, encoding="utf-8")
    return f"docs/roadmap.md:{len(text.splitlines())}"


def make_sibling_repo(root: Path) -> Path:
    """Make a repo folder beside a repo root, with ``src/a.py`` and ``docs/setup.md``, and return it.

    It is named after the root's folder, as the temporary folders of all tests share one parent.
    """
    sibling_root = root.parent / f"{root.name}-core"
    add_files(sibling_root, {"docs/setup.md": b"# Setup\n\n## Install\n", "src/a.py": b""})
    return sibling_root


def write_sibling_repo_config(root: Path, repo_name: str) -> None:
    write_config(root, f'[sibling_repos]\n{repo_name} = "https://example.org/core"\n')


def write_guide_file(root: Path, repo_path: str, line_7: str) -> None:
    """Write a Markdown file at a repo path with the headings "Guide" and "Commands" and the given text on line 7."""
    add_files(root, {repo_path: f"# Guide\n\n## Commands\n\n\n\n{line_7}\n".encode()})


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


def test_link_to_missing_heading_of_markdown_file_outside_docs_is_problem(docs_tree: Path):
    add_files(docs_tree, {"CLAUDE.md": b"# Guide\n\n## Commands\n"})
    add_link(docs_tree, "../CLAUDE.md#commands")
    place = add_link(docs_tree, "../CLAUDE.md#remove")
    problems = find_link_problems(docs_tree)
    assert problems == [f'{place}: no heading "#remove" in CLAUDE.md']


def test_check_links_directory_and_repo_file_targets_ok(docs_tree: Path) -> None:
    (docs_tree / "compose.yaml").write_text("services: {}\n")
    write_doc(docs_tree, "meta/a.md", "[d](../architecture/) [c](../../compose.yaml#x)\n")
    assert find_link_problems(docs_tree) == []


def test_check_links_front_matter_must_be_doc(docs_tree: Path) -> None:
    (docs_tree / "docs" / "meta" / "data.yaml").write_text("a: 1\n")
    add_files(docs_tree, {"CLAUDE.md": b"# Guide\n"})
    write_doc(docs_tree, "meta/a.md", related=["meta/missing.md", "meta/data.yaml", "meta", "../CLAUDE.md"])
    problems = find_link_problems(docs_tree)
    assert len(problems) == 4
    assert all(p.startswith("docs/meta/a.md:1: ") for p in problems)
    assert "docs/meta/missing.md does not exist" in problems[0]
    assert "must be a doc" in problems[1]
    assert "must be a doc" in problems[2]
    assert "must be a doc" in problems[3]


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


@pytest.mark.parametrize(
    ("config_text", "path", "status", "unlisted_child"),
    [
        pytest.param("", "guides/plan.md", "draft", "plan.md", id="default-draft"),
        pytest.param("", "guides/plan.md", "parked-draft", "plan.md", id="default-parked-draft"),
        pytest.param("[check]\nindex_must_list_drafts = true\n", "guides/plan.md", "draft", "plan.md", id="true-draft"),
        pytest.param(DRAFTS_UNLISTED_CONFIG, "guides/plan.md", "draft", None, id="false-draft"),
        pytest.param(DRAFTS_UNLISTED_CONFIG, "guides/plan.md", "parked-draft", None, id="false-parked-draft"),
        pytest.param(DRAFTS_UNLISTED_CONFIG, "guides/plan.md", "specified", "plan.md", id="false-specified"),
        pytest.param(DRAFTS_UNLISTED_CONFIG, "guides/setup/index.md", "draft", "setup/", id="false-folder-index"),
    ],
)
def test_check_indexes_reports_unlisted_draft_unless_setting_allows_it(
    docs_tree: Path, config_text: str, path: str, status: str, unlisted_child: str | None
):
    write_config(docs_tree, config_text)
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_GUIDES)
    write_doc(docs_tree, "guides/index.md", "# Guides\n")
    write_doc(docs_tree, path, status=status)
    expected_problems = [f"docs/guides/index.md: child {unlisted_child} is not listed"] if unlisted_child else []
    assert find_index_problems(docs_tree) == expected_problems


@pytest.mark.parametrize("entry", ["- [plan.md](plan.md) — The plan.", "- [plan.md](plan.md)"])
def test_check_indexes_accepts_listed_draft_when_setting_is_false(docs_tree: Path, entry: str):
    write_config(docs_tree, DRAFTS_UNLISTED_CONFIG)
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_GUIDES)
    write_doc(docs_tree, "guides/index.md", f"# Guides\n\n## Docs in this folder\n\n{entry}\n")
    write_doc(docs_tree, "guides/plan.md", status="draft")
    assert find_index_problems(docs_tree) == []


def test_run_clean_tree(docs_tree: Path) -> None:
    assert Checker(docs_tree).run() == []


@pytest.mark.parametrize("hints", [("first", "second"), ("second", "first"), (None, "first")])
def test_run_keeps_first_hint_of_repeated_problem(docs_tree: Path, hints: tuple[str | None, str]) -> None:
    checker = Checker(docs_tree)
    checker.loading_problems.extend(Problem("meta/x.md", 1, "same", hint=hint) for hint in hints)
    assert [p.hint for p in checker.run()] == [hints[0]]


def test_run_sorts_problems_by_path_as_printed(docs_tree: Path):
    # Without its "docs/", "roadmap.md" would come after "docspecsite.toml".
    write_config(docs_tree, f'{OUTSIDE_FILES_CONFIG}[code_components]\n"sample.mod" = ["nope"]\n')
    write_guide_file(docs_tree, "CLAUDE.md", "[link](gone.md)")
    link_place = add_link(docs_tree, "gone.md")
    places = [str(p).split(": ")[0] for p in Checker(docs_tree).run()]
    assert places == ["CLAUDE.md:7", link_place, "docspecsite.toml"]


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


def test_unknown_values_in_milestone_note_fail_check_on_note_line(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    roadmap_path = docs_tree / "docs/roadmap.md"
    edit_text(roadmap_path, lambda text: f"{text}\n## Import\n\n> **Milestone:** `someday`, `high`\n")
    note_line_number = len(roadmap_path.read_text(encoding="utf-8").splitlines())
    exit_code = main(["--repo", str(docs_tree), "check"])
    assert exit_code == 1
    assert capsys.readouterr().out.splitlines() == [
        f'docs/roadmap.md:{note_line_number}: "priority" must be one of: must, should, could',
        f'docs/roadmap.md:{note_line_number}: unknown milestone "someday" (milestones are listed in roadmap.md)',
    ]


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


@pytest.mark.parametrize("source", [b'"""Bad \xff."""\n', b"def f(:\n"], ids=["not UTF-8", "syntax error"])
def test_run_reports_unreadable_package_as_code_problem(code_tree: Path, source: bytes):
    (code_tree / "tools/sample/src/sample/__init__.py").write_bytes(source)
    problems = Checker(code_tree).run()
    assert not [p for p in problems if p.path == ProjectConfig.CONFIG_FILE]
    [bad] = [p for p in problems if "cannot load code" in p.message]
    assert bad.message.startswith("cannot load code: cannot load the code of package sample: ")
    assert bad.path in ("(code)", "tools/sample/src/sample/bad.py")
    assert not bad.under_docs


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


@pytest.mark.parametrize(
    ("files", "reason"),
    [
        pytest.param(
            {"tools/sample/src/a.b/__init__.py": b""},
            "the name of tools/sample/src/a.b is not a valid Python package name",
            id="package name",
        ),
        pytest.param(
            {"lib/python/other/__init__.py": b"", "tools/linked/src": "../../lib/python"},
            "tools/linked/src leads through a symlink, code_dirs must name the real directory",
            id="symlinked code directory",
        ),
        pytest.param(
            {
                "lib/python/src/other/__init__.py": b'"""See :meth:`gone`."""\n',
                "tools/linked": "../lib/python",
            },
            "tools/linked/src leads through a symlink, code_dirs must name the real directory",
            id="code directory below a symlink",
        ),
        pytest.param(
            {
                "tools/sample/src/spread/__init__.py": (
                    b'__path__ = __import__("pkgutil").extend_path(__path__, __name__)\n'
                )
            },
            "the __init__.py of package spread makes it a namespace package",
            id="pkgutil namespace package",
        ),
        pytest.param(
            {"tools/sample/src/spread/__init__.py": b'__import__("pkg_resources").declare_namespace(__name__)\n'},
            "the __init__.py of package spread makes it a namespace package",
            id="pkg_resources namespace package",
        ),
    ],
)
def test_code_that_cannot_be_loaded_is_one_problem(code_tree: Path, files: Mapping[str, bytes | str], reason: str):
    write_roles_module(code_tree, 'def f() -> None:\n    """See :meth:`gone`."""\n')  # not checked, so no problem
    add_files(code_tree, files)
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert problems == [f"(code): cannot load code: {reason}"]


def test_code_check_reads_what_symlink_inside_code_dir_leads_to(code_tree: Path):
    source = b'"""See :meth:`gone`."""\n'
    add_files(code_tree, {"lib/extra.py": source, "tools/sample/src/sample/extra.py": "../../../../lib/extra.py"})
    problems = [str(p) for p in Checker(code_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))]
    assert problems == ['tools/sample/src/sample/extra.py:1: unknown code element: ":meth:`gone`"']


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
        '  hint: refer to code with a role, such as ":meth:`.attempt`"'
    ) in problems
    assert not any(".go`" in p for p in problems)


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


def run_check(root: Path) -> str:
    return "\n".join(str(p) for p in Checker(root).run())


def find_problems_at(root: Path, path: str) -> list[str]:
    """Return the problems on a path relative to ``docs/`` or below it."""
    return [str(p) for p in Checker(root).run() if p.under_docs and (p.path == path or p.path.startswith(f"{path}/"))]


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


def test_check_symlink_inside_templates_not_reported(docs_tree: Path):
    templates = docs_tree / "docs" / "meta" / "templates"
    templates.mkdir()
    (templates / "behavior-doc.md").write_text("---\ntitle: <Name>\n---\n")
    (templates / "note.md").symlink_to("behavior-doc.md")
    problems = find_problems_at(docs_tree, "meta/templates/note.md")
    assert problems == []


def test_check_link_to_symlink_to_nothing_is_broken(docs_tree: Path) -> None:
    write_guides(docs_tree)
    (docs_tree / "docs" / "guides" / "old.png").symlink_to("gone.png")
    write_doc(docs_tree, "meta/a.md", "[o](../guides/old.png)\n")
    [problem] = find_link_problems(docs_tree)
    assert problem.endswith(": broken link: docs/guides/old.png does not exist")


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


def test_related_list_with_deprecated_behavior_doc_only(docs_tree: Path):
    write_scenario_docs(docs_tree, related=["behavior/old.md"])
    write_doc(docs_tree, "behavior/old.md", "# Old\n", status="deprecated")
    assert find_scenario_problems(docs_tree) == [f"{RELATED_PROBLEM}\n{RELATED_HINT}"]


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


@pytest.mark.parametrize("case", ["deprecated", "redirect", "index", "behavior"])
def test_docs_rule_does_not_apply_to(docs_tree: Path, case: str):
    write_scenario_docs(docs_tree)
    path = {"index": "scenarios/index.md", "behavior": "behavior/import.md"}.get(case, "scenarios/import.md")
    front_matter_by_case = {
        "deprecated": {"status": "deprecated"},
        "redirect": {"status": "redirect", "redirect_kind": "removed", "reason": "Gone."},
    }
    front_matter = front_matter_by_case.get(case, {})
    file = write_doc(docs_tree, path, "# Doc\n", related=[], **front_matter)
    if case == "index":
        edit_text(file, lambda text: text + "\n## Docs in this folder\n\n- [import.md](import.md) — Import.\n")
    assert not any('"related" names' in p for p in find_problems_at(docs_tree, path))


def test_scenario_doc_with_wrong_status_gets_related_problem_too(docs_tree: Path):
    write_scenario_docs(docs_tree, status="done", related=[])
    assert find_scenario_problems(docs_tree) == [
        f"{RELATED_PROBLEM}\n{RELATED_HINT}",
        (
            'docs/scenarios/import.md:1: "status" must be one of: draft, parked-draft, specified, changed, '
            "implemented, deprecated, redirect"
        ),
    ]


def test_doc_with_custom_status_must_name_doc_of_its_owner_layers(docs_tree: Path):
    write_config(docs_tree, '[layers.lab]\nrelated_owners = ["behavior"]\nstatuses = ["running"]\n')
    write_doc(docs_tree, "lab/a.md", "# A\n", status="running", related=[])
    assert find_problems_at(docs_tree, "lab/a.md") == [
        (
            'docs/lab/a.md:1: "related" names no behavior doc with a build status that is neither deprecated '
            'nor redirect\n  hint: add to "related" the behavior docs whose rules this doc gives cases for'
        ),
    ]


@pytest.mark.parametrize("related", [["behavior/"], ["../README.md"]])
def test_related_entry_naming_directory_or_path_outside_docs_does_not_count(
    docs_tree: Path, related: list[str]
) -> None:
    write_scenario_docs(docs_tree, related=related)
    (docs_tree / "README.md").write_text("Readme.\n", encoding="utf-8")
    assert RELATED_PROBLEM in [p.splitlines()[0] for p in find_scenario_problems(docs_tree)]


def test_glossary_in_scenarios_directory_is_read_as_glossary(docs_tree: Path):
    write_scenario_docs(docs_tree)
    write_doc(docs_tree, "scenarios/glossary.md", "# Glossary\n", status="implemented", related=["behavior/import.md"])
    problems = find_problems_at(docs_tree, "scenarios/glossary.md")
    assert problems == [
        "warning(level=2): front_matter.ignored_build_status: docs/scenarios/glossary.md:1: "
        + IGNORED_IMPLEMENTED_MESSAGE
    ]


@pytest.mark.parametrize("related", [[], ["architecture/components.md"]])
def test_glossary_below_scenarios_must_name_docs_it_gives_cases_for(docs_tree: Path, related: list[str]):
    write_scenario_docs(docs_tree)
    write_doc(docs_tree, "scenarios/glossary/terms.md", "# Terms\n", status=None, related=related)
    problems = find_problems_at(docs_tree, "scenarios/glossary/terms.md")
    assert problems == [
        f"{RELATED_PROBLEM}\n{RELATED_HINT}".replace("scenarios/import.md", "scenarios/glossary/terms.md")
    ]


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
        '[layers.lab]\nstatuses = ["running", "specified"]\nbuild_tracked = false\n'
        'required_fields = ["title", "summary", "layer"]\n',
        encoding="utf-8",
    )
    write_doc(docs_tree, "index.md", ROOT_INDEX_WITH_LAB)
    write_doc(docs_tree, "lab/index.md", "# Lab\n\n## Docs in this folder\n\n- [a.md](a.md) — A.\n", status="running")
    write_doc(docs_tree, "lab/a.md", "# A\n", status=["running", "specified"])
    assert [str(p) for p in Checker(docs_tree).run()] == []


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
        # The kind defined later gives the value: the docs of log/ need an index.
        "docs/experiments/a/log: directory has no index.md",
        'docs/experiments/a/log/two.md:1: missing required field "summary"',
        (
            "docspecsite.toml: doc_kinds.log and doc_kinds.entry set index_entry to none and folder for "
            "docs/experiments/a/log/one.md\n"
            "  hint: change a match glob or give one kind a higher priority"
        ),
    ]


@pytest.mark.parametrize(
    "href_end",
    [
        "/docs/setup.md",
        "/docs/setup.md#install",
        "/src",
        "/src/",
        "/docs#anything",
        "",
        "/",
        "/src/a.py#L10",
    ],
)
def test_link_to_target_in_listed_sibling_repo_passes(docs_tree: Path, href_end: str):
    repo_name = make_sibling_repo(docs_tree).name
    write_sibling_repo_config(docs_tree, repo_name)
    add_link(docs_tree, f"../../{repo_name}{href_end}")
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize(
    ("href_end", "message"),
    [
        ("/docs/gone.md", "not found in sibling repo {repo_name}: docs/gone.md"),
        ("/docs/gone.md#install", "not found in sibling repo {repo_name}: docs/gone.md"),
        ("/docs/setup.md#remove", 'no heading "#remove" in sibling repo {repo_name}: docs/setup.md'),
    ],
)
def test_link_to_missing_target_in_listed_sibling_repo_warns(
    docs_tree: Path, monkeypatch: pytest.MonkeyPatch, href_end: str, message: str
):
    repo_name = make_sibling_repo(docs_tree).name
    write_sibling_repo_config(docs_tree, repo_name)
    place = add_link(docs_tree, f"../../{repo_name}{href_end}")
    expected_problems = [f"warning(level=1): link.sibling_target: {place}: {message.format(repo_name=repo_name)}"]
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == expected_problems
    # The sibling repo is found from a relative root too.
    monkeypatch.chdir(docs_tree)
    problems_from_relative_root = [str(p) for p in Checker(Path(".")).run()]
    assert problems_from_relative_root == expected_problems


def test_link_to_undecodable_doc_of_sibling_repo_warns_only_with_anchor(docs_tree: Path):
    sibling_root = make_sibling_repo(docs_tree)
    (sibling_root / "docs/setup.md").write_bytes(b"# T\xff\n")
    write_sibling_repo_config(docs_tree, sibling_root.name)
    add_link(docs_tree, f"../../{sibling_root.name}/docs/setup.md")
    problems_without_anchor = Checker(docs_tree).run()
    assert problems_without_anchor == []
    place = add_link(docs_tree, f"../../{sibling_root.name}/docs/setup.md#install")
    problems_with_anchor = [str(p) for p in Checker(docs_tree).run()]
    assert problems_with_anchor == [
        (
            f"warning(level=1): link.sibling_target: {place}: cannot read in sibling repo {sibling_root.name}: "
            "docs/setup.md: not valid UTF-8 (invalid start byte at byte 3)"
        )
    ]


def test_link_with_anchor_to_sibling_repo_folder_named_like_doc_passes(docs_tree: Path):
    sibling_root = make_sibling_repo(docs_tree)
    (sibling_root / "docs/old.md").mkdir()
    write_sibling_repo_config(docs_tree, sibling_root.name)
    add_link(docs_tree, f"../../{sibling_root.name}/docs/old.md#anything")
    problems = Checker(docs_tree).run()
    assert problems == []


def test_link_to_listed_sibling_repo_that_is_not_cloned_passes(docs_tree: Path):
    write_sibling_repo_config(docs_tree, "example-core")
    add_link(docs_tree, "../../example-core/docs/gone.md")
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize("href_end", ["/docs/setup.md", ""])
@pytest.mark.parametrize("is_cloned", [True, False])
def test_link_to_unlisted_sibling_repo_is_problem_with_hint(docs_tree: Path, href_end: str, *, is_cloned: bool):
    repo_name = make_sibling_repo(docs_tree).name if is_cloned else "example-core"
    href = f"../../{repo_name}{href_end}"
    place = add_link(docs_tree, href)
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [
        (
            f"{place}: link points outside the repository: {href}\n"
            f'  hint: to link to the sibling repo "{repo_name}", add it with its web address to "[sibling_repos]" in '
            '"docspecsite.toml"'
        )
    ]


@pytest.mark.parametrize("href", ["../..", "../../..", "../../../example-core/docs/setup.md"])
def test_link_out_of_repo_that_names_no_sibling_repo_has_no_hint(docs_tree: Path, href: str):
    write_sibling_repo_config(docs_tree, "example-core")
    place = add_link(docs_tree, href)
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [f"{place}: link points outside the repository: {href}"]


def test_links_of_text_outside_docs_are_checked_from_its_folder(docs_tree: Path):
    repo_name = make_sibling_repo(docs_tree).name
    write_sibling_repo_config(docs_tree, repo_name)
    text = (
        "---\nname: tools\nkind: x\n---\n"
        f"[ok](../docs/roadmap.md#roadmap)\n[no file](gone.md)\n[no heading](../docs/roadmap.md#gone)\n"
        f"[ok](../../{repo_name}/docs/setup.md)\n[no file](../../{repo_name}/gone.md)\n"
        "[unlisted](../../example-core/a.md)\n[absolute](/a.md)\n"
    )
    problems = Checker(docs_tree).link_check.check_file(CheckedFile.from_text("tools/README.md", text))
    assert [(p.repo_path, p.line_number, p.message, p.kind_name) for p in problems] == [
        ("tools/README.md", 11, "use a relative link instead of /a.md", None),
        ("tools/README.md", 6, "broken link: tools/gone.md does not exist", None),
        ("tools/README.md", 7, 'no heading "#gone" in docs/roadmap.md', None),
        (
            "tools/README.md",
            9,
            f"not found in sibling repo {repo_name}: gone.md",
            WarningKindName.SIBLING_TARGET,
        ),
        ("tools/README.md", 10, "link points outside the repository: ../../example-core/a.md", None),
    ]


def test_link_to_file_with_space_in_sibling_repo_passes(docs_tree: Path):
    sibling_root = make_sibling_repo(docs_tree)
    (sibling_root / "docs/my setup.md").write_text("# Setup\n", encoding="utf-8")
    write_sibling_repo_config(docs_tree, sibling_root.name)
    add_link(docs_tree, f"../../{sibling_root.name}/docs/my%20setup.md#setup")
    problems = Checker(docs_tree).run()
    assert problems == []


def test_symlink_in_sibling_repo_is_followed_out_of_it(docs_tree: Path):
    sibling_root = make_sibling_repo(docs_tree)
    (sibling_root / "docs/alias.md").symlink_to(docs_tree / "docs/roadmap.md")
    write_sibling_repo_config(docs_tree, sibling_root.name)
    add_link(docs_tree, f"../../{sibling_root.name}/docs/alias.md")
    problems = Checker(docs_tree).run()
    assert problems == []


def test_link_to_symlink_to_nothing_in_sibling_repo_warns(docs_tree: Path):
    sibling_root = make_sibling_repo(docs_tree)
    (sibling_root / "docs/old.md").symlink_to("gone.md")
    write_sibling_repo_config(docs_tree, sibling_root.name)
    place = add_link(docs_tree, f"../../{sibling_root.name}/docs/old.md#setup")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [
        f"warning(level=1): link.sibling_target: {place}: not found in sibling repo {sibling_root.name}: docs/old.md"
    ]


@pytest.mark.parametrize(
    ("href", "message"),
    [
        ("docs/gone.md", "broken link: docs/gone.md does not exist"),
        ("docs/roadmap.md#remove", 'no heading "#remove" in docs/roadmap.md'),
        ("tools/README.md#remove", 'no heading "#remove" in tools/README.md'),
        ("#remove", 'no heading "#remove" in CLAUDE.md'),
        ("docs/#remove", 'no heading "#remove" in docs/index.md'),
        ("", "empty link target"),
        ("code:", "empty code: target"),
        ("ftp://example.com/setup", "unsupported link scheme: ftp://example.com/setup"),
        ("web-api:orders", "web-api: links cannot be resolved yet (no API schema): web-api:orders"),
        ("/docs/setup.md", "use a relative link instead of /docs/setup.md"),
    ],
)
def test_broken_link_in_listed_outside_file_is_problem(docs_tree: Path, href: str, message: str):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    add_files(docs_tree, {"tools/README.md": b"# Tools\n"})
    write_guide_file(docs_tree, "CLAUDE.md", f"[link]({href})")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [f"CLAUDE.md:7: {message}"]


@pytest.mark.parametrize(
    "line_7",
    [
        "[link](docs/roadmap.md)",
        "[link](docs/roadmap.md#roadmap)",
        "[link](#commands)",
        "[link](tools)",
        "[link](tools#anything)",
        "[link](local.txt)",
        "[link](https://example.com/gone)",
        "[link](code:example.gone)",
        "`docs/gone.md`",
    ],
)
def test_line_without_broken_link_in_listed_outside_file_passes(git_repo: Path, line_7: str):
    write_config(git_repo, OUTSIDE_FILES_CONFIG)
    add_files(git_repo, {".gitignore": b"local.txt\n", "local.txt": b"", "tools/README.md": b"# Tools\n"})
    write_guide_file(git_repo, "CLAUDE.md", line_7)
    problems = Checker(git_repo).run()
    assert problems == []


def test_link_in_listed_outside_file_starts_at_folder_of_file(docs_tree: Path):
    write_config(docs_tree, TOOLS_FILES_CONFIG)
    write_guide_file(docs_tree, "tools/agents/review.md", "[link](../../docs/roadmap.md#roadmap)")
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize(
    ("href", "expected_problems"),
    [
        (
            "notes.md#install",
            ['CLAUDE.md:7: cannot check heading "#install": notes.md: not valid UTF-8 (invalid start byte at byte 3)'],
        ),
        ("notes.md", []),
    ],
)
def test_link_to_undecodable_markdown_file_outside_docs_is_problem_only_with_anchor(
    docs_tree: Path, href: str, expected_problems: list[str]
):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    add_files(docs_tree, {"notes.md": b"# N\xff\n"})
    write_guide_file(docs_tree, "CLAUDE.md", f"[link]({href})")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == expected_problems


def test_link_to_missing_file_of_listed_sibling_repo_in_listed_outside_file_warns(docs_tree: Path):
    repo_name = make_sibling_repo(docs_tree).name
    write_config(docs_tree, f'{OUTSIDE_FILES_CONFIG}[sibling_repos]\n{repo_name} = "https://example.org/core"\n')
    write_guide_file(docs_tree, "CLAUDE.md", f"[link](../{repo_name}/docs/gone.md)")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [
        f"warning(level=1): link.sibling_target: CLAUDE.md:7: not found in sibling repo {repo_name}: docs/gone.md"
    ]


@pytest.mark.parametrize(
    ("href", "hint"),
    [
        (
            "../example-app/README.md",
            (
                'to link to the sibling repo "example-app", add it with its web address to "[sibling_repos]" in '
                '"docspecsite.toml"'
            ),
        ),
        ("../../example-core", None),
    ],
)
def test_link_out_of_repo_in_listed_outside_file_is_problem(docs_tree: Path, href: str, hint: str | None):
    write_config(docs_tree, f'{OUTSIDE_FILES_CONFIG}[sibling_repos]\nexample-core = "https://example.org/core"\n')
    write_guide_file(docs_tree, "CLAUDE.md", f"[link]({href})")
    problems = [(p.repo_path, p.line_number, p.message, p.hint) for p in Checker(docs_tree).run()]
    assert problems == [("CLAUDE.md", 7, f"link points outside the repository: {href}", hint)]


@pytest.mark.parametrize(
    ("kind_name", "line_7"),
    [
        ("link.sibling_target", "[link](../{repo_name}/docs/gone.md)"),
        ("text.line_length", "x" * 900),
    ],
)
def test_warning_kind_can_be_off_for_listed_outside_file(docs_tree: Path, kind_name: str, line_7: str):
    repo_name = make_sibling_repo(docs_tree).name
    write_config(
        docs_tree,
        f'{OUTSIDE_FILES_CONFIG}[check.warnings.{kind_name}]\noff_for_paths = ["CLAUDE.md"]\n'
        f'[sibling_repos]\n{repo_name} = "https://example.org/core"\n',
    )
    write_guide_file(docs_tree, "CLAUDE.md", line_7.format(repo_name=repo_name))
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize(
    ("globs_toml", "files", "place"),
    [
        pytest.param(
            '["tools/**/*.md"]',
            {".gitignore": b"local.md\n", "tools/local.md": b"# T\n[x](gone.md)"},
            "tools/local.md:2",
            id="ignored",
        ),
        pytest.param('["**/*.md"]', {".venv/lib/README.md": b"# T\n[x](gone.md)"}, ".venv/lib/README.md:2", id="venv"),
        pytest.param('["CLAUDE.md", "*.md"]', {"CLAUDE.md": b"# T\n[x](gone.md)"}, "CLAUDE.md:2", id="two-globs"),
        pytest.param(
            '["*.md", "CLAUDE.md"]', {"CLAUDE.md": b"# T\n[x](gone.md)"}, "CLAUDE.md:2", id="two-globs-wildcard-first"
        ),
        pytest.param(
            '["CLAUDE.md"]', {"AGENTS.md": b"# T\n[x](gone.md)", "CLAUDE.md": "AGENTS.md"}, "CLAUDE.md:2", id="symlink"
        ),
        pytest.param(
            '["tools/agents/*.md"]',
            {"shared/agents/review.md": b"# T\n[x](gone.md)", "tools/agents": "../shared/agents"},
            "tools/agents/review.md:2",
            id="symlinked-folder",
        ),
    ],
)
def test_file_that_glob_matches_is_read_once_wherever_it_lies(
    git_repo: Path, globs_toml: str, files: Mapping[str, bytes | str], place: str
):
    write_config(git_repo, f"[check]\nfiles_outside_docs = {globs_toml}\n")
    add_files(git_repo, files)
    places = [str(p).split(": ")[0] for p in Checker(git_repo).run()]
    assert places == [place]


def test_doc_that_outside_glob_matches_is_read_once_as_doc(docs_tree: Path):
    write_config(docs_tree, '[check]\nfiles_outside_docs = ["**/*.md"]\n')
    place = add_link(docs_tree, "gone.md")
    outside_file_paths = OutsideFilesCheck(docs_tree, ["**/*.md"], []).find_file_paths("**/*.md")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert outside_file_paths == set()
    assert problems == [f"{place}: broken link: docs/gone.md does not exist"]


def test_links_of_listed_symlink_start_at_folder_of_symlink(docs_tree: Path):
    write_config(docs_tree, TOOLS_FILES_CONFIG)
    add_files(
        docs_tree,
        {
            "shared/agents.md": b"# Agents\n\n[link](README.md)\n",
            "tools/CLAUDE.md": "../shared/agents.md",
            "tools/README.md": b"# Tools\n",
        },
    )
    problems = Checker(docs_tree).run()
    assert problems == []


def test_double_star_does_not_go_into_symlinked_folder(docs_tree: Path):
    write_config(docs_tree, TOOLS_FILES_CONFIG)
    add_files(docs_tree, {"shared/agents/review.md": b"[x](gone.md)\n", "tools/agents": "../shared/agents"})
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("README.md", id="not-matched"),
        pytest.param("tools/notes.txt", id="other-suffix"),
        pytest.param("tools/old.md/notes.txt", id="folder-named-like-markdown-file"),
    ],
)
def test_file_that_is_not_listed_markdown_file_is_not_read(docs_tree: Path, path: str):
    write_config(docs_tree, '[check]\nfiles_outside_docs = ["tools/**"]\n')
    add_files(docs_tree, {path: b"[x](gone.md)\n"})
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any folder")
@pytest.mark.parametrize(
    ("entry", "expected_entry_problems"),
    [
        pytest.param("tools/**", [], id="wildcard"),
        pytest.param(
            "tools/locked/review.md",
            [
                (
                    'docspecsite.toml: check.files_outside_docs[0]: "tools/locked/review.md" gives no file to check\n'
                    '  hint: name a Markdown file outside "docs/", or use a wildcard for the files of a folder, as in '
                    '"tools/**/*.md"'
                )
            ],
            id="no-wildcard",
        ),
    ],
)
def test_file_in_unreadable_folder_is_problem_only_for_entry_without_wildcard(
    docs_tree: Path, entry: str, expected_entry_problems: list[str]
):
    write_config(docs_tree, f'[check]\nfiles_outside_docs = ["{entry}"]\n')
    add_files(docs_tree, {"tools/locked/review.md": b"[x](gone.md)\n"})
    place = add_link(docs_tree, "gone.md")
    locked_dir = docs_tree / "tools/locked"
    locked_dir.chmod(0)
    try:
        problems = [str(p) for p in Checker(docs_tree).run()]
    finally:
        locked_dir.chmod(0o755)
    assert problems == [f"{place}: broken link: docs/gone.md does not exist", *expected_entry_problems]


@pytest.mark.parametrize(
    "config_text",
    [
        pytest.param("", id="not-set"),
        pytest.param('[check]\nfiles_outside_docs = ["gone/**/*.md"]\n', id="star"),
        pytest.param('[check]\nfiles_outside_docs = ["gone?.md"]\n', id="question-mark"),
        pytest.param('[check]\nfiles_outside_docs = ["gone[0-9].md"]\n', id="bracket"),
    ],
)
def test_unset_list_or_wildcard_entry_that_gives_no_file_is_silent(docs_tree: Path, config_text: str):
    write_config(docs_tree, config_text)
    write_guide_file(docs_tree, "CLAUDE.md", "[link](gone.md)")
    problems = Checker(docs_tree).run()
    assert problems == []


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param("gone.md", id="missing"),
        pytest.param("tools", id="folder"),
        pytest.param("tools/notes.txt", id="other-suffix"),
        pytest.param("docs/roadmap.md", id="doc"),
        pytest.param(".", id="root-folder"),
    ],
)
def test_entry_without_wildcard_that_gives_no_file_is_problem(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], entry: str
):
    write_config(docs_tree, f'[check]\nfiles_outside_docs = ["CLAUDE.md", "{entry}"]\n')
    add_files(docs_tree, {"CLAUDE.md": b"# Guide\n", "tools/notes.txt": b""})
    place = add_link(docs_tree, "gone.md")
    exit_code = main(["--repo", str(docs_tree), "check"])
    assert exit_code == 1
    assert capsys.readouterr().out.splitlines() == [
        f"{place}: broken link: docs/gone.md does not exist",
        f'docspecsite.toml: check.files_outside_docs[1]: "{entry}" gives no file to check',
        (
            '  hint: name a Markdown file outside "docs/", or use a wildcard for the files of a folder, as in '
            '"tools/**/*.md"'
        ),
    ]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param(b"# T\xff\n", "not valid UTF-8 (invalid start byte at byte 3)", id="not-utf8"),
        pytest.param("gone.md", "cannot be read: No such file or directory", id="symlink-to-nothing"),
    ],
)
def test_unreadable_listed_outside_file_is_one_problem_and_others_are_checked(
    docs_tree: Path, content: bytes | str, message: str
):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    add_files(docs_tree, {"CLAUDE.md": content})
    write_guide_file(docs_tree, "tools/README.md", "[link](gone.md)")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [f"CLAUDE.md: {message}", "tools/README.md:7: broken link: tools/gone.md does not exist"]


def test_outside_files_check_runs_each_file_check_on_each_file(docs_tree: Path):
    add_files(docs_tree, {"CLAUDE.md": b"[link](gone.md)\n", "tools/README.md": b"Text.\n"})
    file_checks = [LinkCheck(docs_tree, {}), TitleCheck()]
    problems = OutsideFilesCheck(docs_tree, ["CLAUDE.md", "tools/*.md"], file_checks).check_files()
    assert [(p.repo_path, p.line_number, p.message) for p in problems] == [
        ("CLAUDE.md", 1, "broken link: gone.md does not exist"),
        ("CLAUDE.md", 1, TitleCheck.NOT_TITLE_MESSAGE),
        ("tools/README.md", 1, TitleCheck.NOT_TITLE_MESSAGE),
    ]


def test_lines_of_listed_outside_file_count_front_matter(docs_tree: Path):
    write_config(docs_tree, TOOLS_FILES_CONFIG)
    add_files(docs_tree, {"tools/README.md": b"---\nname: tools\nkind: x\n---\n\n# Tools\n[link](gone.md)\n"})
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == ["tools/README.md:7: broken link: tools/gone.md does not exist"]


@pytest.mark.parametrize(
    ("text", "line_number", "hint"),
    [
        pytest.param(
            "## Commands\n", 1, 'add a "#" title heading at the top, after any front matter', id="no-front-matter"
        ),
        pytest.param(
            "---\ntitle: Guide\n---\n\n## Commands\n",
            5,
            'add a "#" title heading at the top, after any front matter',
            id="front-matter-title",
        ),
        pytest.param(
            "---\ntitle: [\n---\n\n## Commands\n",
            5,
            'add a "#" title heading at the top, after any front matter',
            id="bad-yaml",
        ),
        pytest.param(
            "Some text\n\n# Guide\n", 1, 'move this text below "# Guide", or remove it', id="text-before-title"
        ),
    ],
)
def test_listed_outside_file_that_does_not_start_with_title_is_problem(
    docs_tree: Path, text: str, line_number: int, hint: str
):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    add_files(docs_tree, {"CLAUDE.md": text.encode()})
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [f"CLAUDE.md:{line_number}: the file does not start with its title heading\n  hint: {hint}"]


def test_second_level_one_heading_in_listed_outside_file_is_problem(docs_tree: Path):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    write_guide_file(docs_tree, "CLAUDE.md", "# Rules")
    problems = [str(p) for p in Checker(docs_tree).run()]
    assert problems == [
        (
            'CLAUDE.md:7: "# Rules" is a second level-1 heading, while a file has only one, its title\n'
            '  hint: write it as "## Rules"'
        )
    ]


@pytest.mark.parametrize(
    "front_matter_text",
    [
        pytest.param("", id="none"),
        pytest.param("---\ntitle: [\n---\n", id="bad-yaml"),
        pytest.param("---\nname: guide\n---\n", id="no-required-field"),
        pytest.param(f"---\nsummary: {'x' * 300}\n---\n", id="long-summary"),
    ],
)
def test_front_matter_of_listed_outside_file_is_not_checked(docs_tree: Path, front_matter_text: str):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    add_files(docs_tree, {"CLAUDE.md": f"{front_matter_text}# Guide\n".encode()})
    problems = Checker(docs_tree).run()
    assert problems == []


def test_long_line_in_listed_outside_file_warns(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    write_guide_file(docs_tree, "CLAUDE.md", "x" * 900)
    exit_code = main(["--repo", str(docs_tree), "check"])
    assert exit_code == 0
    assert capsys.readouterr().out == (
        "warning(level=2): text.line_length: CLAUDE.md:7: line of 900 characters, 12% over the limit of 800\n"
    )


def test_size_of_listed_outside_file_counts_front_matter(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_config(docs_tree, OUTSIDE_FILES_CONFIG)
    front_matter_text = f"---\nnote: {'x' * 1985}\n---\n"  # 2000 characters
    body = "# Guide\n" + "filler text\n" * 2416  # 29000 characters
    add_files(docs_tree, {"CLAUDE.md": f"{front_matter_text}{body}".encode()})
    exit_code = main(["--repo", str(docs_tree), "check"])
    assert exit_code == 0
    assert capsys.readouterr().out == (
        "warning(level=2): doc.size: CLAUDE.md: file of 31000 characters, 3% over the limit of 30000\n"
    )


@pytest.mark.parametrize(
    ("kind_name", "text"),
    [
        ("text.line_length", "x" * 900),
        ("doc.size", "filler text\n" * 2600),  # over 30000 characters
    ],
)
def test_text_warning_kind_at_level_0_gives_no_warning_on_listed_outside_file(
    docs_tree: Path, kind_name: str, text: str
):
    write_config(docs_tree, f"{OUTSIDE_FILES_CONFIG}[check.warnings.{kind_name}]\nlevel = 0\n")
    write_guide_file(docs_tree, "CLAUDE.md", text)
    problems = Checker(docs_tree).run()
    assert problems == []


def test_body_checks_off_for_every_doc_leaves_title_check_of_listed_outside_file_on(docs_tree: Path):
    write_config(docs_tree, f'{OUTSIDE_FILES_CONFIG}[doc_kinds.plain]\nmatch = ["**"]\nbody_checks = false\n')
    add_files(docs_tree, {"CLAUDE.md": b"## Commands\n"})
    problems = [p.format_report(show_hint=False) for p in Checker(docs_tree).run()]
    assert problems == ["CLAUDE.md:1: the file does not start with its title heading"]


# ---- Main cases ----


@pytest.mark.main_case
def test_old_decision_field_of_adr_is_printed_as_warning_of_level_2(docs_tree: Path):
    write_config(docs_tree, 'adr_prefix = "APP"\n')
    path = "architecture/decisions/APP-0001-a.md"
    write_doc(docs_tree, path, "# ADR\n", status="implemented", decision="accepted", date="2026-11-18")
    assert find_problems_at(docs_tree, path) == [
        (
            "warning(level=2): front_matter.old_decision_field: docs/architecture/decisions/APP-0001-a.md:1: "
            '"decision" is no longer used: remove it'
        )
    ]


@pytest.mark.main_case
def test_run_takes_adr_prefix_from_config(docs_tree: Path):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr_prefix = "DSS"\nexternal_adr_prefixes = ["BASE", "PYRF"]\n')
    for name in ("BASE-0001-a.md", "DSS-0001-b.md", "APP-0001-c.md", "PYRF-0001-d.md"):
        write_doc(docs_tree, f"architecture/decisions/{name}", date="2026-11-18")
    found = [p for p in Checker(docs_tree).run() if "ADR file name" in p.message]
    assert [(p.path, p.message) for p in found] == [
        (
            "architecture/decisions/APP-0001-c.md",
            (
                "ADR file name must be <PREFIX>-NNNN-<slug>.md, with a PREFIX set by adr_prefix or "
                "external_adr_prefixes in docspecsite.toml (set now: BASE, PYRF, DSS)"
            ),
        )
    ]
