"""How a role in a docstring finds its target: the shared lookup that the code check and the internal renderer use.

The cases are those of docs/scenarios/code-reference.md, on the package of the ``example_tree`` fixture.
"""

from pathlib import Path

import pytest
from conftest import (
    EXAMPLE_ROLE_LINE_NUMBER,
    EXAMPLE_WIDGETS_SITE_BUILDER,
    load_sample_code,
    remove_fast_builder,
    set_inherited_members,
    write_doc,
    write_example_ui,
)

from docspecsite.check import Checker, OptionalCheck
from docspecsite.coderef import RoleLookup
from docspecsite.problems import Problem
from docspecsite.roles import RoleName, RoleRef

_NOT_FOUND = RoleLookup(())
_OTHER_PACKAGE = RoleLookup((), is_other_package=True)
_SITE_BUILDER_ATTEMPT = RoleLookup(("example.build.SiteBuilder.attempt",))
_CODE_LINK_PROBLEM = "code: link in a docstring; docstrings refer to code with roles"
_WIDGETS_GAUGE = (
    '"""Widgets."""\n\n\nclass Gauge:\n    """A gauge."""\n\n    def size(self) -> int:\n'
    '        """The gauge\'s size."""\n        return 0\n'
)
_WIDGETS_SHAPE = (
    '"""Widgets."""\n\nfrom typing import TypeAlias\n\ntype Shape = tuple[int, int]\n"""A shape."""\n\n'
    'Size: TypeAlias = int\n"""A size."""\n'
)
_WIDGETS_PANEL = '"""Widgets."""\n\n\nclass Panel:\n    """A panel."""\n\n    Theme: str = "x"\n    """Its theme."""\n'


def _look_up(root: Path, owner_path: str, name: RoleName, content: str) -> RoleLookup:
    codebase = load_sample_code(root)
    module_path, _, rest = owner_path.partition(":")
    module = next(m for m in codebase.modules if m.path == module_path)
    owner = module[rest] if rest else module
    return codebase.find_role_target(RoleRef.parse(name, content), owner)


