import datetime
from dataclasses import replace

import pytest
from conftest import DEFAULT_CONFIG, IGNORED_IMPLEMENTED_MESSAGE, make_doc, resolve_rules

from docspecsite.config import ProjectConfig
from docspecsite.docs import Doc, DocStatus
from docspecsite.problems import Problem
from docspecsite.schema import FrontMatterValidator, is_valid_status, make_status_edit_hint
from docspecsite.vocabulary import Vocabulary
from docspecsite.warning_kinds import WarningKindName

ADR = "architecture/decisions/DSS-0001-x.md"
ADR_NAME_MESSAGE_TEMPLATE = (
    "ADR file name must be <PREFIX>-NNNN-<slug>.md, with a PREFIX set by adr_prefix or external_adr_prefixes "
    "in docspecsite.toml (set now: {})"
)
ADR_PREFIXES = ("BASE", "DSS")

STARTED_OUTCOME_NOTE_CONFIG = ProjectConfig.model_validate(
    {
        "layers": {"lab": {}},
        "doc_kinds": {
            "experiment": {
                "match": ["lab/**"],
                "fields": {
                    "started": {"type": "date"},
                    "outcome": {"values": ["adopted", "rejected", "inconclusive"]},
                    "note": {},
                },
            }
        },
    }
)

VOCAB = Vocabulary(
    components=frozenset({"docs-system", "core"}),
    milestones=("foundation", "first-release"),
)


def collect_problems(checked: Doc, config: ProjectConfig = DEFAULT_CONFIG) -> list[Problem]:
    problems = FrontMatterValidator(VOCAB, ADR_PREFIXES, config.resolver.layers).check(checked)
    assert all(p.path == checked.path and p.line_number == 1 for p in problems)
    return problems


def collect_messages(checked: Doc) -> list[str]:
    return [p.message for p in collect_problems(checked)]


def collect_hints(checked: Doc) -> list[str | None]:
    return [p.hint for p in collect_problems(checked)]


def assert_one(checked: Doc, expected: str) -> None:
    found = collect_messages(checked)
    assert len(found) == 1, found
    assert expected in found[0]


def collect_file_problems(path: str, text: str, config: ProjectConfig = DEFAULT_CONFIG) -> list[Problem]:
    """Return the problems of a doc whose file holds a text, read with the layers and doc kinds of a config."""
    return FrontMatterValidator(VOCAB, ADR_PREFIXES, config.resolver.layers).check(
        Doc.parse(path, text, resolve_rules(path, config))
    )


def make_doc_with_nulls(path: str, config: ProjectConfig = DEFAULT_CONFIG, /, **fields: object) -> Doc:
    """Build a doc with some fields as given, a None included, which ``make_doc`` would leave out."""
    doc = make_doc(path, "", 1, config)
    return replace(doc, front_matter={**(doc.front_matter or {}), **fields})


def test_valid_doc_has_no_problems():
    assert collect_messages(make_doc("index.md")) == []


@pytest.mark.parametrize("field", ["title", "summary", "layer", "status", "components", "tags", "related"])
def test_required_fields(field: str) -> None:
    assert_one(make_doc(**{field: None}), f'missing required field "{field}"')


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("title", "", '"title" must be a non-empty string'),
        ("summary", 3, '"summary" must be a non-empty string'),
        ("components", "core", '"components" must be a list of strings'),
        ("tags", [1], '"tags" must be a list of strings'),
        ("code", "a.b", '"code" must be a list of strings'),
    ],
)
def test_field_types(field: str, value: object, expected: str) -> None:
    assert_one(make_doc(**{field: value}), expected)


def test_defined_project_layer_is_valid_layer_only_in_its_directory():
    validator = FrontMatterValidator(VOCAB, ADR_PREFIXES, (*DEFAULT_CONFIG.resolver.layers, "lab"))
    assert [p.message for p in validator.check(make_doc("meta/x.md", layer="lab"))] == [
        'layer "lab" does not match the directory (expected "meta")'
    ]


