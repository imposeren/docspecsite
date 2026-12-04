"""The index of the project's public code elements, their kinds and where their reference pages show them.

Docs: architecture/docs-tooling.md
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

type CodeIndex = Mapping[str, CodeTarget]
"""Every public code element, by full dotted path, to the place its reference page shows it.

It is looked up exactly, with no prefix or alias resolution.
"""


class CodeKind(StrEnum):
    """What kind of code element an element of the index is, as a role's kind table names it."""

    MODULE = "module"
    """A module or a package."""

    CLASS = "class"
    """A class, an exception included."""

    FUNCTION = "function"
    """A function of a module."""

    METHOD = "method"
    """A function of a class: a method, also a class or static method."""

    PROPERTY = "property"
    """A property of a class."""

    ATTRIBUTE = "attribute"
    """An attribute of a class."""

    DATA = "data"
    """A module-level attribute that is no type alias."""

    TYPE_ALIAS = "type alias"
    """A type alias: a ``type`` statement, or module data annotated as ``TypeAlias``."""


@dataclass(frozen=True)
class CodeTarget:
    """Place where a code element is shown in the code reference, and the element's kind."""

    module: str
    """Dotted path of the module whose page shows the element."""

    anchor: str | None
    """Anchor of the element on the module page, its full dotted path; None for the module itself."""

    kind: CodeKind = CodeKind.MODULE
    """What kind of element it is; a target without an anchor is a module."""
