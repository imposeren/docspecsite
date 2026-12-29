import os
from pathlib import Path

import pytest
from conftest import write_config

from docspecsite.config import CheckProjectConfigFile, ConfigError, ProjectConfig
from docspecsite.errors import DocspecsiteWarning
from docspecsite.warning_kinds import CheckSettings, WarningKindName

_TRIMMED_TEXT_PROBLEM = "status_notes.specified: must be non-empty text without spaces at its ends"


def test_template_settings_load_without_problems(tmp_path: Path):
    write_config(
        tmp_path,
        'adr_prefix = "SMP"\nexternal_adr_prefixes = ["BASE"]\n'
        'source_url = "https://github.com/example/sample"\n\n[check]\nfail_on = 3\n',
    )
    config = CheckProjectConfigFile.from_root(tmp_path)
    assert (config.adr_prefix, config.external_adr_prefixes, config.check.fail_on) == ("SMP", ["BASE"], 3)


def test_status_notes_replace_defaults_they_set(tmp_path: Path):
    write_config(tmp_path, '[status_notes]\nspecified = "Ще не зроблено."\n')
    assert ProjectConfig.load(tmp_path).status_notes.statuses_by_label == {
        "Ще не зроблено.": "specified",
        "Changed, not built yet.": "changed",
        "Built.": "implemented",
    }


@pytest.mark.parametrize(
    ("table_text", "problem"),
    [
        ('specified = ""', _TRIMMED_TEXT_PROBLEM),
        ('specified = " Not built."', _TRIMMED_TEXT_PROBLEM),
        ('changed = "Built."', 'status_notes.implemented: gives "changed" and "implemented" the same text: "Built."'),
    ],
)
def test_status_note_texts_must_be_distinct_and_trimmed(tmp_path: Path, table_text: str, problem: str):
    write_config(tmp_path, f"[status_notes]\n{table_text}\n")
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert raised.value.problems == (problem,)


def test_adr_prefixes():
    assert ProjectConfig(adr_prefix="APP", external_adr_prefixes=["BASE", "PYRF"]).adr_prefixes == (
        "BASE",
        "PYRF",
        "APP",
    )
    assert ProjectConfig().adr_prefixes == ()
    assert ProjectConfig(adr_prefix="DSS").adr_prefixes == ("DSS",)
    assert ProjectConfig(external_adr_prefixes=["BASE"]).adr_prefixes == ("BASE",)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (
            'adr_prefix = "APP"\nexternal_adr_prefixes = ["BASE", "APP"]\n',
            "external_adr_prefixes[1]: must not equal adr_prefix",
        ),
        ('external_adr_prefixes = ["BASE", "PYRF", "BASE"]\n', "external_adr_prefixes[2]: repeats an earlier entry"),
    ],
)
def test_external_adr_prefixes_must_not_repeat_prefix(tmp_path: Path, text: str, problem: str):
    write_config(tmp_path, text)
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert raised.value.problems == (problem,)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param('adr-prefix = "DSS"\n', "adr-prefix: unknown setting", id="hyphen-form"),
        pytest.param(
            '[check.warnings."text.line_length"]\nlevel = 1\n',
            'check.warnings."text.line_length": unknown setting',
            id="a-quoted-key-holding-a-dot-is-named-with-its-quotes",
        ),
    ],
)
def test_unknown_setting_is_reported(tmp_path: Path, text: str, problem: str):
    write_config(tmp_path, text)
    with pytest.raises(ConfigError) as raised:
        CheckProjectConfigFile.from_root(tmp_path)
    assert raised.value.problems == (problem,)


def test_unknown_site_setting_is_reported_with_its_section(tmp_path: Path):
    write_config(tmp_path, '[site]\ntheme = "furo"\nrenderer = "sphinx"\n')
    with pytest.raises(ConfigError) as raised:
        CheckProjectConfigFile.from_root(tmp_path)
    assert raised.value.problems == ("site.theme: unknown setting",)


@pytest.mark.parametrize("entry", ["/abs/src", "../src", "a/../src", ""])
def test_code_dirs_outside_repo_are_reported(tmp_path: Path, entry: str):
    write_config(tmp_path, f'code_dirs = ["src", "{entry}"]\n')
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert raised.value.problems == ('code_dirs[1]: must be a non-empty relative path without ".."',)