@pytest.mark.parametrize(
    ("path", "layer", "expected"),
    [
        ("x.md", "meta", 'expected "root"'),
        ("meta/a/b.md", "root", 'expected "meta"'),
    ],
)
def test_layer_matches_directory(path: str, layer: str, expected: str) -> None:
    assert_one(make_doc(path, layer=layer), expected)


def test_unknown_component() -> None:
    assert_one(
        make_doc(components=["core", "nope"]),
        'unknown component "nope" (add it to architecture/components.md)',
    )


@pytest.mark.parametrize("tag", ["Bad", "two words", "x_y", "-x", "x--y"])
def test_tag_format(tag: str) -> None:
    assert_one(make_doc(tags=[tag]), f'tag "{tag}"')


def test_good_tags() -> None:
    assert collect_messages(make_doc(tags=["adr", "data-model", "pg18"])) == []


def test_milestone_and_priority() -> None:
    assert collect_messages(make_doc(milestone="foundation", priority="must")) == []
    milestone_messages = collect_messages(make_doc(milestone="later"))
    assert milestone_messages == ['unknown milestone "later" (milestones are listed in roadmap.md)']
    priority_messages = collect_messages(make_doc(priority="high"))
    assert priority_messages == ['"priority" must be one of: must, should, could']


def test_null_milestone_or_priority_is_still_problem():
    assert_one(make_doc_with_nulls("meta/x.md", milestone=None), 'unknown milestone "None"')
    assert_one(make_doc_with_nulls("meta/x.md", priority=None), '"priority" must be one of')


def test_redirect_valid() -> None:
    moved = make_doc(status=["redirect"], redirect_kind="moved", redirect_to="a.md", reason="R.")
    assert collect_messages(moved) == []
    removed = make_doc(status="redirect", redirect_kind="removed", reason="R.")
    assert collect_messages(removed) == []
    split = make_doc(status="redirect", redirect_kind="split", redirect_to=["a.md", "b.md"], reason="R.")
    assert collect_messages(split) == []


@pytest.mark.parametrize(
    ("front_matter", "expected"),
    [
        ({"redirect_to": "a.md", "reason": "R."}, 'needs "redirect_kind"'),
        ({"redirect_kind": "gone", "redirect_to": "a.md", "reason": "R."}, '"redirect_kind" must be one of'),
        ({"redirect_kind": "moved", "redirect_to": "a.md"}, 'needs "reason"'),
        ({"redirect_kind": "moved", "reason": "R."}, 'needs "redirect_to"'),
        ({"redirect_kind": "split", "redirect_to": "a.md", "reason": "R."}, "must be a list"),
        ({"redirect_kind": "moved", "redirect_to": [1], "reason": "R."}, '"redirect_to" must be'),
        ({"redirect_kind": "removed", "redirect_to": "a.md", "reason": "R."}, "no replacement"),
    ],
)
def test_redirect_rules(front_matter: dict[str, object], expected: str) -> None:
    assert_one(make_doc(status="redirect", **front_matter), expected)


@pytest.mark.parametrize("field", ["redirect_kind", "redirect_to"])
def test_redirect_fields_need_redirect_status(field: str) -> None:
    assert_one(make_doc(**{field: "moved"}), "only allowed with status: redirect")


def test_decision_only_on_adrs() -> None:
    assert_one(make_doc(decision="accepted"), '"decision" is only for ADRs')
    assert_one(make_doc(date="2026-11-18"), '"date" is only for ADRs')
    assert_one(make_doc(superseded_by="a.md"), '"superseded_by" is only for ADRs')


