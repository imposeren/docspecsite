import importlib.metadata
import json
import os
import re
import subprocess
import sys
import tomllib
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from conftest import (
    SCENARIO_IMPLEMENTED_WARNING,
    add_files,
    count_site_pages,
    init_git_repo,
    make_commit,
    run_git,
    write_config,
    write_doc,
    write_roles_module,
    write_scenario_docs,
)

from docspecsite.build import BuildResult, SiteBuilder
from docspecsite.cli import main
from docspecsite.config import ProjectConfig, SiteRendererName
from docspecsite.errors import DocspecsiteWarning, InternalErrorWarning
from docspecsite.git import Git, GitError

# Runs the command line in an interpreter where the modules listed in its first argument (JSON) cannot be imported.
_BLOCKED_MODULES_SCRIPT = """\
import json, sys
sys.modules.update(dict.fromkeys(json.loads(sys.argv.pop(1))))
from docspecsite.cli import main
sys.exit(main(sys.argv[1:]))
"""
_SUBPROCESS_TIMEOUT_S = 60
_STRICT_UTF8_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8:strict"}
# The command prints docspecsite's warnings, which these tests check; as errors they would stop it before it prints.
_SHOW_DOCSPECSITE_WARNINGS = pytest.mark.filterwarnings("default::docspecsite.errors.DocspecsiteWarning")


def _extract_doc_output(out: str, path: str) -> str:
    """Return the problem lines of ``path`` in ``check`` output, each with the hint lines under it."""
    kept: list[str] = []
    is_doc_problem = False
    for line in out.splitlines(keepends=True):
        if not line.startswith("  hint: "):
            is_doc_problem = line.startswith(f"{path}:")
        if is_doc_problem:
            kept.append(line)
    return "".join(kept)


@pytest.fixture
def code_only_repo(tmp_path: Path) -> Path:
    """A git repository whose one commit has the package ``src/pkg`` and no ``docs/``."""
    root = tmp_path / "example"
    add_files(root, {"src/pkg/__init__.py": b'"""Package."""\n'})
    write_config(root, 'source_url = "https://github.com/o/r"\ncode_dirs = ["src"]\n')
    init_git_repo(root)
    make_commit(root, "add code")
    return root


@pytest.fixture(scope="module")
def module_names_outside_plain_install() -> list[str]:
    """Top-level modules of the installed packages that an install without the ``site`` extra does not bring.

    What a plain install brings is read from ``uv.lock``: docspecsite's dependencies and theirs, without extras.
    """
    locked_packages = {
        package["name"]: package
        for package in tomllib.loads((Path(__file__).parents[1] / "uv.lock").read_text(encoding="utf-8"))["package"]
    }
    plain_install_packages: set[str] = set()
    names_to_visit = ["docspecsite"]
    while names_to_visit:
        name = names_to_visit.pop()
        if name not in plain_install_packages:
            plain_install_packages.add(name)
            names_to_visit += [dependency["name"] for dependency in locked_packages[name].get("dependencies", [])]
    return [
        module_name
        for module_name, distributions in importlib.metadata.packages_distributions().items()
        # Distribution names normalized (PEP 503), as uv.lock writes them.
        if plain_install_packages.isdisjoint(
            re.sub(r"[-_.]+", "-", distribution).lower() for distribution in distributions
        )
    ]


