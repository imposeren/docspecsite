from pathlib import Path

import pytest
from conftest import write_config

from docspecsite.config import ConfigError, ProjectConfig
from docspecsite.rules import (
    BUILD_TRACKED_OPTION,
    CODE_LINKS_OPTION,
    FIELDS_OPTION,
    INDEX_ENTRY_OPTION,
    RELATED_OWNERS_OPTION,
    REQUIRED_FIELDS_OPTION,
    STATUSES_OPTION,
    CodeLinksRule,
    FieldDefinition,
    IndexEntryRule,
    KindConflict,
)


def test_without_tables_scenarios_and_glossaries_are_not_build_tracked():
    resolver = ProjectConfig().resolver
    scenario_rules = resolver.resolve("scenarios/x.md")
    assert scenario_rules.rule_set.get(BUILD_TRACKED_OPTION) is False
    assert scenario_rules.rule_set.get(RELATED_OWNERS_OPTION) == ("behavior", "ui")
    assert resolver.resolve("behavior/x.md").rule_set.get(BUILD_TRACKED_OPTION) is True
    assert resolver.resolve("behavior/glossary.md").kind_names == ("glossary",)
    assert resolver.resolve("behavior/glossary.md").rule_set.get(BUILD_TRACKED_OPTION) is False
    assert resolver.resolve("scenarios/glossary/a.md").rule_set.get(RELATED_OWNERS_OPTION) == ("behavior", "ui")
    assert resolver.resolve("behavior/glossary-old.md").kind_names == ()
    assert resolver.resolve("index.md").layer == "root"
    assert resolver.layers == (
        "root",
        "meta",
        "behavior",
        "scenarios",
        "architecture",
        "ui",
        "guides",
        "agents",
        "reference",
    )
    assert resolver.conflicts == ()


def test_built_in_layer_table_changes_only_keys_it_sets(tmp_path: Path):
    write_config(tmp_path, "[layers.scenarios]\nbuild_tracked = true\n")
    rule_set = ProjectConfig.load(tmp_path).resolver.resolve("scenarios/x.md").rule_set
    assert rule_set.get(BUILD_TRACKED_OPTION) is True
    assert rule_set.get(RELATED_OWNERS_OPTION) == ("behavior", "ui")


def test_kind_wins_over_layer_and_higher_priority_over_lower(tmp_path: Path):
    write_config(
        tmp_path,
        '[layers.x]\ncode_links = "unchecked"\n\n'
        '[doc_kinds.a]\nmatch = ["x/**"]\npriority = 1\ncode_links = "checked"\n\n'
        '[doc_kinds.b]\nmatch = ["x/**"]\ncode_links = "unchecked"\n\n'
        '[layers.y]\ncode_links = "unchecked"\n\n'
        '[doc_kinds.c]\nmatch = ["y/**"]\npriority = -100\ncode_links = "checked"\n',
    )
    resolver = ProjectConfig.load(tmp_path).resolver
    path_rules = resolver.resolve("x/y.md")
    assert path_rules.rule_set.get(CODE_LINKS_OPTION) is CodeLinksRule.CHECKED
    assert path_rules.kind_names == ("b", "a")
    assert resolver.resolve("y/a.md").rule_set.get(CODE_LINKS_OPTION) is CodeLinksRule.CHECKED
    assert resolver.conflicts == ()


def test_kinds_of_equal_priority_with_different_values_conflict_and_later_one_wins(tmp_path: Path):
    write_config(
        tmp_path,
        '[doc_kinds.a]\nmatch = ["x/**"]\nindex_entry = "none"\ncode_links = "unchecked"\n\n'
        '[doc_kinds.b]\nmatch = ["x/**"]\nindex_entry = "folder"\ncode_links = "unchecked"\n\n'
        '[doc_kinds.c]\nmatch = ["x/**"]\npriority = -1\nindex_entry = "none"\n',
    )
    resolver = ProjectConfig.load(tmp_path).resolver
    assert resolver.resolve("x/b.md").rule_set.get(INDEX_ENTRY_OPTION) is IndexEntryRule.FOLDER
    assert resolver.resolve("x/a.md").rule_set.get(INDEX_ENTRY_OPTION) is IndexEntryRule.FOLDER
    assert resolver.conflicts == (KindConflict(("a", "b"), "index_entry", ("none", "folder"), "x/b.md"),)


def test_last_table_to_set_fields_gives_them_all_and_different_fields_conflict(tmp_path: Path):
    write_config(
        tmp_path,
        '[layers.x.fields.owner]\nvalues = ["me"]\n\n'
        '[doc_kinds.a]\nmatch = ["x/**"]\n\n'
        '[doc_kinds.a.fields.started]\ntype = "date"\n\n'
        '[doc_kinds.b]\nmatch = ["x/**"]\n\n'
        '[doc_kinds.b.fields.outcome]\nvalues = ["confirmed", "rejected"]\n',
    )
    resolver = ProjectConfig.load(tmp_path).resolver
    assert resolver.resolve("x/y.md").rule_set.get(FIELDS_OPTION) == {
        "outcome": FieldDefinition(values=["confirmed", "rejected"])
    }
    assert resolver.conflicts == (
        KindConflict(
            ("a", "b"),
            "fields",
            ('{"started": {"type": "date"}}', '{"outcome": {"type": "text", "values": ["confirmed", "rejected"]}}'),
            "x/y.md",
        ),
    )