@pytest.mark.parametrize(("prefixes", "shown"), [(ADR_PREFIXES, "BASE, DSS"), ((), "none")])
def test_adr_name_rule_runs_without_front_matter(prefixes: tuple[str, ...], shown: str):
    path = "architecture/decisions/0001-x.md"
    adr = Doc.parse(path, "# X\n", resolve_rules(path))
    found = FrontMatterValidator(VOCAB, prefixes, DEFAULT_CONFIG.resolver.layers).check(adr)
    assert [p.message for p in found] == ["no front matter", ADR_NAME_MESSAGE_TEMPLATE.format(shown)]


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("changed",), True),
        (("draft",), True),
        (("parked-draft",), True),
        (("implemented", "specified", "changed"), True),
        (("draft", "specified"), False),
        (("specified", "specified"), False),
        (("done",), False),
        ((), False),
    ],
)
def test_is_valid_status(values: tuple[str, ...], expected: bool):
    assert is_valid_status(DocStatus(values)) is expected


@pytest.mark.parametrize("status", [["draft"], ["implemented", "specified", "changed"]])
def test_status_values_are_valid(status: list[str]):
    assert collect_messages(make_doc(status=status)) == []


def test_single_only_status_in_list():
    checked = make_doc(status=["parked-draft", "specified"])
    assert collect_messages(checked) == ['"parked-draft" is combined with other statuses in "status"']
    assert collect_hints(checked) == [
        'write "status: parked-draft", or remove "parked-draft" from "status" so it reads "status: specified"'
    ]


def test_status_listed_twice() -> None:
    checked = make_doc(status=["implemented", "specified", "specified"])
    assert collect_messages(checked) == ['"specified" is listed twice in "status"']
    assert collect_hints(checked) == [
        'remove the duplicate "specified" from "status" so it reads "status: [implemented, specified]"'
    ]


def test_status_hint_never_keeps_duplicate():
    checked = make_doc(status=["draft", "draft"])
    assert collect_messages(checked) == ['"draft" is listed twice in "status"']
    assert collect_hints(checked) == ['remove the duplicate "draft" from "status" so it reads "status: draft"']
    checked = make_doc(status=["draft", "specified", "specified"])
    assert collect_messages(checked) == [
        '"draft" is combined with other statuses in "status"',
        '"specified" is listed twice in "status"',
    ]
    assert collect_hints(checked) == [
        'write "status: draft", or remove "draft" from "status" so it reads "status: specified"',
        'remove the duplicate "specified" from "status" so it reads "status: [draft, specified]"',
    ]


def test_make_status_edit_hint() -> None:
    assert (
        make_status_edit_hint('add "changed" to', DocStatus(("implemented", "changed")))
        == 'add "changed" to "status" so it reads "status: [implemented, changed]"'
    )


@pytest.mark.parametrize("status", [5, ["implemented", "done"], "done"])
def test_status_of_wrong_shape(status: object):
    checked = make_doc("behavior/x.md", status=status)
    assert collect_messages(checked) == [
        (
            '"status" must be one of: draft, parked-draft, specified, changed, implemented, deprecated, redirect, '
            "or a list of distinct values from: implemented, specified, changed"
        )
    ]
    assert collect_hints(checked) == [None]


def make_scenario_doc(**front_matter: object) -> Doc:
    fields = {"status": None, **front_matter}
    return make_doc("scenarios/import.md", **fields)


@pytest.mark.parametrize("status", ["draft", "parked-draft", "deprecated"])
def test_scenario_doc_may_be_draft_or_deprecated(status: str):
    assert collect_problems(make_scenario_doc(status=status)) == []