def test_code_dirs_are_normalized(tmp_path: Path):
    write_config(tmp_path, 'code_dirs = ["./src", "./", ".", "a/*/src/"]\n')
    assert ProjectConfig.load(tmp_path).code_dirs == ["src", ".", ".", "a/*/src"]


@pytest.mark.parametrize(
    ("directory", "expected"),
    [(".", True), ("src", False), ("a/src", False)],
)
def test_is_code_dir_root(directory: str, expected: bool):
    assert ProjectConfig(code_dirs=["."]).is_code_dir(directory) is expected


@pytest.mark.parametrize(
    ("directory", "expected"),
    [(".", False), ("src", False), ("tools/a/src", True), ("tools/a/b/src", False)],
)
def test_is_code_dir_glob(directory: str, expected: bool):
    assert ProjectConfig(code_dirs=["tools/*/src"]).is_code_dir(directory) is expected


def test_find_components():
    config = ProjectConfig(code_components={"docspecsite": ["docs-system"], "docspecsite.cli": ["x"]})
    assert config.find_components("docspecsite.cli.main") == ("x",)
    assert config.find_components("docspecsite.check") == ("docs-system",)
    assert config.find_components("docspecsite") == ("docs-system",)
    assert config.find_components("docspecsitex") == ()


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b'source_url = "\xff"\n', id="not-utf8"),
        pytest.param(b"[code_components\n", id="not-toml"),
        pytest.param(b'\xef\xbb\xbfadr_prefix = "APP"\n', id="byte-order-mark"),
    ],
)
def test_file_that_is_not_utf8_toml_is_one_problem_without_path(tmp_path: Path, data: bytes):
    (tmp_path / ProjectConfig.CONFIG_FILE).write_bytes(data)
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    # the rest of the problem is the decoder's or the TOML parser's own text
    assert len(raised.value.problems) == 1
    assert raised.value.problems[0].startswith("not valid TOML: ")


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_unreadable_file_is_one_problem_without_path(tmp_path: Path):
    write_config(tmp_path, 'adr_prefix = "APP"\n')
    (tmp_path / ProjectConfig.CONFIG_FILE).chmod(0)
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    # the rest of the problem is the operating system's own text
    assert len(raised.value.problems) == 1
    assert raised.value.problems[0].startswith("cannot be read: ")


@pytest.mark.parametrize(
    ("text", "message_pattern"),
    [
        pytest.param("[code_components\n", r"^docspecsite\.toml: not valid TOML: ", id="not-toml"),
        pytest.param("source_url = 3\n", r"^docspecsite\.toml: source_url: Input should be a valid string$", id="type"),
        pytest.param(
            'adr-prefix = "DSS"\nsource_url = 3\n',
            r"^docspecsite\.toml: source_url: Input should be a valid string; adr-prefix: unknown setting$",
            id="unknown-and-invalid",
        ),
    ],
)
def test_load_rejects_bad_file(tmp_path: Path, text: str, message_pattern: str):
    write_config(tmp_path, text)
    with pytest.raises(ConfigError, match=message_pattern):
        ProjectConfig.load(tmp_path)


def test_load_warns_about_unknown_settings_and_ignores_them(tmp_path: Path):
    write_config(tmp_path, 'adr-prefix = "DSS"\nsource_url = "https://example.org/r"\n\n[site]\ntheme = "furo"\n')
    with pytest.warns(DocspecsiteWarning) as warned:
        config = ProjectConfig.load(tmp_path)
    assert [str(warning.message) for warning in warned] == [
        "docspecsite.toml: site.theme: unknown setting",
        "docspecsite.toml: adr-prefix: unknown setting",
    ]
    assert config.source_url == "https://example.org/r"


def test_load_stops_on_broken_rule_that_comes_with_unknown_setting(tmp_path: Path):
    write_config(tmp_path, 'foo = 1\nadr_prefix = "X"\nexternal_adr_prefixes = ["X"]\n')
    with pytest.warns(DocspecsiteWarning) as warned, pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert [str(warning.message) for warning in warned] == ["docspecsite.toml: foo: unknown setting"]
    assert raised.value.problems == ("external_adr_prefixes[0]: must not equal adr_prefix",)


