import json
from pathlib import Path

import pytest
from conftest import DEFAULT_CONFIG, make_doc, resolve_rules

from docspecsite.config import ProjectConfig, StatusNotesSettings
from docspecsite.docs import Doc, DocStatus
from docspecsite.docset import DocSet
from docspecsite.query import (
    Backlink,
    Filters,
    format_backlinks,
    format_list,
    format_text_field,
    resolve_doc_path,
)
from docspecsite.statuses import Status

DOCS = [
    make_doc("meta/b.md", status="implemented", components=["docs-system"], tags=["rules"]),
    make_doc("architecture/a.md", components=["core", "docs-system"], milestone="foundation", priority="must"),
    make_doc("architecture/c.md", tags=["rules", "adr"], milestone="foundation", priority="should"),
    make_doc("guides/p.md", status=["implemented", "specified"]),
    make_doc("guides/q.md", status=["specified"]),
    Doc.parse("meta/broken.md", "", resolve_rules("meta/broken.md")),
]


def select_paths(filters: Filters) -> list[str]:
    return [d.path for d in DocSet(DOCS).select(filters, DEFAULT_CONFIG)]


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        (Filters(), ["architecture/a.md", "architecture/c.md", "guides/p.md", "guides/q.md", "meta/b.md"]),
        (Filters(layer="meta"), ["meta/b.md"]),
        (Filters(status="specified"), ["architecture/a.md", "architecture/c.md", "guides/p.md", "guides/q.md"]),
        (Filters(status="implemented"), ["guides/p.md", "meta/b.md"]),
        (Filters(component="docs-system"), ["architecture/a.md", "meta/b.md"]),
        (Filters(component="docs"), []),
        (Filters(tag="rules"), ["architecture/c.md", "meta/b.md"]),
        (Filters(milestone="foundation"), ["architecture/a.md", "architecture/c.md"]),
        (Filters(priority="must"), ["architecture/a.md"]),
        (Filters(status="specified", tag="rules"), ["architecture/c.md"]),
        (Filters(milestone="foundation", component="docs-system"), ["architecture/a.md"]),
    ],
)
def test_select_filters(filters: Filters, expected: list[str]) -> None:
    assert select_paths(filters) == expected


def test_format_list_text() -> None:
    text = format_list(DocSet(DOCS).select(Filters(layer="meta"), DEFAULT_CONFIG), "text")
    assert text == "meta/b.md\timplemented\tmeta/b.md\tAbout meta/b.md.\n"


def test_format_list_text_empty() -> None:
    assert format_list([], "text") == ""


def test_format_list_json_holds_all_listed_fields():
    doc = make_doc("meta/b.md", title="B", summary="About B.", status="implemented", components=["core", "docs-system"])
    assert json.loads(format_list([doc], "json")) == [
        {
            "path": "meta/b.md",
            "title": "B",
            "summary": "About B.",
            "layer": "meta",
            "status": "implemented",
            "components": ["core", "docs-system"],
            "tags": [],
            "milestone": None,
            "priority": None,
        }
    ]


def test_format_list_json_keeps_milestone_and_priority_as_written():
    doc = make_doc("guides/p.md", milestone=5, priority=["must"])
    [item] = json.loads(format_list([doc], "json"))
    assert (item["milestone"], item["priority"]) == (5, ["must"])


def test_milestone_filter_reads_front_matter_value_as_text():
    doc = make_doc("guides/p.md", milestone=5)
    selected = DocSet([doc]).select(Filters(milestone="5"), DEFAULT_CONFIG)
    assert selected == [doc]