def test_project_kind_of_default_priority_wins_over_glossary_kind_without_conflict(tmp_path: Path):
    write_config(tmp_path, '[doc_kinds.terms]\nmatch = ["**/glossary.md"]\nrequired_fields = ["title"]\n')
    resolver = ProjectConfig.load(tmp_path).resolver
    path_rules = resolver.resolve("behavior/glossary.md")
    assert path_rules.kind_names == ("glossary", "terms")
    assert path_rules.rule_set.get(REQUIRED_FIELDS_OPTION) == ("title",)
    assert path_rules.rule_set.get(BUILD_TRACKED_OPTION) is False
    assert resolver.conflicts == ()


def test_project_kind_of_glossary_priority_conflicts_with_it(tmp_path: Path):
    write_config(
        tmp_path, '[doc_kinds.terms]\nmatch = ["**/glossary.md"]\npriority = -1\nrequired_fields = ["title"]\n'
    )
    resolver = ProjectConfig.load(tmp_path).resolver
    assert resolver.resolve("behavior/glossary.md").rule_set.get(REQUIRED_FIELDS_OPTION) == ("title",)
    assert resolver.conflicts == (
        KindConflict(
            ("glossary", "terms"),
            "required_fields",
            ('["title", "summary", "layer", "components", "tags", "related"]', '["title"]'),
            "behavior/glossary.md",
        ),
    )


def test_match_empty_turns_built_in_kind_off(tmp_path: Path):
    write_config(tmp_path, "[doc_kinds.glossary]\nmatch = []\n")
    path_rules = ProjectConfig.load(tmp_path).resolver.resolve("behavior/glossary.md")
    assert path_rules.kind_names == ()
    assert path_rules.rule_set.get(BUILD_TRACKED_OPTION) is True


def test_doc_below_undefined_directory_gets_method_defaults():
    path_rules = ProjectConfig().resolver.resolve("experiments/a.md")
    assert (path_rules.layer, path_rules.is_layer_defined) == ("experiments", False)
    assert path_rules.rule_set.get(BUILD_TRACKED_OPTION) is True
    assert path_rules.rule_set.get(REQUIRED_FIELDS_OPTION) == (
        "title",
        "summary",
        "layer",
        "status",
        "components",
        "tags",
        "related",
    )


def test_project_layers_follow_built_in_ones_in_file_order(tmp_path: Path):
    write_config(tmp_path, "[layers.zeta]\n[layers.scenarios]\n[layers.alpha]\n")
    resolver = ProjectConfig.load(tmp_path).resolver
    assert resolver.layers == (
        "root",
        "meta",
        "behavior",
        "scenarios",
        "architecture",
        "ui",
        "guides",
        "agents",
        "reference",
        "zeta",
        "alpha",
    )
    assert resolver.resolve("zeta/a.md").is_layer_defined is True


def test_definitions_key_changes_only_when_set_option_differs_from_default(tmp_path: Path):
    write_config(tmp_path, "[layers.scenarios]\nbuild_tracked = false\n")
    unchanged_key = ProjectConfig.load(tmp_path).resolver.definitions_key
    write_config(tmp_path, "[layers.scenarios]\nbuild_tracked = true\n")
    changed_key = ProjectConfig.load(tmp_path).resolver.definitions_key
    assert unchanged_key == ProjectConfig().resolver.definitions_key
    assert changed_key != unchanged_key


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param(
            '[layers.x]\nrelated_owners = ["behavior", "nope"]\n',
            'layers.x.related_owners[1]: unknown layer "nope", known layers: '
            "root, meta, behavior, scenarios, architecture, ui, guides, agents, reference, x",
            id="unknown-layer-in-a-layer",
        ),
        pytest.param(
            '[doc_kinds.k]\nmatch = ["x/**"]\nrelated_owners = ["nope"]\n',
            'doc_kinds.k.related_owners[0]: unknown layer "nope", known layers: '
            "root, meta, behavior, scenarios, architecture, ui, guides, agents, reference",
            id="unknown-layer-in-a-kind",
        ),
        pytest.param(
            '[doc_kinds.k]\nindex_entry = "none"\n',
            "doc_kinds.k.match: required for a new kind: a list of globs relative to docs/",
            id="new-kind-without-match",
        ),
    ],
)
def test_wrong_table_is_problem_named_by_its_path(tmp_path: Path, text: str, problem: str):
    write_config(tmp_path, text)
    with pytest.raises(ConfigError) as raised:
        ProjectConfig.load(tmp_path)
    assert raised.value.problems == (problem,)


# ---- Main cases ----


@pytest.mark.main_case
def test_statuses_are_method_ones_then_those_definitions_add(tmp_path: Path):
    write_config(
        tmp_path,
        '[doc_kinds.trial]\nmatch = ["**/trial-*.md"]\nstatuses = ["paused", "running", "concluded"]\n\n'
        '[layers.lab]\nstatuses = ["running", "draft", "planned"]\n',
    )
    assert ProjectConfig.load(tmp_path).resolver.statuses == (
        "draft",
        "parked-draft",
        "proposed",
        "specified",
        "changed",
        "implemented",
        "deprecated",
        "rejected",
        "superseded",
        "redirect",
        "running",
        "planned",
        "paused",
        "concluded",
    )


@pytest.mark.main_case
def test_built_in_adr_kind_gives_adrs_their_statuses():
    resolver = ProjectConfig().resolver
    for path in ("architecture/decisions/APP-0001-x.md", "architecture/decisions/old/APP-0002-y.md"):
        rules = resolver.resolve(path)
        assert rules.kind_names == ("adr",), path
        assert rules.rule_set.get(STATUSES_OPTION) == (
            "draft",
            "parked-draft",
            "proposed",
            "specified",
            "implemented",
            "rejected",
            "superseded",
        ), path
    for path in ("architecture/decisions/index.md", "architecture/decisions/old/index.md", "architecture/a-b.md"):
        assert resolver.resolve(path).kind_names == (), path
