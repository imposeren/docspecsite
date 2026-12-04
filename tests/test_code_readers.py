"""The two code readers agree: the roles of the docstrings resolve alike with griffe and with sphinx-autoapi.

The code check and the `internal` renderer find role targets with docspecsite's own lookup over griffe; the `sphinx`
renderer reads the code with autoapi and finds them with Sphinx's Python domain. The cases are docspecsite's own code
and the package of the ``example_tree`` fixture (docs/architecture/code-reference.md#operational-notes, Two code
readers).
"""

import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import griffe
import pytest
from conftest import init_git_repo, make_commit, set_inherited_members, write_doc, write_example_ui
from sphinx import addnodes
from sphinx.domains.python import PythonDomain

from docspecsite.build import run_build
from docspecsite.coderef import Codebase, ParsedDocstring, RoleLookup
from docspecsite.config import ProjectConfig, SiteRendererName
from docspecsite.errors import DocspecsiteWarning
from docspecsite.markdown import MarkdownText
from docspecsite.parts import Part
from docspecsite.roles import RoleRef
from docspecsite.sphinx.code import DocstringRoles, SphinxCode

# A role of a docstring: the dotted path of the element whose docstring holds it, and the role as written.
type DocstringRole = tuple[str, str]

_REPO_ROOT = Path(__file__).parents[1]


@dataclass
class _SphinxRecord:
    """What the `sphinx` renderer finds while a site is built."""

    lookups: dict[DocstringRole, RoleLookup] = field(default_factory=dict)
    """What it finds for each role of a docstring."""

    element_paths: set[str] = field(default_factory=set)
    """The dotted paths of the code elements in Sphinx's Python domain."""


@contextmanager
def _record_sphinx_lookups(monkeypatch: pytest.MonkeyPatch) -> Iterator[_SphinxRecord]:
    """Record what the `sphinx` renderer finds for the roles of docstrings while the block builds a site."""
    record = _SphinxRecord()
    look_up_role = DocstringRoles.look_up_role

    def record_lookup(
        transform: DocstringRoles, code: SphinxCode, domain: PythonDomain, node: addnodes.pending_xref
    ) -> tuple[RoleRef, RoleLookup] | None:
        looked_up = look_up_role(transform, code, domain, node)
        owner = DocstringRoles.find_owner(node)
        if looked_up is not None and owner is not None:
            record.lookups[owner, node.rawsource] = looked_up[1]
        record.element_paths = set(domain.objects)
        return looked_up

    monkeypatch.setattr(DocstringRoles, "look_up_role", record_lookup)
    yield record


def _find_holder(codebase: Codebase, dotted_path: str) -> griffe.Object | griffe.Alias:
    """Return the object whose docstring the code reference shows for an element of the code."""
    module = max((m for m in codebase.modules if f"{dotted_path}.".startswith(f"{m.path}.")), key=lambda m: len(m.path))
    rest = dotted_path.removeprefix(module.path).removeprefix(".")
    return Codebase.find_docstring_holder(module[rest] if rest else module)


def _list_griffe_roles(codebase: Codebase) -> set[DocstringRole]:
    """Return every role of the docstrings griffe reads, with the element whose docstring holds it."""
    roles: set[DocstringRole] = set()
    for module in codebase.modules:
        for obj in [module, *codebase.walk(module)]:
            holder = Codebase.find_docstring_holder(obj)
            for text in ParsedDocstring.parse(holder).iter_texts():
                links = MarkdownText(text, use_roles=True).extract_links()
                roles.update((holder.path, link.role_source) for link in links if link.role_source)
    return roles


def _look_up_with_griffe(codebase: Codebase, owner: str, role_source: str) -> RoleLookup:
    """Return what docspecsite's own lookup finds for a role of a docstring."""
    role = RoleRef.parse_source(role_source)
    assert role is not None, role_source
    return codebase.find_role_target(role, _find_holder(codebase, owner))