@pytest.mark.parametrize(
    "status",
    [["draft", "deprecated"], ["draft", "draft"], ["draft", "deprecated", "specified"]],
)
def test_more_than_one_status_left_in_scenario_doc_is_one_problem_without_hint(status: list[str]):
    assert [(p.message, p.hint) for p in collect_problems(make_scenario_doc(status=status))] == [
        (
            '"status" must be one of: draft, parked-draft, specified, changed, implemented, deprecated, redirect',
            None,
        )
    ]


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("scenarios/import.md", "implemented"),
        ("scenarios/import.md", ["implemented", "changed"]),
        ("scenarios/import.md", ["draft", "implemented"]),
        ("scenarios/import.md", ["implemented", "implemented"]),
        ("behavior/glossary.md", "implemented"),
        ("scenarios/glossary.md", "implemented"),
    ],
)
def test_implemented_status_gives_one_warning(path: str, status: object):
    problems = collect_problems(make_doc(path, status=status))
    assert [(p.kind_name, p.level, p.message) for p in problems] == [
        (WarningKindName.IGNORED_BUILD_STATUS, None, IGNORED_IMPLEMENTED_MESSAGE)
    ]


def test_other_build_statuses_are_ignored_without_warning():
    assert collect_problems(make_scenario_doc(status=["specified", "changed"])) == []


@pytest.mark.parametrize("raw_status", [None, []])
def test_status_written_with_no_value_is_still_problem(raw_status: object):
    allowed = "draft, parked-draft, specified, changed, implemented, deprecated, redirect"
    assert collect_messages(make_doc_with_nulls("behavior/import.md", status=raw_status)) == [
        f'"status" must be one of: {allowed}, or a list of distinct values from: implemented, specified, changed'
    ]
    # A doc without a build status may not have a list of several values, so the problem offers none.
    assert collect_messages(make_doc_with_nulls("scenarios/import.md", status=raw_status)) == [
        f'"status" must be one of: {allowed}'
    ]


def test_milestone_and_priority_in_scenario_doc_are_ignored() -> None:
    assert collect_problems(make_scenario_doc(milestone="someday", priority="high")) == []


def test_directory_decides_layer_of_scenario_doc() -> None:
    problems = collect_problems(make_scenario_doc(status="implemented", layer="behavior"))
    assert [(p.path, p.line_number, p.kind_name, p.message) for p in problems] == [
        ("scenarios/import.md", 1, None, 'layer "behavior" does not match the directory (expected "scenarios")'),
        ("scenarios/import.md", 1, WarningKindName.IGNORED_BUILD_STATUS, IGNORED_IMPLEMENTED_MESSAGE),
    ]


def test_other_values_in_glossary_are_ignored_without_warning():
    glossary = make_doc("behavior/glossary.md", status="specified", milestone="someday", priority="high")
    problems = collect_problems(glossary)
    assert problems == []


@pytest.mark.parametrize("path", ["architecture/glossary.md", "behavior/glossary/sub/terms.md"])
def test_agreed_glossary_without_status_passes(path: str):
    problems = collect_problems(make_doc(path, status=None))
    assert problems == []


def test_doc_whose_name_only_starts_with_glossary_still_needs_status():
    assert_one(make_doc("behavior/glossary-old.md", status=None), 'missing required field "status"')


@pytest.mark.parametrize(
    ("lab_table", "message"),
    [
        pytest.param(
            {"statuses": ["running", "specified"]},
            '"status" must be one of: running, specified, redirect, or a list of distinct values from: specified',
            id="build-tracked",
        ),
        pytest.param(
            {"statuses": ["running"]}, '"status" must be one of: running, redirect', id="no build status allowed"
        ),
        pytest.param({"statuses": []}, '"status" must be one of: redirect', id="none allowed"),
    ],
)
def test_status_problem_offers_list_only_where_build_status_is_allowed(lab_table: dict[str, object], message: str):
    config = ProjectConfig.model_validate({"layers": {"lab": lab_table}})
    problems = collect_problems(make_doc("lab/x.md", "", 1, config, status="paused"), config)
    assert [p.message for p in problems] == [message]