def _run_without_modules(module_names: list[str], repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the command line on a repo in a new interpreter where the given top-level modules cannot be imported.

    The process gets a fresh home directory and none of the caller's environment but ``PATH`` and the git settings of
    the ``isolated_git_config`` fixture.
    """
    with TemporaryDirectory(prefix="docspecsite-test-home-") as home_dir:
        return subprocess.run(
            [sys.executable, "-c", _BLOCKED_MODULES_SCRIPT, json.dumps(module_names), "--repo", str(repo), *args],
            capture_output=True,
            text=True,
            env={
                "PATH": os.environ["PATH"],
                "HOME": home_dir,
                "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"],
                "GIT_CONFIG_NOSYSTEM": os.environ["GIT_CONFIG_NOSYSTEM"],
            },
            timeout=_SUBPROCESS_TIMEOUT_S,
            check=False,
        )


def test_version_prints_name_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert capsys.readouterr().out.strip() == f"docspecsite {project['version']}"


@pytest.mark.parametrize(("command", "default_note"), [("check", "(default: True)"), ("build", "(default: False)")])
def test_help_shows_set_defaults_only(capsys: pytest.CaptureFixture[str], command: str, default_note: str):
    with pytest.raises(SystemExit) as exc:
        main([command, "--help"])
    assert exc.value.code == 0
    # argparse wraps the help to the terminal width, which can break a default note over two lines
    help_text = " ".join(capsys.readouterr().out.split())
    assert default_note in help_text
    assert "(default: None)" not in help_text
    assert "(default: frozenset())" not in help_text


def test_docs_tree_fixture_is_valid_layout(docs_tree: Path) -> None:
    docs = docs_tree / "docs"
    assert (docs / "roadmap.md").is_file()
    assert (docs / "meta" / "vocabulary.md").is_file()
    for directory in [docs, *(p for p in docs.rglob("*") if p.is_dir())]:
        assert (directory / "index.md").is_file(), directory


def test_cli_check_exit_codes(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(docs_tree), "check"]) == 0
    capsys.readouterr()
    write_doc(docs_tree, "meta/a.md", "# A\n\n[x](nope.md)\n")
    assert main(["--repo", str(docs_tree), "check"]) == 1
    captured = capsys.readouterr()
    assert captured.out.startswith("docs/meta/a.md:")
    assert "nope.md does not exist" in captured.out
    assert "problem" in captured.err


def test_warning_alone_does_not_fail_check(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_scenario_docs(docs_tree, status="implemented")
    assert main(["--repo", str(docs_tree), "check"]) == 0
    out, err = capsys.readouterr()
    assert out.splitlines() == [SCENARIO_IMPLEMENTED_WARNING]
    assert err == "1 warning(s)\n"


def _write_meta_doc(root: Path, body: str, **front_matter: object) -> None:
    write_doc(
        root,
        "meta/index.md",
        "# Meta\n\n## Docs in this folder\n\n- [vocabulary.md](vocabulary.md) — V.\n- [a.md](a.md) — A.\n",
    )
    write_doc(root, "meta/a.md", body, **front_matter)


def test_warnings_come_after_problems(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_scenario_docs(docs_tree, status="implemented")
    _write_meta_doc(docs_tree, "# A\n\n[x](nope.md)\n")
    # a fail-on of 0 fails on no warning, so the exit code 1 comes from the problem alone
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text("[check]\nfail_on = 0\n")
    assert main(["--repo", str(docs_tree), "check"]) == 1
    out, err = capsys.readouterr()
    lines = out.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("docs/meta/a.md:")
    assert lines[1] == SCENARIO_IMPLEMENTED_WARNING
    assert err == "1 problem(s)\n1 warning(s)\n"


def test_strict_makes_warning_fail_check(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_scenario_docs(docs_tree, status="implemented")
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == 1
    out, err = capsys.readouterr()
    assert out.splitlines() == [SCENARIO_IMPLEMENTED_WARNING]
    assert err == "1 warning(s)\n"


def test_strict_passes_without_warnings_or_problems(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_scenario_docs(docs_tree)
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == 0
    assert capsys.readouterr() == ("", "")


def test_strict_with_problems_and_warnings_prints_both_counts(
    docs_tree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_scenario_docs(docs_tree, status="implemented")
    _write_meta_doc(docs_tree, "# A\n", status=["draft", "specified"])
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == 1
    out, err = capsys.readouterr()
    assert "  hint: " in out
    assert out.splitlines()[-1] == SCENARIO_IMPLEMENTED_WARNING
    assert err == "1 problem(s)\n1 warning(s)\n"
    assert main(["--repo", str(docs_tree), "check", "--strict", "--no-hints"]) == 1
    out, err = capsys.readouterr()
    assert "hint:" not in out
    assert out.splitlines()[-1] == SCENARIO_IMPLEMENTED_WARNING
    assert err == "1 problem(s)\n1 warning(s)\n"


def test_level_setting_changes_printed_level(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_scenario_docs(docs_tree, status="implemented")
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(
        "[check.warnings.front_matter.ignored_build_status]\nlevel = 3\n"
    )
    assert main(["--repo", str(docs_tree), "check"]) == 0
    assert capsys.readouterr().out.splitlines() == [SCENARIO_IMPLEMENTED_WARNING.replace("level=2", "level=3")]


def test_kind_at_level_0_prints_nothing_and_is_not_counted(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_scenario_docs(docs_tree, status="implemented")
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(
        "[check.warnings.front_matter.ignored_build_status]\nlevel = 0\n"
    )
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == 0
    assert capsys.readouterr() == ("", "")


# The sizes count the front matter too.
_BEHAVIOR_SIZE_WARNING = (
    "warning(level=2): doc.size: docs/behavior/import.md: file of 3741 characters, 24% over the limit of 3000"
)
_SCENARIO_SIZE_WARNING = (
    "warning(level=2): doc.size: docs/scenarios/import.md: file of 3743 characters, 24% over the limit of 3000"
)


@pytest.mark.parametrize(
    ("kind_settings", "warning_lines", "exit_code"),
    [
        pytest.param("", [_BEHAVIOR_SIZE_WARNING, _SCENARIO_SIZE_WARNING], 1, id="not set"),
        pytest.param('off_for_paths = ["docs/scenarios/**"]', [_BEHAVIOR_SIZE_WARNING], 1, id="one folder"),
        pytest.param('off_for_paths = ["docs/scenarios/**", "docs/behavior/**"]', [], 0, id="both folders"),
        pytest.param(
            'off_for_paths = ["docs/scenarios"]',
            [_BEHAVIOR_SIZE_WARNING, _SCENARIO_SIZE_WARNING],
            1,
            id="folder without its files",
        ),
        pytest.param(
            'off_for_paths = ["scenarios/**"]',
            [_BEHAVIOR_SIZE_WARNING, _SCENARIO_SIZE_WARNING],
            1,
            id="not from the repo root",
        ),
        pytest.param(
            'off_for_paths = ["docs/Scenarios/**"]',
            [_BEHAVIOR_SIZE_WARNING, _SCENARIO_SIZE_WARNING],
            1,
            id="other letter case",
        ),
        pytest.param('level = 0\noff_for_paths = ["docs/scenarios/**"]', [], 0, id="one folder and level 0"),
    ],
)
def test_kind_is_off_only_for_files_its_globs_match_or_at_level_0(
    docs_tree: Path,
    capsys: pytest.CaptureFixture[str],
    kind_settings: str,
    warning_lines: list[str],
    exit_code: int,
):
    write_scenario_docs(docs_tree)
    big_body = "# Import\n\n" + "filler text\n" * 300  # 3600 characters, over the limit set below
    write_doc(docs_tree, "behavior/import.md", big_body)
    write_doc(docs_tree, "scenarios/import.md", big_body, status=None, related=["behavior/import.md"])
    write_config(docs_tree, f"[check.warnings.doc.size]\nlimit = 3000\n{kind_settings}\n")
    assert main(["--repo", str(docs_tree), "check", "--strict"]) == exit_code
    out, err = capsys.readouterr()
    assert out.splitlines() == warning_lines
    assert err == (f"{len(warning_lines)} warning(s)\n" if warning_lines else "")


@pytest.mark.parametrize(
    ("setting", "option", "exit_code"),
    [
        pytest.param("3", [], 0, id="setting above the level"),
        pytest.param("2", [], 1, id="setting at the level"),
        pytest.param("1", [], 1, id="setting below the level"),
        pytest.param("0", [], 0, id="setting 0"),
        pytest.param("3", ["--fail-on", "2"], 1, id="option at the level over a setting above it"),
        pytest.param("2", ["--fail-on", "0"], 0, id="option 0 over a setting at the level"),
        pytest.param(None, ["--fail-on", "2"], 1, id="option at the level without a setting"),
        pytest.param(None, ["--fail-on", "3"], 0, id="option above the level without a setting"),
        pytest.param("3", ["--strict"], 1, id="strict over a setting above the level"),
    ],
)
def test_warning_fails_check_only_at_or_above_fail_on_of_option_else_setting(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], setting: str | None, option: list[str], exit_code: int
):
    write_scenario_docs(docs_tree, status="implemented")
    fail_on_table = "" if setting is None else f"[check]\nfail_on = {setting}\n"
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(
        f"{fail_on_table}[check.warnings.front_matter.ignored_build_status]\nlevel = 2\n"
    )
    assert main(["--repo", str(docs_tree), "check", *option]) == exit_code
    # the same warning line and count whatever the fail-on
    assert capsys.readouterr() == (SCENARIO_IMPLEMENTED_WARNING + "\n", "1 warning(s)\n")


def test_check_with_invalid_fail_on_fails_on_settings_problem_alone(
    docs_tree: Path, capsys: pytest.CaptureFixture[str]
):
    write_scenario_docs(docs_tree, status="implemented")
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text("[check]\nfail_on = -1\n")
    assert main(["--repo", str(docs_tree), "check"]) == 1
    # the scenario doc's warning is missing: no doc is checked against invalid settings
    assert capsys.readouterr() == (
        "docspecsite.toml: check.fail_on: Input should be greater than or equal to 0\n",
        "1 problem(s)\n",
    )


@_SHOW_DOCSPECSITE_WARNINGS
@pytest.mark.parametrize(
    "command",
    [
        pytest.param(["list"], id="list"),
        pytest.param(["backlinks", "index.md"], id="backlinks"),
        pytest.param(["build", "--out", "<tmp>/site"], id="build"),
    ],
)
def test_other_commands_skip_check_table(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
):
    (git_repo / ProjectConfig.CONFIG_FILE).write_text("[check]\nfail_on = -1\n")
    arguments = [argument.replace("<tmp>", str(tmp_path)) for argument in command]
    assert main(["--repo", str(git_repo), *arguments]) == 0
    # the invalid fail-on would give a warning naming "check.fail_on": none means the command skipped the table
    assert "check" not in capsys.readouterr().err


def test_cli_check_no_hints(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_doc(docs_tree, "meta/a.md", "# A\n", status=["draft", "specified"])
    assert main(["--repo", str(docs_tree), "check"]) == 1
    assert '  hint: write "status: draft"' in capsys.readouterr().out
    file = write_doc(docs_tree, "import.md", "# Import\n\n## Import\n\n> **Not built yet.**\n", status="implemented")
    line = file.read_text(encoding="utf-8").splitlines().index("> **Not built yet.**") + 1
    assert main(["--repo", str(docs_tree), "check", "--no-hints"]) == 1
    out = capsys.readouterr().out
    assert "hint:" not in out
    assert _extract_doc_output(out, "docs/import.md") == (
        f'docs/import.md:{line}: status note "Not built yet." ("specified") '
        'in a doc with the single status "implemented"\n'
    )


def test_cli_check_prints_status_note_hints(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = "# Import\n\n## Import\n\n> **Not built yet.**\n"
    file = write_doc(docs_tree, "import.md", body, status="implemented")
    line = file.read_text(encoding="utf-8").splitlines().index("> **Not built yet.**") + 1
    assert main(["--repo", str(docs_tree), "check"]) == 1
    assert _extract_doc_output(capsys.readouterr().out, "docs/import.md") == (
        f'docs/import.md:{line}: status note "Not built yet." ("specified") '
        'in a doc with the single status "implemented"\n'
        '  hint: add "specified" to "status" so it reads "status: [implemented, specified]", '
        'or remove the status note from the section "## Import"\n'
    )
    write_doc(docs_tree, "import.md", body, status=["implemented", "specified", "changed"])
    assert main(["--repo", str(docs_tree), "check"]) == 1
    assert _extract_doc_output(capsys.readouterr().out, "docs/import.md") == (
        'docs/import.md:1: "changed" is in "status", but no section has a "Changed, not built yet." status note\n'
        '  hint: add a "> **Changed, not built yet.**" status note to a section, '
        'or remove "changed" from "status" so it reads "status: [implemented, specified]"\n'
    )


def test_cli_check_staged_is_usage_error(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(["--repo", str(docs_tree), "check", "--staged"])
    assert exc.value.code == 2
    assert "unrecognized arguments: --staged" in capsys.readouterr().err


def test_cli_list(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_doc(docs_tree, "meta/a.md", status="implemented", tags=["x"])
    assert main(["--repo", str(docs_tree), "list", "--status", "implemented", "--format", "json"]) == 0
    [item] = json.loads(capsys.readouterr().out)
    assert item["path"] == "meta/a.md"
    assert item["tags"] == ["x"]


def test_cli_list_status_list(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_doc(docs_tree, "meta/p.md", status=["implemented", "specified"])
    assert main(["--repo", str(docs_tree), "list", "--status", "specified", "--format", "json"]) == 0
    items = json.loads(capsys.readouterr().out)
    assert [i["status"] for i in items if i["path"] == "meta/p.md"] == [["implemented", "specified"]]


@pytest.mark.parametrize(
    ("text", "options", "expected"),
    [
        pytest.param("[code_components\n", [], "docspecsite list: docspecsite.toml: not valid TOML: ", id="not-toml"),
        pytest.param(
            "source_url = 3\n",
            [],
            "docspecsite list: docspecsite.toml: source_url: Input should be a valid string\n",
            id="invalid-setting",
        ),
        pytest.param(
            "source_url = 3\n",
            ["--layer", "behaviour", "--status", "implmented"],
            "docspecsite list: docspecsite.toml: source_url: Input should be a valid string\n",
            id="invalid-setting-before-unknown-filter-values",
        ),
    ],
)
def test_cli_list_stops_on_invalid_config(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], text: str, options: list[str], expected: str
):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text(text)
    assert main(["--repo", str(docs_tree), "list", *options]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith(expected)
    assert captured.out == ""


@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_list_stops_on_broken_rule_that_comes_with_unknown_setting(
    docs_tree: Path, capsys: pytest.CaptureFixture[str]
):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('foo = 1\nadr_prefix = "X"\nexternal_adr_prefixes = ["X"]\n')
    assert main(["--repo", str(docs_tree), "list"]) == 1
    captured = capsys.readouterr()
    assert captured.err == (
        "warning: docspecsite.toml: foo: unknown setting\n"
        "docspecsite list: docspecsite.toml: external_adr_prefixes[0]: must not equal adr_prefix\n"
    )
    assert captured.out == ""


def test_cli_backlinks_stops_on_invalid_config(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text("toc_min_headings = -1\n")
    assert main(["--repo", str(docs_tree), "backlinks", "docs/meta/index.md"]) == 1
    assert capsys.readouterr() == (
        "",
        "docspecsite backlinks: docspecsite.toml: toc_min_headings: Input should be greater than or equal to 0\n",
    )


@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_backlinks_warns_about_unknown_settings(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr-prefix = "APP"\n')
    assert main(["--repo", str(docs_tree), "backlinks", "docs/meta/index.md"]) == 0
    assert capsys.readouterr() == (
        "index.md\tbody\tindex\n",
        "warning: docspecsite.toml: adr-prefix: unknown setting\n",
    )


@pytest.mark.parametrize("command", [["list"], ["backlinks", "index.md"], ["backlinks", "nope.md"]])
def test_cli_list_and_backlinks_stop_on_undecodable_doc(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    (docs_tree / "docs/meta/latin.md").write_bytes(b"---\ntitle: Caf\xe9\n---\n")
    assert main(["--repo", str(docs_tree), *command]) == 1
    captured = capsys.readouterr()
    assert captured.err == (
        f"docspecsite {command[0]}: docs/meta/latin.md: not valid UTF-8 (invalid continuation byte at byte 14)\n"
    )
    assert captured.out == ""


def test_cli_backlinks_unknown_path_exit_2(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(docs_tree), "backlinks", "nope.md"]) == 2
    assert "not a doc: nope.md" in capsys.readouterr().err


def test_backlinks_of_template_exits_2(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_doc(docs_tree, "meta/templates/behavior-doc.md", "Template.\n")
    path = "docs/meta/templates/behavior-doc.md"
    assert main(["--repo", str(docs_tree), "backlinks", path]) == 2
    assert capsys.readouterr().err == f"not a doc: {path}\n"


def test_cli_backlinks(docs_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(docs_tree), "backlinks", "docs/meta/index.md"]) == 0
    assert capsys.readouterr().out == "index.md\tbody\tindex\n"


@pytest.mark.parametrize("command", [["list"], ["backlinks", "docs/roadmap.md"]])
def test_query_commands_do_not_see_listed_outside_file(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], command: list[str]
):
    write_config(docs_tree, '[check]\nfiles_outside_docs = ["CLAUDE.md"]\n')
    add_files(docs_tree, {"CLAUDE.md": b"[roadmap](docs/roadmap.md)\n"})
    exit_code = main(["--repo", str(docs_tree), *command])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "index.md" in captured.out
    assert "CLAUDE.md" not in captured.out + captured.err


def test_cli_build_unknown_ref_exit_2(git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(git_repo), "build", "--ref", "nope", "--out", str(tmp_path / "site")]) == 2
    assert capsys.readouterr().err.strip() == "docspecsite build: unknown ref: nope"


def test_cli_build_not_git_repo_exit_1(docs_tree: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--repo", str(docs_tree), "build", "--out", str(tmp_path / "site")]) == 1
    assert capsys.readouterr().err.startswith("docspecsite build: ")


def test_cli_build_unwritable_out_exit_1(git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "file").write_text("x", encoding="utf-8")
    assert main(["--repo", str(git_repo), "build", "--out", str(tmp_path / "file" / "site")]) == 1
    assert capsys.readouterr().err.splitlines()[-1].startswith("docspecsite build: ")


def test_cli_build_page_error_exit_1(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], renderer_name: SiteRendererName
):
    (git_repo / "docs/meta/bad.md").write_bytes(b"---\ntitle: \xff\n---\n")
    sha = make_commit(git_repo, "spec: add bad")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--renderer", renderer_name, "--out", str(site_dir)]) == 1
    captured = capsys.readouterr()
    assert f"error: docs/meta/bad.md@{sha[:12]}: NotUtf8Error: docs/meta/bad.md: not valid UTF-8" in captured.err
    page_count = count_site_pages(site_dir)
    assert re.fullmatch(
        rf"built {page_count} pages \(\d+ rendered, \d+ from cache, 1 failed\) → {re.escape(str(site_dir))}\n",
        captured.out,
    )
    assert (site_dir / "meta/index.html").is_file()
    assert not (site_dir / "meta/bad.html").exists()


def test_cli_build_strict_error(git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (git_repo / ProjectConfig.CONFIG_FILE).write_text('source_url = "https://github.com/o/r"\n', encoding="utf-8")
    (git_repo / "docs/meta/bad.md").write_bytes(b"---\ntitle: \xff\n---\n")
    sha = make_commit(git_repo, "spec: add bad")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--strict", "--out", str(site_dir)]) == 1
    captured = capsys.readouterr()
    assert (
        f"docspecsite build: docs/meta/bad.md@{sha[:12]}: NotUtf8Error: docs/meta/bad.md: not valid UTF-8"
        in captured.err
    )
    assert captured.out == ""
    assert not site_dir.exists()


def test_cli_build_strict_warning(git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_doc(git_repo, "meta/a.md", "See [gone](gone.md).\n")
    sha = make_commit(git_repo, "spec: add a")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--strict", "--out", str(site_dir)]) == 1
    err = capsys.readouterr().err
    assert err == f"docspecsite build: strict: docs/meta/a.md@{sha[:12]}: unresolvable link: gone.md\n"
    assert not site_dir.exists()


@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_build_summary_and_warnings(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], renderer_name: SiteRendererName
):
    write_doc(git_repo, "meta/a.md", "# a\n\nSee [gone](gone.md).\n")
    sha = make_commit(git_repo, "spec: add a")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--renderer", renderer_name, "--out", str(site_dir)]) == 0
    captured = capsys.readouterr()
    page_count = count_site_pages(site_dir)
    assert re.fullmatch(
        rf"built {page_count} pages \(\d+ rendered, \d+ from cache\) → {re.escape(str(site_dir))}\n", captured.out
    )
    assert f"warning: docs/meta/a.md@{sha[:12]}: unresolvable link: gone.md\n" in captured.err


def test_cli_build_shows_docspecsite_warnings_in_own_format(
    git_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def warn_and_return(*args: object, **kwargs: object) -> BuildResult:
        warnings.warn(DocspecsiteWarning("%s: unresolvable link: gone.md", "docs/a.md"), stacklevel=1)
        warnings.warn(InternalErrorWarning("%s: internal error: KeyError: 'x'", "docs/b.md"), stacklevel=1)
        warnings.warn("from a library", UserWarning, stacklevel=1)
        return BuildResult(page_count=0, counts=(), errors=(), failed_count=0)

    monkeypatch.setattr("docspecsite.cli.run_build", warn_and_return)
    with pytest.warns(UserWarning, match="from a library"):
        assert main(["--repo", str(git_repo), "build", "--out", str(tmp_path / "site")]) == 0
    assert capsys.readouterr().err == (
        "warning: docs/a.md: unresolvable link: gone.md\nwarning: docs/b.md: internal error: KeyError: 'x'\n"
    )


def test_cli_build_pythonwarnings_error_shows_internal_error_traceback(git_repo: Path, tmp_path: Path) -> None:
    script = (
        "import sys\n"
        "from docspecsite import internal_renderer\n"
        "from docspecsite.cli import main\n"
        "def build_broken_page(*args, **kwargs):\n"
        "    raise RuntimeError('injected bug')\n"
        "internal_renderer.InternalSite.build_doc_page = build_broken_page\n"
        "sys.exit(main(sys.argv[1:]))\n"
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            "--repo",
            str(git_repo),
            "build",
            "--renderer",
            "internal",
            "--out",
            str(tmp_path / "site"),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONWARNINGS": "error::RuntimeWarning:docspecsite.build"},
        check=False,
    )
    assert completed.returncode != 0
    assert "Invalid -W option" not in completed.stderr
    assert "in build_broken_page\n" in completed.stderr
    assert "RuntimeError: injected bug\n" in completed.stderr
    assert "docspecsite.errors.InternalErrorWarning: docs/" in completed.stderr
    assert not (tmp_path / "site").exists()


def test_build_without_site_packages_names_what_to_install_and_keeps_earlier_site(
    git_repo: Path, tmp_path: Path, module_names_outside_plain_install: list[str], renderer_name: SiteRendererName
):
    # Without source_url a build warns about the code part, so a build that goes on too long prints a second line.
    write_config(git_repo, 'code_dirs = ["src"]\n')
    add_files(git_repo, {"src/pkg/__init__.py": b'"""Package."""\n'})
    make_commit(git_repo, "add code")
    site_dir = tmp_path / "site"
    build_command = ["build", "--renderer", renderer_name, "--out", str(site_dir)]
    earlier_build = _run_without_modules([], git_repo, *build_command)
    assert earlier_build.returncode == 0, earlier_build.stderr
    earlier_files = {path: path.read_bytes() for path in site_dir.rglob("*") if path.is_file()}
    write_doc(git_repo, "meta/added.md", "Added.\n")
    make_commit(git_repo, "spec: add a doc")

    build_without_packages = _run_without_modules(module_names_outside_plain_install, git_repo, *build_command)

    assert build_without_packages.returncode == 1
    assert build_without_packages.stdout == ""
    error_line_match = re.fullmatch(
        r"docspecsite build: the packages that draw the site are not installed \(no module named ([\w.]+)\)\. "
        r"Install docspecsite\[site\] or use the Docker image\n",
        build_without_packages.stderr,
    )
    assert error_line_match is not None, build_without_packages.stderr
    assert error_line_match[1].partition(".")[0] in module_names_outside_plain_install
    assert {path: path.read_bytes() for path in site_dir.rglob("*") if path.is_file()} == earlier_files


@pytest.mark.parametrize(
    ("config_text", "part", "error"),
    [
        pytest.param('code_dirs = ["src"]\n', "docs", "no docs/ in {repo} at HEAD", id="no-docs-dir"),
        pytest.param("", "code", "the code part needs code_dirs in docspecsite.toml", id="no-code-dirs"),
    ],
)
def test_build_with_nothing_to_build_is_refused_before_site_packages_are_needed(
    code_only_repo: Path,
    tmp_path: Path,
    module_names_outside_plain_install: list[str],
    config_text: str,
    part: str,
    error: str,
):
    write_config(code_only_repo, config_text)
    build = _run_without_modules(
        module_names_outside_plain_install, code_only_repo, "build", "--parts", part, "--out", str(tmp_path / "site")
    )
    assert build.returncode == 1
    assert build.stderr == f"docspecsite build: {error.format(repo=code_only_repo)}\n"


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(["check"], id="check"),
        pytest.param(["check", "--optional-checks", "code"], id="check-code"),
        pytest.param(["list"], id="list"),
        pytest.param(["backlinks", "docs/meta/index.md"], id="backlinks"),
    ],
)
def test_commands_except_build_give_same_output_without_site_packages(
    code_tree: Path, module_names_outside_plain_install: list[str], command: list[str]
):
    # Without blocked modules the two runs below would be the same run, and agree whatever the commands import.
    assert {"sphinx", "docutils", "jinja2"} <= set(module_names_outside_plain_install)
    # A problem in a doc and one in a docstring, so that `check` has output to compare with and without the option.
    write_doc(code_tree, "meta/a.md", "See [gone](gone.md).\n")
    write_roles_module(code_tree, 'def f() -> None:\n    """Go.\n\n    See :func:`.nope`.\n    """\n')
    full_install_run = _run_without_modules([], code_tree, *command)
    plain_install_run = _run_without_modules(module_names_outside_plain_install, code_tree, *command)
    assert full_install_run.stdout, full_install_run.stderr
    assert (plain_install_run.returncode, plain_install_run.stdout, plain_install_run.stderr) == (
        full_install_run.returncode,
        full_install_run.stdout,
        full_install_run.stderr,
    )


def test_cli_build_value_error_inside_build_is_not_build_error(
    git_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def raise_value_error(*args: object, **kwargs: object) -> BuildResult:
        raise ValueError("a bug")

    monkeypatch.setattr("docspecsite.cli.run_build", raise_value_error)
    with pytest.raises(ValueError, match="a bug"):
        main(["--repo", str(git_repo), "build", "--out", str(tmp_path / "site")])


def test_cli_check_optional_checks_code(code_tree: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_roles_module(code_tree, 'def f() -> None:\n    """Go.\n\n    See :func:`.nope`.\n    """\n')
    assert main(["--repo", str(code_tree), "check"]) == 0
    assert main(["--repo", str(code_tree), "check", "--optional-checks", "code"]) == 1
    assert 'unknown code element: ":func:`.nope`"' in capsys.readouterr().out


@pytest.mark.parametrize(
    ("config_text", "options"),
    [
        pytest.param("[layers.lab]\n", ["--layer", "lab"], id="layer"),
        pytest.param(
            '[layers.lab]\nstatuses = ["planned", "running"]\n', ["--status", "running"], id="status-of-layer"
        ),
        pytest.param(
            '[doc_kinds.trial]\nmatch = ["**/trial-*.md"]\nstatuses = ["planned", "running"]\n',
            ["--status", "running"],
            id="status-of-doc-kind",
        ),
    ],
)
def test_cli_list_takes_layer_and_statuses_of_project(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], config_text: str, options: list[str]
):
    write_config(docs_tree, config_text)
    code = main(["--repo", str(docs_tree), "list", *options])
    assert code == 0
    assert capsys.readouterr() == ("", "")


def test_cli_list_finds_doc_by_custom_status(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    write_config(docs_tree, '[layers.experiments]\nstatuses = ["planned", "running"]\nbuild_tracked = false\n')
    write_doc(docs_tree, "experiments/cache-warmup.md", status="running")
    write_doc(docs_tree, "experiments/cold-start.md", status="planned")
    code = main(["--repo", str(docs_tree), "list", "--status", "running"])
    assert code == 0
    assert capsys.readouterr() == (
        "experiments/cache-warmup.md\trunning\tcache-warmup\tTest doc experiments/cache-warmup.md.\n",
        "",
    )


def test_cli_list_takes_any_tag(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    code = main(["--repo", str(docs_tree), "list", "--tag", "no-such-tag"])
    assert code == 0
    assert capsys.readouterr() == ("", "")


def test_cli_check_has_no_code_flag(docs_tree: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--repo", str(docs_tree), "check", "--code"])
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "path", [pytest.param("example-prject", id="nothing-there"), pytest.param("README.md", id="file")]
)
@pytest.mark.parametrize(
    "command", [["check"], ["list"], ["backlinks", "index.md"], ["build", "--out", "site"]], ids=lambda c: c[0]
)
def test_cli_non_directory_repo_is_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str], path: str
):
    (tmp_path / "README.md").write_text("A file.\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["--repo", str(tmp_path / path), *command])
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("usage: docspecsite ")
    assert err.endswith(f"docspecsite: error: argument --repo: not a directory: {tmp_path / path}\n")


@pytest.mark.parametrize(
    "command", [["check"], ["list"], ["backlinks", "index.md"], ["build", "--out", "site"]], ids=lambda c: c[0]
)
def test_cli_empty_repo_is_usage_error(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: list[str]
):
    monkeypatch.chdir(git_repo)
    with pytest.raises(SystemExit) as exc:
        main(["--repo", "", *command])
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("usage: docspecsite ")
    assert err.endswith('docspecsite: error: argument --repo: not a directory: "" (an empty path)\n')


def test_cli_repo_error_shows_bytes_of_non_utf8_name(tmp_path: Path):
    _, stderr, code = _run_with_strict_utf8_output(tmp_path / os.fsdecode(b"caf\xe9"), "list")
    assert code == 2
    assert stderr.endswith(f"error: argument --repo: not a directory: {tmp_path}/caf\\xe9\n")


@pytest.mark.parametrize(
    "command", [["check"], ["list"], ["backlinks", "index.md"], ["build", "--out", "site"]], ids=lambda c: c[0]
)
def test_cli_stops_at_subdirectory_of_git_repo(git_repo: Path, capsys: pytest.CaptureFixture[str], command: list[str]):
    subdirectory = git_repo / "docs"
    assert main(["--repo", str(subdirectory), *command]) == 1
    assert capsys.readouterr().err == (
        f"docspecsite: {subdirectory} is inside a git repository but not at its top level: "
        f"run docspecsite from {git_repo}\n"
    )


def test_cli_subdirectory_error_shows_bytes_of_non_utf8_names(tmp_path: Path):
    repo = tmp_path / os.fsdecode(b"caf\xe9")
    subdirectory = repo / os.fsdecode(b"th\xe9")
    subdirectory.mkdir(parents=True)
    init_git_repo(repo)
    _, stderr, code = _run_with_strict_utf8_output(subdirectory, "list")
    assert code == 1
    assert stderr == (
        f"docspecsite: {tmp_path}/caf\\xe9/th\\xe9 is inside a git repository but not at its top level: "
        f"run docspecsite from {tmp_path}/caf\\xe9\n"
    )


def test_cli_stops_in_subdirectory_of_git_repo_by_default(
    git_repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.chdir(git_repo / "docs")
    assert main(["check"]) == 1
    assert capsys.readouterr().err == (
        f"docspecsite: {git_repo / 'docs'} is inside a git repository but not at its top level: "
        f"run docspecsite from {git_repo}\n"
    )


@pytest.mark.parametrize("command", [["check"], ["list"], ["backlinks", "index.md"]], ids=lambda c: c[0])
@pytest.mark.parametrize(
    "files",
    [
        pytest.param({}, id="nothing-there"),
        pytest.param({"documentation/index.md": b"# Docs\n", "docs": "documentation"}, id="symlink-to-directory"),
    ],
)
def test_cli_stops_without_docs_before_reading_settings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    files: dict[str, bytes | str],
):
    init_git_repo(tmp_path)
    add_files(tmp_path, files)
    write_config(tmp_path, "not TOML")
    monkeypatch.chdir(tmp_path)
    code = main(command)
    assert code == 1
    assert capsys.readouterr() == ("", f"docspecsite: no docs/ in {tmp_path}\n")


def test_cli_list_without_git(
    docs_tree: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(docs_tree / "no-bin"))
    assert main(["--repo", str(docs_tree), "list", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("command", [["check"], ["list"], ["backlinks", "index.md"]], ids=lambda c: c[0])
def test_cli_runs_when_git_cannot_tell_top_level(
    docs_tree: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    def refuse(_git: Git, *args: str, stdin: bytes | None = None) -> bytes:
        raise GitError("git %s failed: %s", args[0], "fatal: detected dubious ownership in repository")

    monkeypatch.setattr(Git, "run", refuse)
    assert main(["--repo", str(docs_tree), *command]) == 0
    assert capsys.readouterr().err == ""


def _start_feature_branch(root: Path) -> list[str]:
    """Add ``docs/guides/setup.md`` on ``main``, then check out ``feat/x`` with two commits that change it.

    Returns:
        The full SHA hashes of the two commits of ``feat/x``.
    """
    write_doc(root, "guides/setup.md", "# Setup\n")
    make_commit(root, "spec: add setup", "2026-11-02T12:00:00+00:00")
    run_git(root, "checkout", "-q", "-b", "feat/x")
    shas: list[str] = []
    for day, text in ((3, "# Setup\n\nFirst change.\n"), (4, "# Setup\n\nSecond change.\n")):
        write_doc(root, "guides/setup.md", text)
        shas.append(make_commit(root, "spec: change setup", f"2026-11-0{day}T12:00:00+00:00"))
    return shas


def _list_worktree_pages(site_dir: Path) -> list[str]:
    return sorted(file.relative_to(site_dir).as_posix() for file in site_dir.rglob("v/worktree.html"))


def test_cli_build_defaults_to_head(git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName):
    shas = _start_feature_branch(git_repo)
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--renderer", renderer_name, "--out", str(site_dir)]) == 0
    page = (site_dir / "guides/setup.html").read_text(encoding="utf-8")
    for sha in shas:
        assert sha[:12] in page


def test_cli_build_worktree_without_changes_has_no_working_copy(
    git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName
):
    shas = _start_feature_branch(git_repo)
    site_dir = tmp_path / "site"
    assert (
        main(
            [
                "--repo",
                str(git_repo),
                "build",
                "--renderer",
                renderer_name,
                "--include-worktree",
                "--out",
                str(site_dir),
            ]
        )
        == 0
    )
    page = (site_dir / "guides/setup.html").read_text(encoding="utf-8")
    for sha in shas:
        assert sha[:12] in page
    assert _list_worktree_pages(site_dir) == []


def test_cli_build_worktree_shows_only_uncommitted_changes(
    git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName
):
    _start_feature_branch(git_repo)
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nSetup, not committed.\n")
    site_dir = tmp_path / "site"
    assert (
        main(
            [
                "--repo",
                str(git_repo),
                "build",
                "--renderer",
                renderer_name,
                "--include-worktree",
                "--out",
                str(site_dir),
            ]
        )
        == 0
    )
    assert _list_worktree_pages(site_dir) == ["guides/setup/v/worktree.html"]
    assert "Setup, not committed." in (site_dir / "guides/setup/v/worktree.html").read_text(encoding="utf-8")


def test_cli_build_detached_head(git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName):
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nSetup, checked out.\n")
    make_commit(git_repo, "spec: add setup", "2026-11-02T12:00:00+00:00")
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nSetup, later.\n")
    make_commit(git_repo, "spec: change setup", "2026-11-03T12:00:00+00:00")
    run_git(git_repo, "checkout", "-q", "--detach", "HEAD~1")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--renderer", renderer_name, "--out", str(site_dir)]) == 0
    page = (site_dir / "guides/setup.html").read_text(encoding="utf-8")
    assert "Setup, checked out." in page
    assert "Setup, later." not in page


def test_cli_build_no_commits_unknown_ref(docs_tree: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_git(docs_tree, "init", "-q", "-b", "main")
    assert main(["--repo", str(docs_tree), "build", "--out", str(tmp_path / "site")]) == 2
    assert capsys.readouterr().err == "docspecsite build: unknown ref: HEAD\n"


@pytest.mark.parametrize(
    ("options", "ref"),
    [
        pytest.param([], "HEAD", id="default"),
        pytest.param(["--ref", "main"], "main", id="ref"),
        pytest.param(["--include-worktree"], "HEAD", id="worktree"),
        pytest.param(["--parts", "docs"], "HEAD", id="docs-part"),
    ],
)
def test_cli_build_stops_without_docs(
    code_only_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], options: list[str], ref: str
):
    site_dir = tmp_path / "site"
    code = main(["--repo", str(code_only_repo), "build", *options, "--out", str(site_dir)])
    assert code == 1
    assert capsys.readouterr() == ("", f"docspecsite build: no docs/ in {code_only_repo} at {ref}\n")
    assert not site_dir.exists()
    assert not (code_only_repo / SiteBuilder.CACHE_DIR).exists()


def test_cli_build_stops_when_only_working_tree_has_docs(
    code_only_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    write_doc(code_only_repo, "index.md", "# Docs\n")
    code = main(["--repo", str(code_only_repo), "build", "--out", str(tmp_path / "site")])
    assert code == 1
    assert capsys.readouterr().err == f"docspecsite build: no docs/ in {code_only_repo} at HEAD\n"


def test_cli_build_include_worktree_finds_uncommitted_docs(code_only_repo: Path, tmp_path: Path):
    write_doc(code_only_repo, "index.md", "# Docs\n")
    site_dir = tmp_path / "site"
    code = main(["--repo", str(code_only_repo), "build", "--include-worktree", "--out", str(site_dir)])
    assert code == 0
    assert (site_dir / "index.html").is_file()


def test_cli_build_ref_finds_docs_missing_from_head(code_only_repo: Path, tmp_path: Path):
    run_git(code_only_repo, "checkout", "-q", "-b", "with-docs")
    write_doc(code_only_repo, "index.md", "# Docs\n")
    make_commit(code_only_repo, "spec: add docs", "2026-11-02T12:00:00+00:00")
    run_git(code_only_repo, "checkout", "-q", "main")
    site_dir = tmp_path / "site"
    code = main(["--repo", str(code_only_repo), "build", "--ref", "with-docs", "--out", str(site_dir)])
    assert code == 0
    assert (site_dir / "index.html").is_file()


@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_build_code_only_needs_no_docs(code_only_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    site_dir = tmp_path / "site"
    code = main(["--repo", str(code_only_repo), "build", "--parts", "code", "--out", str(site_dir)])
    assert code == 0
    assert capsys.readouterr().err == (
        "warning: no code reference entry page docs/reference/code/index.md: the code-only site has no root page\n"
    )
    # the page of src/pkg, the one package of code_only_repo
    assert (site_dir / "reference/code/pkg/index.html").is_file()


def _find_drawing_renderer(site_dir: Path) -> str:
    """Return which renderer drew a built site, by the static files only it writes."""
    found = {name for name, static in (("internal", "assets"), ("sphinx", "_static")) if (site_dir / static).is_dir()}
    assert len(found) == 1, found
    return found.pop()


@pytest.mark.parametrize(
    ("config_text", "option", "expected"),
    [
        pytest.param("", [], "sphinx", id="no-site-section"),
        pytest.param('[site]\nrenderer = "internal"\n', [], "internal", id="setting"),
        pytest.param('[site]\nrenderer = "internal"\n', ["--renderer", "sphinx"], "sphinx", id="option-wins"),
    ],
)
def test_cli_build_renderer_setting_and_option(
    git_repo: Path, tmp_path: Path, config_text: str, option: list[str], expected: str
) -> None:
    (git_repo / ProjectConfig.CONFIG_FILE).write_text(config_text, encoding="utf-8")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", *option, "--out", str(site_dir)]) == 0
    assert _find_drawing_renderer(site_dir) == expected


def test_cli_build_unknown_renderer_option_is_usage_error(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    site_dir = tmp_path / "site"
    with pytest.raises(SystemExit) as exc:
        main(["--repo", str(git_repo), "build", "--renderer", "mkdocs", "--out", str(site_dir)])
    assert exc.value.code == 2
    assert "argument --renderer: invalid choice: 'mkdocs'" in capsys.readouterr().err
    assert not site_dir.exists()


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param(
            '[site]\nrenderer = "mkdocs"\n', "site.renderer: Input should be 'sphinx' or 'internal'", id="renderer"
        ),
        pytest.param(
            '[code_reference]\ninherited_members = "all"\n',
            "code_reference.inherited_members: Input should be 'none' or 'project'",
            id="inherited-members",
        ),
    ],
)
def test_cli_build_stops_on_wrong_section_setting(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str, problem: str
):
    (git_repo / ProjectConfig.CONFIG_FILE).write_text(text, encoding="utf-8")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--out", str(site_dir)]) == 1
    assert capsys.readouterr().err == f"docspecsite build: docspecsite.toml: {problem}\n"
    assert not site_dir.exists()


@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_build_warns_about_unknown_code_reference_setting_and_goes_on(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    (git_repo / ProjectConfig.CONFIG_FILE).write_text("[code_reference]\nprivate_members = true\n", encoding="utf-8")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--out", str(site_dir)]) == 0
    assert "warning: docspecsite.toml: code_reference.private_members: unknown setting\n" in capsys.readouterr().err
    assert (site_dir / "index.html").is_file()


def test_build_help_include_worktree_text(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["build", "--help"])
    help_text = " ".join(capsys.readouterr().out.split())
    assert "read the code and the files under docs/ from the working tree" in help_text
    assert "(default: HEAD, the one checked out)" in help_text


@_SHOW_DOCSPECSITE_WARNINGS
def test_non_utf8_doc_and_file_left_out_with_warning(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (git_repo / os.fsdecode(b"docs/meta/caf\xe9.png")).write_bytes(b"png")
    (git_repo / os.fsdecode(b"docs/meta/caf\xe9.md")).write_text("# Caf\n", encoding="utf-8")
    make_commit(git_repo, "add names that are not UTF-8", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--out", str(site_dir)]) == 0
    err = capsys.readouterr().err
    message = "name is not valid UTF-8, which breaks links to the rendered page; left out"
    assert f"warning: docs/meta/caf\\xe9.png: {message}\n" in err
    assert f"warning: docs/meta/caf\\xe9.md: {message}\n" in err
    assert not [file for file in (site_dir / "meta").rglob("*") if file.name.startswith("caf")]


def test_cli_build_code_only_gives_no_docs_warnings(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (git_repo / ProjectConfig.CONFIG_FILE).write_text(
        'source_url = "https://github.com/o/r"\ncode_dirs = ["src"]\n', encoding="utf-8"
    )
    (git_repo / "src/pkg").mkdir(parents=True)
    (git_repo / "src/pkg/__init__.py").write_text('"""Package."""\n', encoding="utf-8")
    write_doc(git_repo, "reference/code/index.md", "Code.\n")
    (git_repo / "docs/guides").mkdir()
    (git_repo / "docs/guides/flow.png").symlink_to("/srv/img/flow.png")
    (git_repo / os.fsdecode(b"docs/meta/caf\xe9.md")).write_text("# Caf\n", encoding="utf-8")
    make_commit(git_repo, "add code and odd docs files", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    assert main(["--repo", str(git_repo), "build", "--parts", "code", "--strict", "--out", str(site_dir)]) == 0
    err = capsys.readouterr().err
    assert "left out" not in err
    assert not (site_dir / "guides").exists()


def _start_cli(repo: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.Popen[bytes]:
    """Start the command line on a repo in a child process, with its stdout and stderr as byte pipes."""
    return subprocess.Popen(
        [sys.executable, "-m", "docspecsite.cli", "--repo", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )


def _run_into_closed_pipe(repo: Path, *args: str) -> tuple[bytes, str, int]:
    """Run a command whose reader takes one line and closes the pipe; return that line, stderr and the exit code."""
    process = _start_cli(repo, *args)
    assert process.stdout is not None
    assert process.stderr is not None
    first_line = process.stdout.readline()
    process.stdout.close()
    stderr = process.stderr.read().decode()
    process.stderr.close()
    return first_line, stderr, process.wait(timeout=_SUBPROCESS_TIMEOUT_S)


def _run_with_strict_utf8_output(repo: Path, *args: str) -> tuple[str, str, int]:
    """Run a command whose stdout and stderr refuse text that is not valid UTF-8; return them and the exit code."""
    process = _start_cli(repo, *args, env=_STRICT_UTF8_ENV)
    stdout, stderr = process.communicate(timeout=_SUBPROCESS_TIMEOUT_S)
    return stdout.decode(), stderr.decode(), process.returncode


@pytest.fixture
def big_docs_tree(docs_tree: Path) -> Path:
    """A docs tree whose listing and backlinks of ``guides/setup.md`` exceed the pipe buffer."""
    write_doc(docs_tree, "guides/setup.md", "Setup.\n")
    for number in range(1000):
        write_doc(
            docs_tree,
            f"guides/many/doc-{number:04}.md",
            "See [setup](../setup.md).\n",
            title="A long title " * 20,
            summary="A long summary. " * 20,
        )
    return docs_tree


@pytest.mark.parametrize("fmt", ["text", "json"])
@pytest.mark.parametrize("command", [["list"], ["backlinks", "docs/guides/setup.md"]])
def test_cli_output_into_pipe_that_closes_early(big_docs_tree: Path, command: list[str], fmt: str) -> None:
    first_line, stderr, code = _run_into_closed_pipe(big_docs_tree, *command, "--format", fmt)
    assert first_line
    assert "Traceback" not in stderr
    assert "BrokenPipeError" not in stderr
    assert code == 0


def _add_non_utf8_doc(docs_tree: Path, text: bytes) -> None:
    """Write the doc ``docs/guides/café.md`` with its name in Latin-1, so not valid UTF-8."""
    (docs_tree / "docs" / "guides").mkdir(exist_ok=True)
    (docs_tree / "docs" / "guides" / os.fsdecode(b"caf\xe9.md")).write_bytes(text)


@pytest.mark.parametrize("fmt", ["text", "json"])
@pytest.mark.parametrize("command", [["list"], ["backlinks", "index.md"]], ids=lambda c: c[0])
def test_cli_shows_bytes_of_non_utf8_names(docs_tree: Path, command: list[str], fmt: str) -> None:
    index_text = (docs_tree / "docs" / "index.md").read_bytes()
    _add_non_utf8_doc(docs_tree, index_text + b"\nSee [the index](../index.md).\n")
    stdout, stderr, code = _run_with_strict_utf8_output(docs_tree, *command, "--format", fmt)
    assert code == 0, stderr
    assert "Traceback" not in stderr
    expected = "guides/caf\\xe9.md" if fmt == "text" else "guides/caf\\\\xe9.md"
    assert expected in stdout


def test_cli_backlinks_shows_bytes_of_non_utf8_argument(docs_tree: Path) -> None:
    _, stderr, code = _run_with_strict_utf8_output(docs_tree, "backlinks", os.fsdecode(b"docs/caf\xe9.md"))
    assert code == 2
    assert stderr == "not a doc: docs/caf\\xe9.md\n"


@pytest.mark.parametrize("command", [["list"], ["backlinks", "index.md"]], ids=lambda c: c[0])
def test_cli_read_error_shows_bytes_of_non_utf8_name(docs_tree: Path, command: list[str]) -> None:
    _add_non_utf8_doc(docs_tree, b"caf\xe9\n")
    _, stderr, code = _run_with_strict_utf8_output(docs_tree, *command)
    assert code == 1
    assert stderr.startswith(f"docspecsite {command[0]}: docs/guides/caf\\xe9.md: "), stderr


def test_cli_check_shows_bytes_of_non_utf8_name(docs_tree: Path):
    _add_non_utf8_doc(docs_tree, b"Text.\n")
    stdout, stderr, code = _run_with_strict_utf8_output(docs_tree, "check", "--no-hints")
    assert code == 1
    assert "Traceback" not in stderr
    assert "docs/guides/caf\\xe9.md: name is not valid UTF-8, which breaks links to the rendered page\n" in stdout


def _run_with_reader_gone(repo: Path, *args: str) -> tuple[str, int]:
    """Run a command whose stdout reader closed the pipe before the command wrote; return stderr and the exit code."""
    process = _start_cli(repo, *args)
    assert process.stdout is not None
    assert process.stderr is not None
    process.stdout.close()
    stderr = process.stderr.read().decode()
    process.stderr.close()
    return stderr, process.wait(timeout=_SUBPROCESS_TIMEOUT_S)


def test_cli_small_output_into_closed_pipe_gives_no_flush_error(docs_tree: Path) -> None:
    stderr, code = _run_with_reader_gone(docs_tree, "list")
    assert stderr == ""
    assert code == 0


def test_cli_check_problems_into_closed_pipe_keep_exit_code_1(docs_tree: Path) -> None:
    write_doc(docs_tree, "guides/broken.md", title=None)
    stderr, code = _run_with_reader_gone(docs_tree, "check")
    assert "Traceback" not in stderr
    assert "BrokenPipeError" not in stderr
    assert code == 1


def test_cli_build_summary_into_closed_pipe(git_repo: Path, tmp_path: Path) -> None:
    stderr, code = _run_with_reader_gone(git_repo, "build", "--out", str(tmp_path / "site"))
    assert "Traceback" not in stderr
    assert "BrokenPipeError" not in stderr
    assert code == 0
    assert (tmp_path / "site" / "index.html").is_file()


# ---- Main cases ----


@pytest.mark.main_case
def test_cli_list_orders_adrs_by_configured_prefixes(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr_prefix = "APP"\nexternal_adr_prefixes = ["PYRF"]\n')
    for name in ("APP-0001-a.md", "PYRF-0001-b.md"):
        write_doc(docs_tree, f"architecture/decisions/{name}", date="2026-11-18")
    assert main(["--repo", str(docs_tree), "list", "--format", "json"]) == 0
    adr_paths = [item["path"] for item in json.loads(capsys.readouterr().out) if "/decisions/" in item["path"]]
    assert adr_paths[:2] == ["architecture/decisions/PYRF-0001-b.md", "architecture/decisions/APP-0001-a.md"]


# ---- Side cases ----


@pytest.mark.side_case
@_SHOW_DOCSPECSITE_WARNINGS
def test_cli_list_warns_about_unknown_settings(docs_tree: Path, capsys: pytest.CaptureFixture[str]):
    (docs_tree / ProjectConfig.CONFIG_FILE).write_text('adr-prefix = "APP"\nexternal_adr_prefixes = ["PYRF"]\n')
    for name in ("APP-0001-a.md", "PYRF-0001-b.md"):
        write_doc(docs_tree, f"architecture/decisions/{name}", date="2026-11-18")
    assert main(["--repo", str(docs_tree), "list", "--format", "json"]) == 0
    captured = capsys.readouterr()
    assert captured.err == "warning: docspecsite.toml: adr-prefix: unknown setting\n"
    adr_paths = [item["path"] for item in json.loads(captured.out) if "/decisions/" in item["path"]]
    assert adr_paths[:2] == ["architecture/decisions/PYRF-0001-b.md", "architecture/decisions/APP-0001-a.md"]


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("command", "message"),
    [
        pytest.param(
            ["check", "--optional-checks", "web"],
            "unknown optional check: 'web' (available: code)",
            id="unknown-check",
        ),
        pytest.param(["check", "--optional-checks", ""], "no optional checks given (available: code)", id="no-checks"),
        pytest.param(["build", "--parts", "web"], "unknown part: 'web' (available: docs, code)", id="unknown-part"),
        pytest.param(["build", "--parts", ""], "no parts given (available: docs, code)", id="no-parts"),
        pytest.param(
            ["list", "--status", "implmented"],
            "invalid choice: 'implmented' (choose from 'draft', 'parked-draft', 'proposed', 'specified', "
            "'changed', 'implemented', 'deprecated', 'rejected', 'superseded', 'redirect')",
            id="unknown-status",
        ),
        pytest.param(
            ["list", "--layer", "behaviour"],
            "invalid choice: 'behaviour' (choose from 'root', 'meta', 'behavior', 'scenarios', 'architecture', "
            "'ui', 'guides', 'agents', 'reference')",
            id="unknown-layer",
        ),
    ],
)
def test_cli_bad_option_value_is_usage_error(
    git_repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    message: str,
):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["--repo", str(git_repo), *command])
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(f"usage: docspecsite {command[0]} ")
    assert err.endswith(f"docspecsite {command[0]}: error: argument {command[1]}: {message}\n")
    assert not (tmp_path / "site").exists()