@pytest.mark.parametrize(
    ("owner_path", "name", "content", "widgets_source", "expected"),
    [
        # Finding the target of a role
        (
            "example.build:SiteBuilder",
            RoleName.METH,
            "attempt",
            None,
            RoleLookup(("example.build.SiteBuilder.attempt",)),
        ),
        ("example.ui", RoleName.CLASS, ".SiteBuilder", None, RoleLookup(("example.build.SiteBuilder",))),
        ("example.ui", RoleName.CLASS, "SiteBuilder", None, _NOT_FOUND),
        ("example.ui", RoleName.FUNC, ".SiteBuilder", None, _NOT_FOUND),
        (
            "example.ui",
            RoleName.CLASS,
            ".SiteBuilder",
            EXAMPLE_WIDGETS_SITE_BUILDER,
            RoleLookup(("example.build.SiteBuilder", "example.widgets.SiteBuilder")),
        ),
        (
            "example.ui",
            RoleName.CLASS,
            ".build.SiteBuilder",
            EXAMPLE_WIDGETS_SITE_BUILDER,
            RoleLookup(("example.build.SiteBuilder",)),
        ),
        ("example.ui", RoleName.CLASS, "pathlib.Path", None, _OTHER_PACKAGE),
        ("example.ui", RoleName.EXC, "ValueError", None, _OTHER_PACKAGE),
        ("example.ui", RoleName.OBJ, "None", None, _OTHER_PACKAGE),
        ("example.ui", RoleName.METH, "example.build.SiteBuilder._flush", None, _NOT_FOUND),
        # The kinds after "or else"
        ("example.ui", RoleName.CLASS, ".BuildResult", None, RoleLookup(("example.build.BuildResult",))),
        ("example.ui", RoleName.CLASS, ".Theme", _WIDGETS_PANEL, RoleLookup(("example.build.Theme",))),
        ("example.ui", RoleName.METH, ".size", _WIDGETS_GAUGE, RoleLookup(("example.widgets.Gauge.size",))),
        (
            "example.build:SiteBuilder",
            RoleName.ATTR,
            "attempt",
            None,
            RoleLookup(("example.build.SiteBuilder.attempt",)),
        ),
        # Finding a module
        ("example.ui", RoleName.MOD, "example.build", None, RoleLookup(("example.build",))),
        ("example.ui", RoleName.MOD, "build", None, _NOT_FOUND),
        ("example.ui", RoleName.MOD, ".build", None, RoleLookup(("example.build",))),
        # How a class is constructed
        (
            "example.ui",
            RoleName.METH,
            "example.build.SiteBuilder.__init__",
            None,
            RoleLookup(("example.build.SiteBuilder.__init__",)),
        ),
        ("example.ui", RoleName.METH, "example.build.Report.__init__", None, RoleLookup(("example.build.Report",))),
        # Inherited members
        (
            "example.ui",
            RoleName.METH,
            "example.build.FastBuilder.attempt",
            None,
            RoleLookup(("example.build.FastBuilder.attempt",)),
        ),
        (
            "example.ui",
            RoleName.METH,
            ".attempt",
            None,
            RoleLookup(("example.build.SiteBuilder.attempt", "example.build.FastBuilder.attempt")),
        ),
        (
            "example.ui",
            RoleName.METH,
            "example.build.FastBuilder.__init__",
            None,
            RoleLookup(("example.build.FastBuilder.__init__",)),
        ),
        (
            "example.ui",
            RoleName.METH,
            "example.build.QuietBuilder.__init__",
            None,
            RoleLookup(("example.build.QuietBuilder.__init__",)),
        ),
        (
            "example.ui",
            RoleName.METH,
            "example.build.QuietBuilder.flush",
            None,
            RoleLookup(("example.build.QuietBuilder.flush",)),
        ),
        ("example.ui", RoleName.METH, "example.build.BuildError.add_note", None, _NOT_FOUND),
        # A role's target as Sphinx reads it: one trailing "()" is no part of it
        (
            "example.build:SiteBuilder",
            RoleName.METH,
            "attempt()",
            None,
            RoleLookup(("example.build.SiteBuilder.attempt",)),
        ),
        ("example.ui", RoleName.FUNC, "example.build.run()", None, RoleLookup(("example.build.run",))),
        # A type alias is found by a class role, not a data role
        ("example.ui", RoleName.CLASS, ".Shape", _WIDGETS_SHAPE, RoleLookup(("example.widgets.Shape",))),
        ("example.ui", RoleName.CLASS, ".Size", _WIDGETS_SHAPE, RoleLookup(("example.widgets.Size",))),
        ("example.ui", RoleName.DATA, ".Shape", _WIDGETS_SHAPE, _NOT_FOUND),
    ],
)
def test_a_role_finds_its_target_as_sphinx_does(
    example_tree: Path, owner_path: str, name: RoleName, content: str, widgets_source: str | None, expected: RoleLookup
) -> None:
    write_example_ui(example_tree, "", widgets_source)
    assert _look_up(example_tree, owner_path, name, content) == expected


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        (RoleName.METH, ".size", RoleLookup(("example.build.SiteBuilder.size",))),
        (RoleName.ATTR, ".attempt", RoleLookup(("example.build.SiteBuilder.attempt",))),
    ],
)
def test_a_role_finds_a_kind_after_or_else(
    example_tree: Path, name: RoleName, content: str, expected: RoleLookup
) -> None:
    remove_fast_builder(example_tree)  # the examples of "The kinds after "or else"" have no subclass
    assert _look_up(example_tree, "example.ui", name, content) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("example.build.FastBuilder.attempt", _NOT_FOUND),
        (".attempt", RoleLookup(("example.build.SiteBuilder.attempt",))),
        ("example.build.FastBuilder.__init__", RoleLookup(("example.build.FastBuilder",))),
    ],
)
def test_without_inherited_members_a_member_is_found_only_where_it_is_defined(
    example_tree: Path, content: str, expected: RoleLookup
) -> None:
    set_inherited_members(example_tree, "none")
    assert _look_up(example_tree, "example.ui", RoleName.METH, content) == expected


def _check_role(root: Path, role: str, widgets_source: str | None = None) -> list[str]:
    write_example_ui(root, role, widgets_source)
    problems = Checker(root).run(include_staged=False, optional_checks=frozenset({OptionalCheck.CODE}))
    return [str(p) for p in problems if isinstance(p, Problem) and p.path == "src/example/ui.py"]