def test_each_item_of_status_list_must_be_allowed():
    config = ProjectConfig.model_validate({"layers": {"x": {"statuses": ["draft", "specified", "implemented"]}}})
    problems = collect_problems(make_doc("x/a.md", "", 1, config, status=["implemented", "changed"]), config)
    assert [(p.message, p.hint) for p in problems] == [
        ('"changed" in "status" is not allowed here, allowed: draft, specified, implemented, redirect', None)
    ]


def test_custom_status_is_never_combined_with_another():
    config = ProjectConfig.model_validate({"layers": {"x": {"statuses": ["running", "specified"]}}})
    problems = collect_problems(make_doc("x/a.md", "", 1, config, status=["running", "specified"]), config)
    assert [(p.message, p.hint) for p in problems] == [
        (
            '"running" is combined with other statuses in "status"',
            'write "status: running", or remove "running" from "status" so it reads "status: specified"',
        )
    ]


def test_what_is_left_of_untracked_status_must_be_one_allowed_value():
    config = ProjectConfig.model_validate(
        {"layers": {"lab": {"statuses": ["running", "paused"], "build_tracked": False}}}
    )
    checked = make_doc("lab/x.md", "", 1, config, status=["running", "specified", "paused"])
    assert [(p.message, p.hint) for p in collect_problems(checked, config)] == [
        ('"status" must be one of: running, paused, redirect', None)
    ]


def test_required_fields_come_from_rule_set():
    config = ProjectConfig.model_validate({"layers": {"lab": {"required_fields": ["title"]}}})
    problems = collect_problems(
        make_doc("lab/x.md", "", 1, config, title=None, summary=None, status=None, components=None), config
    )
    assert [p.message for p in problems] == ['missing required field "title"']


def test_doc_below_undefined_directory_gets_layer_hint():
    config = ProjectConfig()
    unknown_layer_problems = collect_problems(make_doc("experiments/a.md", "", 1, config, layer="experiments"), config)
    assert [(p.message, p.hint) for p in unknown_layer_problems] == [
        (
            '"layer" must be one of: root, meta, behavior, scenarios, architecture, ui, guides, agents, reference',
            'define the layer in docspecsite.toml as "[layers.experiments]"',
        )
    ]
    other_layer_problems = collect_problems(make_doc("experiments/a.md", "", 1, config, layer="behavior"), config)
    assert [(p.message, p.hint) for p in other_layer_problems] == [
        (
            'layer "behavior" does not match the directory (expected "experiments")',
            'define the layer in docspecsite.toml as "[layers.experiments]"',
        )
    ]
    defined_directory_problems = collect_problems(make_doc("meta/a.md", "", 1, config, layer="nope"), config)
    assert [p.hint for p in defined_directory_problems] == [None]


def test_optional_front_matter_needs_no_block_but_bad_block_is_problem():
    config = ProjectConfig.model_validate({"layers": {"lab": {"front_matter": "optional"}}})
    assert collect_file_problems("lab/a.md", "# A\n", config) == []
    [bad_block_problem] = collect_file_problems("lab/a.md", "---\n: bad\n---\n\n# A\n", config)
    assert (
        bad_block_problem.line_number,
        bad_block_problem.message.startswith("front matter is not valid YAML: "),
    ) == (None, True)
    loaded_block_problems = collect_file_problems("lab/a.md", "---\ntitle: A\n---\n\n# A\n", config)
    assert [p.message for p in loaded_block_problems] == [
        'missing required field "summary"',
        'missing required field "layer"',
        'missing required field "status"',
        'missing required field "components"',
        'missing required field "tags"',
        'missing required field "related"',
    ]
    assert collect_file_problems("meta/a.md", "# A\n") == [Problem("meta/a.md", None, "no front matter")]


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("started", "2026-02-31", '"started" must be a date (YYYY-MM-DD), not "2026-02-31"'),
        ("outcome", "rejectd", '"outcome" must be one of: adopted, rejected, inconclusive, not "rejectd"'),
        ("note", 3, '"note" must be text, not "3"'),
    ],
)
def test_declared_field_is_checked_when_present(field: str, value: object, problem: str):
    config = STARTED_OUTCOME_NOTE_CONFIG
    problems = collect_problems(make_doc("lab/a.md", "", 1, config, **{field: value}), config)
    assert [p.message for p in problems] == [problem]
    valid_values = {"started": "2026-03-01", "outcome": "adopted", "note": "Any text."}
    assert collect_problems(make_doc("lab/b.md", "", 1, config, **valid_values), config) == []
    assert collect_problems(make_doc("lab/c.md", "", 1, config, started=datetime.date(2026, 3, 1)), config) == []
    assert collect_problems(make_doc("behavior/a.md", "", 1, config, **{field: value}), config) == []