@pytest.mark.parametrize(
    ("filters", "is_listed"),
    [
        (Filters(milestone="hardening"), True),
        (Filters(status="specified", milestone="hardening"), True),
        (Filters(status="specified", milestone="first-release"), False),
        (Filters(status="implemented", milestone="first-release"), True),
        (Filters(status="implemented", milestone="hardening"), False),
        (Filters(milestone="hardening", priority="should"), True),
        (Filters(milestone="hardening", priority="must"), False),
        (Filters(status="specified", priority="must"), False),
        (Filters(milestone="hardening", layer="meta"), False),
    ],
)
def test_filters_match_one_status_with_its_milestone_and_priority(filters: Filters, is_listed: bool):
    doc = make_doc(
        "behavior/import.md",
        "# Import\n\n## Import\n\n> **Not built yet.**\n> **Milestone:** `hardening`, `should`\n",
        status=["implemented", "specified"],
        milestone="first-release",
        priority="must",
    )
    selected = DocSet([doc]).select(filters, DEFAULT_CONFIG)
    assert selected == ([doc] if is_listed else [])


def test_filters_read_status_notes_with_texts_of_project():
    config = ProjectConfig(status_notes=StatusNotesSettings(specified="Ще не зроблено."))
    doc = make_doc(
        "behavior/import.md",
        "# Import\n\n## Import\n\n> **Ще не зроблено.**\n> **Milestone:** `hardening`\n",
        status=["implemented", "specified"],
        milestone="first-release",
    )
    selected = DocSet([doc]).select(Filters(status="specified", milestone="hardening"), config)
    assert selected == [doc]


def test_json_listing_shows_front_matter_milestone_of_doc_found_by_milestone_note():
    doc = make_doc(
        "behavior/import.md",
        "# Import\n\n## Import\n\n> **Milestone:** `hardening`, `should`\n",
        milestone="first-release",
        priority="must",
    )
    selected = DocSet([doc]).select(Filters(milestone="hardening"), DEFAULT_CONFIG)
    [item] = json.loads(format_list(selected, "json"))
    assert (item["milestone"], item["priority"]) == ("first-release", "must")


def test_doc_without_status_is_found_by_its_milestone():
    doc = make_doc("behavior/import.md", status=None, milestone="first-release")
    selected = DocSet([doc]).select(Filters(milestone="first-release"), DEFAULT_CONFIG)
    assert selected == [doc]


def test_milestone_note_in_doc_without_build_status_is_not_found():
    doc = make_doc("scenarios/import.md", "# Import\n\n## Export\n\n> **Milestone:** `hardening`\n", status=None)
    selected = DocSet([doc]).select(Filters(milestone="hardening"), DEFAULT_CONFIG)
    assert selected == []


def _make_scenario_doc(**front_matter: object) -> Doc:
    fields = {
        "title": "Import — scenarios",
        "summary": "Exact cases for importing.",
        "status": "implemented",
        "milestone": "later",
        "priority": "must",
        **front_matter,
    }
    return make_doc("scenarios/import.md", **fields)


def test_list_reads_doc_as_one_without_status() -> None:
    docs = DocSet([_make_scenario_doc(), make_doc("architecture/glossary.md", status="implemented")])
    for status in Status:
        assert docs.select(Filters(status=status), DEFAULT_CONFIG) == []
    [scenario_doc] = docs.select(Filters(layer="scenarios"), DEFAULT_CONFIG)
    assert (
        format_list([scenario_doc], "text") == "scenarios/import.md\t\tImport — scenarios\tExact cases for importing.\n"
    )
    assert json.loads(format_list([scenario_doc], "json"))[0]["status"] is None


def test_list_reads_doc_as_one_without_milestone_or_priority() -> None:
    docs = DocSet([_make_scenario_doc()])
    assert docs.select(Filters(milestone="later"), DEFAULT_CONFIG) == []
    assert docs.select(Filters(priority="must"), DEFAULT_CONFIG) == []
    [item] = json.loads(format_list(list(docs), "json"))
    assert (item["milestone"], item["priority"]) == (None, None)


