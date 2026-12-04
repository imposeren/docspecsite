import pytest

from docspecsite.roles import RoleName, RoleRef


def test_role_parse():
    assert RoleRef.parse(RoleName.METH, "~.attempt") == RoleRef(RoleName.METH, "~.attempt", ".attempt", None, True)
    assert RoleRef.parse(RoleName.MOD, "docspecsite.build") == RoleRef(
        RoleName.MOD, "docspecsite.build", "docspecsite.build", None, False
    )
    titled = RoleRef.parse(RoleName.CLASS, "the builder <docspecsite.build.SiteBuilder>")
    assert (titled.target, titled.title, titled.show_last_part) == (
        "docspecsite.build.SiteBuilder",
        "the builder",
        False,
    )
    assert titled.internal_text == "the builder"
    assert RoleRef.parse(RoleName.METH, "~.attempt").internal_text == "attempt"


@pytest.mark.parametrize(
    ("name", "content", "text"),
    [
        (RoleName.CLASS, "example.build.Gone", "example.build.Gone"),
        (RoleName.CLASS, "~example.build.Gone", "Gone"),
        (RoleName.METH, ".gone", "gone()"),
        (RoleName.METH, ".gone()", "gone()"),
        (RoleName.FUNC, "example.build.gone", "example.build.gone()"),
        (RoleName.CLASS, "the old builder <example.build.Gone>", "the old builder"),
        (RoleName.METH, "~pathlib.Path.exists", "exists()"),
    ],
)
def test_sphinx_text_of_a_role_drops_the_leading_dot_and_ends_a_call_in_parentheses(
    name: RoleName, content: str, text: str
):
    assert RoleRef.parse(name, content).sphinx_text == text


def test_role_href_keeps_the_name_and_the_content() -> None:
    href = RoleRef.make_href(RoleName.ATTR, "~a <b>")
    assert href == "role:attr:~a%20%3Cb%3E"
    assert RoleRef.parse_href("role:attr:~a <b>") == RoleRef.parse(RoleName.ATTR, "~a <b>")
    assert RoleRef.parse_href("code:a.b") is None


def test_role_make_link_text() -> None:
    assert RoleRef.parse(RoleName.METH, ".attempt").make_link_text("p.m.C.attempt") == "p.m.C.attempt"
    assert RoleRef.parse(RoleName.CLASS, "~p.m.C").make_link_text("p.m.C") == "C"
    assert RoleRef.parse(RoleName.CLASS, "the class <~p.m.C>").make_link_text("p.m.C") == "the class"


def test_a_link_to_a_role_name_that_is_no_python_role_is_no_role() -> None:
    assert RoleRef.parse_href("role:foo:bar") is None