def test_declared_rule_of_method_field_applies_next_to_method_rule():
    config = ProjectConfig.model_validate({"layers": {"lab": {"fields": {"summary": {"values": ["Short."]}}}}})
    assert [p.message for p in collect_problems(make_doc("lab/a.md", "", 1, config, summary=""), config)] == [
        '"summary" must be a non-empty string',
        '"summary" must be one of: Short., not ""',
    ]


def test_declared_field_without_value_is_problem():
    checked = make_doc_with_nulls("lab/a.md", STARTED_OUTCOME_NOTE_CONFIG, started=None, outcome=None, note=None)
    assert [p.message for p in collect_problems(checked, STARTED_OUTCOME_NOTE_CONFIG)] == [
        '"started" must be a date (YYYY-MM-DD), not "None"',
        '"outcome" must be one of: adopted, rejected, inconclusive, not "None"',
        '"note" must be text, not "None"',
    ]


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    "front_matter",
    [
        {"status": "draft", "date": "2026-11-18"},
        {"status": "parked-draft", "date": "2026-11-18"},
        {"status": "proposed", "date": datetime.date(2026, 11, 18)},
        {"status": "specified", "date": "2026-11-18"},
        {"status": "implemented", "date": "2026-11-18"},
        {"status": "rejected", "date": "2026-11-18"},
        {
            "status": "superseded",
            "date": "2026-11-18",
            "superseded_by": "architecture/decisions/DSS-0002-y.md",
        },
        {"status": ["implemented", "specified"], "date": "2026-11-18"},
    ],
)
def test_adr_valid(front_matter: dict[str, object]):
    assert collect_messages(make_doc(ADR, **front_matter)) == []


