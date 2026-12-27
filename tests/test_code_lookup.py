"""How a role in a docstring finds its target: the shared lookup that the code check and the internal renderer use.

The cases follow Sphinx's lookup and docs/scenarios/code-reference.md, on the package of the ``example_tree`` fixture.
"""

from pathlib import Path

import pytest
from conftest import (
    EXAMPLE_ROLE_LINE_NUMBER,
    EXAMPLE_WIDGETS_SITE_BUILDER,
    add_files,
    load_sample_code,
    remove_fast_builder,
    set_inherited_members,
    write_config,
    write_example_ui,
)

from docspecsite.check import Checker, OptionalCheck
from docspecsite.coderef import RoleLookup
from docspecsite.problems import Problem
from docspecsite.roles import RoleName, RoleRef
from docspecsite.warning_kinds import WarningKindName

# Expected lookups
_NOT_FOUND = RoleLookup(())
_OTHER_PACKAGE = RoleLookup((), is_other_package=True)

# Sources of the widgets module
_WIDGETS_GAUGE = (
    '"""Widgets."""\n\n\nclass Gauge:\n    """A gauge."""\n\n    def size(self) -> int:\n'
    '        """The gauge\'s size."""\n        return 0\n'
)
_WIDGETS_PANEL = '"""Widgets."""\n\n\nclass Panel:\n    """A panel."""\n\n    Theme: str = "x"\n    """Its theme."""\n'
_WIDGETS_SHAPE = (
    '"""Widgets."""\n\nfrom typing import TypeAlias\n\ntype Shape = tuple[int, int]\n"""A shape."""\n\n'
    'Size: TypeAlias = int\n"""A size."""\n'
)
_WIDGETS_WITH_EMPTY_ALL = '"""Widgets."""\n\n__all__ = []\n\n\ndef f() -> None:\n    """F."""\n'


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
        # With a leading dot, a kind the role names first comes before the kinds it falls back to
        ("example.ui", RoleName.CLASS, ".BuildResult", None, RoleLookup(("example.build.BuildResult",))),
        ("example.ui", RoleName.CLASS, ".Theme", _WIDGETS_PANEL, RoleLookup(("example.build.Theme",))),
        ("example.ui", RoleName.METH, ".size", _WIDGETS_GAUGE, RoleLookup(("example.widgets.Gauge.size",))),
        # Without a leading dot, an element of any kind is found
        (
            "example.build:SiteBuilder",
            RoleName.ATTR,
            "attempt",
            None,
            RoleLookup(("example.build.SiteBuilder.attempt",)),
        ),
        # A module without a leading dot is found only by its full dotted path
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
        # A name its module's __all__ leaves out, an empty one too, is not shown
        ("example.ui", RoleName.FUNC, "example.widgets.f", _WIDGETS_WITH_EMPTY_ALL, _NOT_FOUND),
    ],
)
def test_role_finds_its_target_as_sphinx_does(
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
def test_role_falls_back_to_related_kind(example_tree: Path, name: RoleName, content: str, expected: RoleLookup):
    remove_fast_builder(example_tree)  # its inherited members would match too
    assert _look_up(example_tree, "example.ui", name, content) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("example.build.FastBuilder.attempt", _NOT_FOUND),
        (".attempt", RoleLookup(("example.build.SiteBuilder.attempt",))),
        ("example.build.FastBuilder.__init__", RoleLookup(("example.build.FastBuilder",))),
    ],
)
def test_without_inherited_members_member_is_found_only_where_it_is_defined(
    example_tree: Path, content: str, expected: RoleLookup
) -> None:
    set_inherited_members(example_tree, "none")
    assert _look_up(example_tree, "example.ui", RoleName.METH, content) == expected


def _check_role(root: Path, role: str, widgets_source: str | None = None) -> list[str]:
    write_example_ui(root, role, widgets_source)
    problems = Checker(root).run(optional_checks=frozenset({OptionalCheck.CODE}))
    return [str(p) for p in problems if isinstance(p, Problem) and p.path == "src/example/ui.py"]


@pytest.mark.parametrize("role", [":class:`pathlib.Path`", ":exc:`ValueError`"])
def test_code_check_passes_over_another_packages_name_or_builtin(example_tree: Path, role: str):
    assert _check_role(example_tree, role) == []


def test_code_check_reports_target_site_does_not_find(example_tree: Path):
    problems = _check_role(example_tree, ":class:`SiteBuilder`")
    assert problems == [f'src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: unknown code element: ":class:`SiteBuilder`"']


def test_code_check_warns_about_several_matching_elements(example_tree: Path) -> None:
    expected = (
        f"warning(level=1): code.ambiguous_role: src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: "
        'more than one code element for ".SiteBuilder": '
        '"example.build.SiteBuilder", "example.widgets.SiteBuilder"'
    )
    assert _check_role(example_tree, ":class:`.SiteBuilder`", EXAMPLE_WIDGETS_SITE_BUILDER) == [expected]


def test_ambiguous_role_warnings_are_off_for_code_file_by_its_path_from_repo_root(example_tree: Path):
    write_config(
        example_tree,
        'code_dirs = ["src"]\n[check.warnings.code.ambiguous_role]\noff_for_paths = ["src/example/api.py"]\n',
    )
    write_example_ui(example_tree, "", EXAMPLE_WIDGETS_SITE_BUILDER)
    ambiguous_role_source = b'"""A module that uses :class:`.SiteBuilder`."""\n'
    add_files(example_tree, {"src/example/api.py": ambiguous_role_source, "src/example/core.py": ambiguous_role_source})
    problems = Checker(example_tree).run(optional_checks=frozenset({OptionalCheck.CODE}))
    assert [p.path for p in problems if p.kind_name == WarningKindName.CODE_AMBIGUOUS_ROLE] == ["src/example/core.py"]


@pytest.mark.parametrize(
    "link", ["[the builder](code:example.build.SiteBuilder)", "[gone](code:example.build.Gone)", "[see](code:)"]
)
def test_code_link_in_docstring_is_problem_in_code_check(example_tree: Path, link: str):
    assert _check_role(example_tree, link) == [
        (
            f"src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: code: link in a docstring; docstrings refer to code with "
            'roles\n  hint: refer to code with a role, such as ":meth:`.attempt`"'
        )
    ]


def test_check_without_code_check_does_not_look_at_docstrings(example_tree: Path) -> None:
    write_example_ui(example_tree, "[the builder](code:example.build.SiteBuilder)")
    problems = Checker(example_tree).run()
    assert [p for p in problems if isinstance(p, Problem) and p.path == "src/example/ui.py"] == []


def test_link_written_with_role_scheme_is_no_role_in_code_check(example_tree: Path) -> None:
    assert _check_role(example_tree, "[x](role:foo)") == []