def _compare_readers(root: Path, record: _SphinxRecord) -> list[str]:
    """Return one line per difference between the two readers.

    A line names a role they resolve differently or that only one of them reads, or a code element only one holds.
    """
    codebase = Codebase.load(root, ProjectConfig.load(root))
    sphinx_lookups = record.lookups
    differences = [
        f"{owner}: {role}: only griffe reads it" for owner, role in _list_griffe_roles(codebase) - set(sphinx_lookups)
    ]
    differences += [f"{path}: only in Sphinx's Python domain" for path in record.element_paths - set(codebase.index)]
    differences += [f"{path}: only in griffe's index" for path in set(codebase.index) - record.element_paths]
    for (owner, role), sphinx_lookup in sorted(sphinx_lookups.items()):
        griffe_lookup = _look_up_with_griffe(codebase, owner, role)
        if sphinx_lookup.has_several_matches and griffe_lookup.has_several_matches:
            is_same = set(sphinx_lookup.matches) == set(griffe_lookup.matches)
        else:
            is_same = sphinx_lookup == griffe_lookup
        if not is_same:
            differences.append(f"{owner}: {role}: sphinx {sphinx_lookup} / griffe {griffe_lookup}")
    return sorted(differences)


def test_the_readers_agree_on_docspecsites_own_code(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with _record_sphinx_lookups(monkeypatch) as record:
        run_build(
            _REPO_ROOT,
            "HEAD",
            tmp_path / "site",
            include_worktree=True,
            parts=frozenset({Part.CODE}),
            renderer=SiteRendererName.SPHINX,
        )
    assert len(record.lookups) > 100
    assert _compare_readers(_REPO_ROOT, record) == []


_EXAMPLE_ROLES = [
    ":meth:`example.build.Report.__init__`",  # a class without an __init__ entry: the class
    ":meth:`example.build.FastBuilder.__init__`",  # an inherited __init__
    ":meth:`example.build.QuietBuilder.__init__`",  # an __init__ inherited from a private class
    ":meth:`example.build.FastBuilder.attempt`",  # an inherited member at the subclass's path
    ":meth:`.attempt`",  # the end of a dotted path: also the inherited member, with "project"
    ":meth:`example.build.BuildError.add_note`",  # a member of another package's class: not found
    ":meth:`example.build.SiteBuilder.attempt()`",  # a trailing "()"
    ":class:`.SiteBuilder`",  # several matches: the same set
    ":class:`.Shape`",  # a type alias, found by a class role
    ":data:`.Size`",  # a type alias written as annotated data: not found by a data role
    ":func:`example.extra.b_func`",  # a public function its module's __all__ leaves out
    ":meth:`example.extra.ExtraBuilder.attempt`",  # a member inherited from a base imported from another module
    ":class:`pathlib.Path`",  # another package's name
    ":mod:`build`",  # a module's last part without a leading dot: not found
]
"""Roles of the two-reader cases, one per build of the example package."""

_EXAMPLE_WIDGETS = (
    '"""Widgets."""\n\nfrom typing import TypeAlias\n\n\nclass SiteBuilder:\n    """Another builder."""\n\n\n'
    'type Shape = tuple[int, int]\n"""A shape."""\n\nSize: TypeAlias = int\n"""A size."""\n'
)
"""The example package's ``widgets`` module of the two-reader cases."""

_EXAMPLE_EXTRA = (
    '"""Extra."""\n\nfrom example.build import SiteBuilder\n\n__all__ = ["ExtraBuilder", "a_func"]\n\n\n'
    'def a_func() -> None:\n    """A."""\n\n\ndef b_func() -> None:\n    """B."""\n\n\n'
    'class ExtraBuilder(SiteBuilder):\n    """A builder of another module."""\n'
)
"""A module of the example package whose ``__all__`` leaves out a public function, with a class whose base is
imported from another module."""


@pytest.mark.parametrize("inherited_members", ["project", "none"])
@pytest.mark.parametrize("role", _EXAMPLE_ROLES)
def test_the_readers_agree_on_the_example_package(
    example_tree: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, role: str, inherited_members: str
) -> None:
    set_inherited_members(example_tree, inherited_members)
    write_example_ui(example_tree, role, _EXAMPLE_WIDGETS)
    (example_tree / "src/example/extra.py").write_text(_EXAMPLE_EXTRA, encoding="utf-8")
    write_doc(example_tree, "reference/code/index.md", "# Code\n")
    init_git_repo(example_tree)
    make_commit(example_tree, "init")
    with _record_sphinx_lookups(monkeypatch) as record, warnings.catch_warnings():
        # The warnings about the roles not found and with several matches are the site's, tested with it.
        warnings.simplefilter("ignore", DocspecsiteWarning)
        run_build(example_tree, "main", tmp_path / "site", renderer=SiteRendererName.SPHINX)
    assert ("example.ui", role) in record.lookups
    assert _compare_readers(example_tree, record) == []