@pytest.mark.main_case
def test_adr_status_is_refused_outside_adrs():
    assert collect_messages(make_doc(status="proposed")) == [
        (
            '"status" must be one of: draft, parked-draft, specified, changed, implemented, deprecated, redirect, '
            "or a list of distinct values from: implemented, specified, changed"
        )
    ]


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("front_matter", "messages"),
    [
        pytest.param(
            {"decision": "proposed", "status": "specified"},
            ['"decision" is no longer used: write "status: proposed" in its place'],
            id="proposed",
        ),
        pytest.param(
            {"decision": "proposed", "status": None},
            [
                'missing required field "status"',
                '"decision" is no longer used: write "status: proposed" in its place',
            ],
            id="proposed-without-status",
        ),
        pytest.param(
            {"decision": "proposed", "status": "draft"},
            ['"decision" is no longer used: remove it'],
            id="proposed-but-still-draft",
        ),
        pytest.param(
            {"decision": "proposed", "status": "changed"},
            [
                (
                    '"status" must be one of: draft, parked-draft, proposed, specified, implemented, rejected, '
                    "superseded, redirect, or a list of distinct values from: implemented, specified"
                ),
                '"decision" is no longer used: write "status: proposed" in its place',
            ],
            id="proposed-with-status-refused-in-adr",
        ),
        pytest.param(
            {"decision": "proposed", "status": "implemented"},
            ['"decision" is no longer used: remove it'],
            id="proposed-but-already-built",
        ),
        pytest.param(
            {
                "decision": "superseded",
                "status": "implemented",
                "superseded_by": "architecture/decisions/DSS-0002-y.md",
            },
            ['"decision" is no longer used: write "status: superseded" in its place'],
            id="superseded",
        ),
        pytest.param(
            {"decision": "superseded", "status": "implemented"},
            ['"decision" is no longer used: write "status: superseded" in its place'],
            id="superseded-without-superseded-by",
        ),
        pytest.param(
            {
                "decision": "superseded",
                "status": "superseded",
                "superseded_by": "architecture/decisions/DSS-0002-y.md",
            },
            ['"decision" is no longer used: remove it'],
            id="superseded-in-both-fields",
        ),
        pytest.param(
            {
                "decision": "superseded",
                "status": "redirect",
                "redirect_kind": "replaced",
                "redirect_to": "architecture/decisions/DSS-0002-y.md",
                "reason": "Another decision holds now.",
            },
            ['"decision" is no longer used: remove it'],
            id="superseded-and-redirect",
        ),
        pytest.param(
            {"decision": "accepted", "status": "implemented"},
            ['"decision" is no longer used: remove it'],
            id="accepted",
        ),
        pytest.param(
            {"decision": ["maybe"], "status": "specified"},
            ['"decision" is no longer used: remove it'],
            id="unknown-value",
        ),
    ],
)
def test_old_decision_field_message_names_its_edit(front_matter: dict[str, object], messages: list[str]):
    assert collect_messages(make_doc(ADR, date="2026-11-18", **front_matter)) == messages


@pytest.mark.main_case
@pytest.mark.parametrize("path", ["architecture/decisions/BASE-0002-y.md", "architecture/decisions/DSS-0123-a-b2.md"])
def test_adr_names_with_known_prefixes(path: str):
    assert collect_messages(make_doc(path, date="2026-11-18")) == []


# ---- Side cases ----


@pytest.mark.side_case
def test_adr_refuses_status_of_other_docs():
    assert collect_messages(make_doc(ADR, status="changed", date="2026-11-18")) == [
        (
            '"status" must be one of: draft, parked-draft, proposed, specified, implemented, rejected, '
            "superseded, redirect, or a list of distinct values from: implemented, specified"
        )
    ]


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("front_matter", "expected"),
    [
        ({}, 'ADR needs "date"'),
        ({"date": "18.11.2026"}, '"date" must be'),
        ({"date": "2026-02-31"}, '"date" must be'),
        ({"date": datetime.datetime(2026, 11, 18, 10, 0)}, '"date" must be'),
        (
            {"date": "2026-11-18", "superseded_by": "architecture/decisions/DSS-0002-y.md"},
            '"superseded_by" is only for ADRs with status: superseded',
        ),
        ({"status": "superseded", "date": "2026-11-18"}, 'status: superseded needs "superseded_by"'),
    ],
)
def test_adr_rules(front_matter: dict[str, object], expected: str):
    assert_one(make_doc(ADR, **front_matter), expected)


@pytest.mark.side_case
@pytest.mark.parametrize(
    "name",
    [
        "APP-0001-x.md",
        "dss-0001-x.md",
        "DSS-001-x.md",
        "DSS-00001-x.md",
        "DSS-0001.md",
        "DSS-0001-X.md",
        "DSS0001-x.md",
        "notes.md",
    ],
)
def test_adr_names_need_known_prefix(name: str):
    assert_one(
        make_doc(f"architecture/decisions/{name}", date="2026-11-18"),
        ADR_NAME_MESSAGE_TEMPLATE.format("BASE, DSS"),
    )


@pytest.mark.side_case
def test_adr_name_rule_covers_subdirectories():
    assert_one(
        make_doc("architecture/decisions/old/0001-x.md", date="2026-11-18"),
        "ADR file name must be",
    )
    assert collect_messages(make_doc("architecture/decisions/old/index.md")) == []