def test_format_list_text_status_with_tab_or_newline_stays_one_column() -> None:
    line = format_list([make_doc("guides/p.md", status=["imple\tmented", "speci\nfied"])], "text")
    assert line.count("\n") == 1
    assert line.split("\t")[1] == "imple mented,speci fied"


def test_format_list_json_status_shapes() -> None:
    docs = [
        make_doc("a.md", status=["implemented", "specified"]),
        make_doc("b.md", status="implemented"),
        make_doc("c.md", status=["specified"]),
        make_doc("d.md", status=5),
    ]
    assert [i["status"] for i in json.loads(format_list(docs, "json"))] == [
        ["implemented", "specified"],
        "implemented",
        "specified",
        None,
    ]


def test_status_text_and_json_forms() -> None:
    one, two, none = DocStatus(("implemented",)), DocStatus(("implemented", "specified")), DocStatus(())
    assert [format_text_field(s.make_json_value()) for s in (one, two, none)] == [
        "implemented",
        "implemented,specified",
        "",
    ]


def test_backlinks_kinds() -> None:
    docs = [
        make_doc("meta/target.md", "[self](#x) [self2](target.md)\n"),
        make_doc("meta/a.md", "See [t](target.md).\n", title="T meta/a.md", related=["meta/target.md"]),
        make_doc("old.md", status="redirect", redirect_to="meta/target.md", title="T old.md"),
        make_doc("guides/g.md", "[t](../meta/target.md#section)\n", title="T guides/g.md"),
        make_doc("guides/other.md", "[o](g.md)\n"),
    ]
    backlinks = DocSet(docs).backlinks_by_target.get("meta/target.md", ())
    assert [(b.doc.path, b.title, b.kinds) for b in backlinks] == [
        ("guides/g.md", "T guides/g.md", ("body",)),
        ("meta/a.md", "T meta/a.md", ("body", "related")),
        ("old.md", "T old.md", ("redirect_to",)),
    ]


def test_resolve_doc_path(tmp_path: Path) -> None:
    (tmp_path / "docs" / "meta").mkdir(parents=True)
    (tmp_path / "docs" / "meta" / "x.md").write_text("x")
    for arg in ("docs/meta/x.md", "./docs/meta/x.md", "meta/x.md"):
        assert resolve_doc_path(tmp_path, arg) == "meta/x.md"
    assert resolve_doc_path(tmp_path, "meta/missing.md") is None


def test_format_backlinks() -> None:
    links = [Backlink(make_doc("a.md", title="A"), ("body", "related"))]
    assert format_backlinks(links, "text") == "a.md\tbody,related\tA\n"
    assert json.loads(format_backlinks(links, "json")) == [
        {"source": "a.md", "title": "A", "kinds": ["body", "related"]}
    ]


def test_backlinks_via_directory_link() -> None:
    docs = [
        make_doc("index.md", "- [sub/](sub/) — Sub.\n", title="T index.md"),
        make_doc("sub/index.md"),
        make_doc("sub/a.md", "[up](..)\n", title="T sub/a.md"),
    ]
    assert DocSet(docs).backlinks_by_target.get("sub/index.md", ()) == (Backlink(docs[0], ("body",)),)
    assert DocSet(docs).backlinks_by_target.get("index.md", ()) == (Backlink(docs[2], ("body",)),)


def test_resolve_doc_path_in_directory_whose_name_starts_with_two_dots(tmp_path: Path) -> None:
    (tmp_path / "docs" / "..notes").mkdir(parents=True)
    (tmp_path / "docs" / "..notes" / "x.md").write_text("x")
    assert resolve_doc_path(tmp_path, "..notes/x.md") == "..notes/x.md"


