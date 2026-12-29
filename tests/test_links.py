import pytest
from conftest import make_doc

from docspecsite.docs import CheckedFile
from docspecsite.links import CodeRef, DocLinks, Ref, SiblingRef, TextLinks, parse_body_ref
from docspecsite.problems import Problem


def test_outgoing_refs_resolution() -> None:
    d = make_doc(
        "architecture/x.md",
        "[a](../meta/index.md#rules) [b](#local)\n[c](../../compose.yaml) [d](sub/)\n",
        10,
        related=["meta/linking.md"],
        redirect_to=["a.md", "b.md"],
        superseded_by="architecture/decisions/0002-y.md",
    )
    links = DocLinks(d)
    refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    assert problems == []
    assert refs == [
        Ref("docs/meta/index.md", "body", 10, "rules"),
        Ref("docs/architecture/x.md", "body", 10, "local"),
        Ref("compose.yaml", "body", 11, None),
        Ref("docs/architecture/sub", "body", 11, None),
        Ref("docs/meta/linking.md", "related", 1, None),
        Ref("docs/a.md", "redirect_to", 1, None),
        Ref("docs/b.md", "redirect_to", 1, None),
        Ref("docs/architecture/decisions/0002-y.md", "superseded_by", 1, None),
    ]


def test_outgoing_refs_skips_web_links() -> None:
    d = make_doc("x.md", "[a](https://e.org) [b](http://e.org) [c](mailto:a@e.org)\n", 10)
    links = DocLinks(d)
    refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    assert refs == []
    assert problems == []


def test_outgoing_refs_code_and_unknown_scheme() -> None:
    d = make_doc("x.md", "[a](code:m.f)\n[b](web-api:create_order)\n[c](ftp://e.org/x)\n[d](HTTP://E.org)\n", 10)
    links = DocLinks(d)
    refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    assert refs == []
    assert [(p.line_number, p.message.split(" ")[0]) for p in problems] == [
        (11, "web-api:"),
        (12, "unsupported"),
    ]
    assert "no API schema" in problems[0].message


def test_absolute_link_is_problem():
    d = make_doc("x.md", "[b](/docs/x.md)\n", 10)
    links = DocLinks(d)
    refs = links.collect_outgoing_refs()
    [problem] = links.body_links.collect_problems()
    assert refs == []
    assert "relative" in problem.message


@pytest.mark.parametrize(
    ("href", "expected"),
    [
        ("../../core/docs/a.md#s", SiblingRef("core", "docs/a.md", 10, "s", "../../core/docs/a.md#s")),
        ("../../core/docs/a.md?plain=1#s", SiblingRef("core", "docs/a.md", 10, "s", "../../core/docs/a.md?plain=1#s")),
        ("../../core/src/", SiblingRef("core", "src", 10, None, "../../core/src/")),
        ("../../core", SiblingRef("core", "", 10, None, "../../core")),
        ("../../core/", SiblingRef("core", "", 10, None, "../../core/")),
    ],
)
def test_sibling_link_is_no_outgoing_ref(href: str, expected: SiblingRef):
    links = DocLinks(make_doc("x.md", f"[a]({href})\n", 10))
    sibling_refs = links.body_links.collect_sibling_refs()
    outgoing_refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    assert sibling_refs == [expected]
    assert outgoing_refs == []
    assert problems == []


@pytest.mark.parametrize("href", ["../..", "../../..", "../../core/..", "../../../core/a.md"])
def test_link_out_of_repo_that_names_no_sibling_repo_is_problem(href: str):
    links = DocLinks(make_doc("x.md", f"[a]({href})\n", 10))
    refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    sibling_refs = links.body_links.collect_sibling_refs()
    assert refs == []
    assert sibling_refs == []
    assert [str(p) for p in problems] == [f"docs/x.md:10: link points outside the repository: {href}"]


def test_outgoing_refs_ignores_query_and_non_string_front_matter() -> None:
    d = make_doc("x.md", "[a](y.md?plain=1#z)\n", 10, related=[3], redirect_to=None)
    refs = DocLinks(d).collect_outgoing_refs()
    assert refs == [Ref("docs/y.md", "body", 10, "z")]


def test_outgoing_refs_empty_target() -> None:
    links = DocLinks(make_doc("x.md", "[e]() [h](#)\n", 10))
    refs = links.collect_outgoing_refs()
    problems = links.body_links.collect_problems()
    assert refs == []
    assert [p.message for p in problems] == ["empty link target", "empty link target"]


def test_code_refs() -> None:
    d = make_doc("x.md", "[a](code:m.f) [w](https://e.org) [r](y.md)\n", 10, code=["m", "m.C"])
    links = DocLinks(d)
    assert links.collect_code_refs() == [
        CodeRef("m.f", "body", 10),
        CodeRef("m", "code", 1),
        CodeRef("m.C", "code", 1),
    ]
    refs = links.collect_outgoing_refs()
    assert [r.target for r in refs] == ["docs/y.md"]
    assert links.body_links.collect_problems() == []
    problems = DocLinks(make_doc("x.md", "[e](code:)\n", 10)).body_links.collect_problems()
    assert [p.message for p in problems] == ["empty code: target"]


@pytest.mark.parametrize(
    ("repo_path", "href", "expected"),
    [
        ("README.md", "docs/a.md#s", Ref("docs/a.md", "body", 3, "s")),
        ("tools/lint/README.md", "../run.md", Ref("tools/run.md", "body", 3, None)),
        ("tools/lint/README.md", "#usage", Ref("tools/lint/README.md", "body", 3, "usage")),
        ("README.md", "../core/a.md", SiblingRef("core", "a.md", 3, None, "../core/a.md")),
        ("tools/README.md", "../../core", SiblingRef("core", "", 3, None, "../../core")),
    ],
)
def test_body_link_is_resolved_from_folder_of_its_file(repo_path: str, href: str, expected: Ref | SiblingRef):
    ref = parse_body_ref(repo_path, href, 3)
    assert ref == expected


@pytest.mark.parametrize(
    ("href", "message"),
    [
        ("", "empty link target"),
        ("code:", "empty code: target"),
        ("web-api:order", "web-api: links cannot be resolved yet (no API schema): web-api:order"),
        ("ftp://e.org", "unsupported link scheme: ftp://e.org"),
        ("/a.md", "use a relative link instead of /a.md"),
        ("../../../../core/a.md", "link points outside the repository: ../../../../core/a.md"),
    ],
)
def test_malformed_body_link_is_problem_of_its_file(href: str, message: str):
    problem = parse_body_ref("tools/a.md", href, 3)
    assert problem == Problem("tools/a.md", 3, message, under_docs=False)


def test_text_links_outside_docs_are_handed_out_by_kind_with_file_lines():
    text = (
        "---\nname: tools\nkind: x\n---\n"
        "[a](../docs/a.md) [b](#usage)\n[c](code:m.f)\n[d](../../core/a.md)\n[e](/a.md)\n"
    )
    links = TextLinks(CheckedFile.from_text("tools/README.md", text))
    local_refs = links.collect_local_refs()
    code_refs = links.collect_code_refs()
    sibling_refs = links.collect_sibling_refs()
    problems = links.collect_problems()
    assert local_refs == [
        Ref("docs/a.md", "body", 5, None),
        Ref("tools/README.md", "body", 5, "usage"),
    ]
    assert code_refs == [CodeRef("m.f", "body", 6)]
    assert sibling_refs == [SiblingRef("core", "a.md", 7, None, "../../core/a.md")]
    assert [str(p) for p in problems] == ["tools/README.md:8: use a relative link instead of /a.md"]