def test_source_url_without_trailing_slash(tmp_path: Path):
    write_config(tmp_path, 'source_url = "https://example.org/r/"\n')
    assert ProjectConfig.load(tmp_path).source_url == "https://example.org/r"


def test_sibling_repo_address_loses_trailing_slash(tmp_path: Path):
    write_config(
        tmp_path,
        '[sibling_repos]\nexample-core = "https://example.org/core/"\n"example.docs" = "https://example.org/docs"\n',
    )
    config = ProjectConfig.load(tmp_path)
    assert config.sibling_repos == {
        "example-core": "https://example.org/core",
        "example.docs": "https://example.org/docs",
    }


def test_check_code_components_splits_known_and_unknown():
    config = ProjectConfig(code_components={"a": ["core", "nope"], "b": ["core"], "c": ["gone", "nope"]})
    checked = config.check_code_components({"core"})
    assert checked.known == {"a": ("core",), "b": ("core",), "c": ()}
    assert checked.unknown == (("a", "nope"), ("c", "gone"), ("c", "nope"))


def test_sentence_end_that_is_no_regular_expression_is_invalid(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.text.sentences_per_line]\nsentence_end = "[.?!"\n')
    with pytest.raises(ConfigError) as raised:
        CheckProjectConfigFile.from_root(tmp_path)
    assert raised.value.problems == (
        "check.warnings.text.sentences_per_line.sentence_end: Input should be a valid regular expression",
    )


@pytest.mark.parametrize("entry", ["", "/tools/*.md", "../notes/*.md"])
def test_files_outside_docs_entry_that_is_no_relative_glob_is_invalid(tmp_path: Path, entry: str):
    write_config(tmp_path, f'[check]\nfiles_outside_docs = ["{entry}"]\n')
    with pytest.raises(ConfigError) as raised:
        CheckProjectConfigFile.from_root(tmp_path)
    assert raised.value.problems == ('check.files_outside_docs[0]: must be a non-empty relative path without ".."',)


def test_off_for_paths_glob_outside_repo_is_invalid(tmp_path: Path):
    write_config(tmp_path, '[check.warnings.link.sibling_target]\noff_for_paths = ["docs/**", "../docs/**"]\n')
    with pytest.raises(ConfigError) as raised:
        CheckProjectConfigFile.from_root(tmp_path)
    assert raised.value.problems == (
        'check.warnings.link.sibling_target.off_for_paths[1]: must be a non-empty relative path without ".."',
    )


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param(
            "toc_min_headings = true\n",
            "toc_min_headings: Input should be a valid integer",
            id="a-value-of-the-wrong-type-is-named-and-never-converted",
        ),
        pytest.param(
            'external_adr_prefixes = ["BASE", "pyrf"]\n',
            "external_adr_prefixes[1]: String should match pattern '^[A-Z]+$'",
            id="a-list-item-is-named-by-its-index",
        ),
        pytest.param(
            "[layers.Experiments]\n",
            "layers: name \"Experiments\": String should match pattern '^[a-z0-9-]+$'",
            id="a-wrong-mapping-key-is-named-up-to-the-key",
        ),
        pytest.param(
            "[sibling_repos]\nexample-core = 1\n",
            "sibling_repos.example-core: Input should be a valid string",
            id="a-wrong-mapping-value-is-named-by-its-key",
        ),
    ],
)
def test_load_names_wrong_value_by_its_dotted_path(tmp_path: Path, text: str, problem: str):
    write_config(tmp_path, text)
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert raised.value.problems == (problem,)


def test_environment_variable_named_like_setting_changes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADR_PREFIX", "ENV")
    write_config(tmp_path, "")
    assert ProjectConfig.load(tmp_path).adr_prefix is None


def test_get_limit_of_kind_without_limit_raises():
    with pytest.raises(TypeError) as raised:
        CheckSettings().get_limit(WarningKindName.NESTED_PARENTHESES)
    assert str(raised.value) == "text.nested_parentheses has no limit"