@pytest.mark.parametrize(
    ("config", "expected_adrs"),
    [
        (
            ProjectConfig(adr_prefix="APP", external_adr_prefixes=["PYRF", "BASE"]),
            ["PYRF-0001-x.md", "BASE-0001-x.md", "BASE-0002-x.md", "XYZ-0001-x.md", "APP-0001-x.md"],
        ),
        (
            ProjectConfig(adr_prefix="APP"),
            ["BASE-0001-x.md", "BASE-0002-x.md", "PYRF-0001-x.md", "XYZ-0001-x.md", "APP-0001-x.md"],
        ),
    ],
)
def test_select_lists_adrs_by_prefix_order(config: ProjectConfig, expected_adrs: list[str]):
    adrs = [
        make_doc("architecture/decisions/index.md"),
        make_doc("architecture/decisions/APP-0001-x.md"),
        make_doc("architecture/decisions/XYZ-0001-x.md"),
        make_doc("architecture/decisions/BASE-0002-x.md"),
        make_doc("architecture/decisions/PYRF-0001-x.md"),
        make_doc("architecture/decisions/BASE-0001-x.md"),
        make_doc("architecture/decisions-x.md"),
        make_doc("architecture/z.md"),
    ]
    assert [d.path for d in DocSet(adrs).select(Filters(), config)] == [
        "architecture/decisions-x.md",
        *(f"architecture/decisions/{name}" for name in expected_adrs),
        "architecture/decisions/index.md",
        "architecture/z.md",
    ]


def test_resolve_doc_path_does_not_follow_links(tmp_path: Path) -> None:
    (tmp_path / "docs" / "meta" / "templates").mkdir(parents=True)
    (tmp_path / "docs" / "meta" / "x.md").write_text("x")
    (tmp_path / "docs" / "meta" / "templates" / "t.md").write_text("t")
    (tmp_path / "docs" / "alias.md").symlink_to("meta/x.md")
    (tmp_path / "docs" / "meta" / "up").symlink_to("..")
    (tmp_path / "outside.md").write_text("o")
    assert resolve_doc_path(tmp_path, "docs/alias.md") is None
    assert resolve_doc_path(tmp_path, "meta/templates/t.md") is None
    # ".." is worked out on the text, so a directory symlink is not walked through it.
    assert resolve_doc_path(tmp_path, "meta/up/../x.md") == "meta/x.md"
    assert resolve_doc_path(tmp_path, "../outside.md") is None


def test_resolve_doc_path_absolute_through_symlinked_parent_of_repo(tmp_path: Path) -> None:
    repo = tmp_path / "real" / "repo"
    (repo / "docs" / "meta").mkdir(parents=True)
    (repo / "docs" / "meta" / "x.md").write_text("x")
    (repo / "docs" / "alias.md").symlink_to("meta/x.md")
    (tmp_path / "link").symlink_to("real")
    linked_repo = tmp_path / "link" / "repo"
    assert resolve_doc_path(repo, str(linked_repo / "docs" / "meta" / "x.md")) == "meta/x.md"
    assert resolve_doc_path(linked_repo, str(repo / "docs" / "meta" / "x.md")) == "meta/x.md"
    # A symlink is no doc, also when the path reaches the root through a symlink.
    assert resolve_doc_path(repo, str(linked_repo / "docs" / "alias.md")) is None


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("path", "written_status", "status"),
    [
        ("scenarios/import.md", ["draft", "specified"], "draft"),
        ("scenarios/import.md", ["parked-draft", "specified"], "parked-draft"),
        ("glossary.md", ["draft", "specified"], "draft"),
        ("glossary.md", ["parked-draft", "specified"], "parked-draft"),
        ("architecture/decisions/APP-0001-x.md", "proposed", "proposed"),
    ],
)
def test_doc_is_listed_under_its_status(path: str, written_status: str | list[str], status: str):
    docs = DocSet([make_doc("meta/a.md"), make_doc(path, status=written_status)])
    selected = docs.select(Filters(status=status), DEFAULT_CONFIG)
    assert [d.path for d in selected] == [path]
    _path, shown_status, _title, _summary = format_list(selected, "text").split("\t")
    assert shown_status == status