@pytest.mark.parametrize(
    "role",
    [
        ":class:`.SiteBuilder`",
        ":class:`pathlib.Path`",
        ":exc:`ValueError`",
        ":meth:`example.build.Report.__init__`",
        ":meth:`example.build.FastBuilder.attempt`",
    ],
)
def test_the_code_check_passes_a_role_the_site_finds(example_tree: Path, role: str) -> None:
    assert _check_role(example_tree, role) == []


@pytest.mark.parametrize(
    "role",
    [
        ":class:`SiteBuilder`",
        ":meth:`example.build.SiteBuilder._flush`",
        ":mod:`build`",
        ":meth:`example.build.BuildError.add_note`",
    ],
)
def test_the_code_check_reports_a_target_the_site_does_not_find(example_tree: Path, role: str):
    assert _check_role(example_tree, role) == [
        f'src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: unknown code element: "{role}"'
    ]


def test_the_code_check_warns_about_several_matching_elements(example_tree: Path) -> None:
    expected = (
        f"warning(level=1): code.ambiguous-role: src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: "
        'more than one code element for ".SiteBuilder": '
        '"example.build.SiteBuilder", "example.widgets.SiteBuilder"'
    )
    assert _check_role(example_tree, ":class:`.SiteBuilder`", EXAMPLE_WIDGETS_SITE_BUILDER) == [expected]


def test_the_code_check_warns_about_an_inherited_member_among_several_matches(example_tree: Path) -> None:
    expected = (
        f"warning(level=1): code.ambiguous-role: src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: "
        'more than one code element for ".attempt": '
        '"example.build.FastBuilder.attempt", "example.build.SiteBuilder.attempt"'
    )
    assert _check_role(example_tree, ":meth:`.attempt`") == [expected]


def test_without_inherited_members_one_at_the_inheriting_class_is_a_problem_in_the_code_check(
    example_tree: Path,
) -> None:
    set_inherited_members(example_tree, "none")
    assert _check_role(example_tree, ":meth:`example.build.FastBuilder.attempt`") == [
        (
            f"src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: unknown code element: "
            '":meth:`example.build.FastBuilder.attempt`"'
        )
    ]


def test_the_check_finds_an_inherited_member_for_a_code_link(example_tree: Path):
    write_doc(example_tree, "architecture/build.md", "# Build\n\n[attempt](code:example.build.FastBuilder.attempt)\n")
    problems = Checker(example_tree).run(include_staged=False)
    assert [p for p in problems if isinstance(p, Problem) and p.path == "architecture/build.md"] == []


def test_without_inherited_members_the_check_reports_a_code_link_to_one_at_the_inheriting_class(
    example_tree: Path,
):
    set_inherited_members(example_tree, "none")
    link = "[attempt](code:example.build.FastBuilder.attempt)"
    doc_path = write_doc(example_tree, "architecture/build.md", f"# Build\n\n{link}\n")
    link_line_number = doc_path.read_text(encoding="utf-8").splitlines().index(link) + 1
    problems = Checker(example_tree).run(include_staged=False)
    assert [str(p) for p in problems if isinstance(p, Problem) and p.path == "architecture/build.md"] == [
        (
            f"docs/architecture/build.md:{link_line_number}: code: link to unknown code element: "
            "example.build.FastBuilder.attempt"
        )
    ]


@pytest.mark.parametrize(
    ("link", "hint"),
    [
        (
            "[the builder](code:example.build.SiteBuilder)",
            'write it as a role, such as ":obj:`example.build.SiteBuilder`"',
        ),
        ("[gone](code:example.build.Gone)", 'write it as a role, such as ":obj:`example.build.Gone`"'),
        ("[see](code:)", "write a role that names the code element, or remove the link"),
    ],
)
def test_a_code_link_in_a_docstring_is_a_problem_in_the_code_check(example_tree: Path, link: str, hint: str) -> None:
    assert _check_role(example_tree, link) == [
        (f"src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: {_CODE_LINK_PROBLEM}\n  hint: {hint}")
    ]


def test_the_check_without_the_code_check_does_not_look_at_docstrings(example_tree: Path) -> None:
    write_example_ui(example_tree, "[the builder](code:example.build.SiteBuilder)")
    problems = Checker(example_tree).run(include_staged=False)
    assert [p for p in problems if isinstance(p, Problem) and p.path == "src/example/ui.py"] == []


def test_a_link_written_with_the_role_scheme_is_no_role_in_the_code_check(example_tree: Path) -> None:
    assert _check_role(example_tree, "[x](role:foo)") == []
