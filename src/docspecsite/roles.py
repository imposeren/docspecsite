"""Sphinx's Python roles in docstrings, such as ``:meth:``, read by the Markdown parser.

A role becomes a link around a code span whose target is the role's content under :attr:`RoleRef.SCHEME`; the
code reference resolves it later, with the docstring's object as context.

Docs: architecture/docs-tooling.md
"""

import re
from dataclasses import dataclass
from enum import StrEnum, nonmember
from types import MappingProxyType
from typing import ClassVar, Self
from urllib.parse import quote

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

from .codeindex import CodeKind


class RoleName(StrEnum):
    """The name of a Python role that becomes a link, as written after ``:`` or ``:py:``."""

    KIND_STEPS = nonmember(
        MappingProxyType(
            {
                "mod": (frozenset({CodeKind.MODULE}),),
                "class": (
                    frozenset({CodeKind.CLASS, CodeKind.TYPE_ALIAS}),
                    frozenset({CodeKind.DATA}),
                    frozenset({CodeKind.ATTRIBUTE, CodeKind.PROPERTY}),
                ),
                "func": (frozenset({CodeKind.FUNCTION}),),
                "meth": (frozenset({CodeKind.METHOD}), frozenset({CodeKind.PROPERTY})),
                "attr": (frozenset({CodeKind.ATTRIBUTE, CodeKind.PROPERTY}), frozenset({CodeKind.METHOD})),
                "data": (frozenset({CodeKind.DATA}),),
                "exc": (frozenset({CodeKind.CLASS}),),
                "obj": (frozenset(CodeKind),),
            }
        )
    )
    """The kinds each role finds, then its "or else" kinds, by role name; see :attr:`kind_steps`."""

    MOD = "mod"
    """``:mod:``, a module."""

    CLASS = "class"
    """``:class:``, a class, an exception or a type alias."""

    FUNC = "func"
    """``:func:``, a function of a module."""

    METH = "meth"
    """``:meth:``, a method."""

    ATTR = "attr"
    """``:attr:``, an attribute or a property of a class."""

    DATA = "data"
    """``:data:``, module data."""

    EXC = "exc"
    """``:exc:``, an exception."""

    OBJ = "obj"
    """``:obj:``, any element."""

    @property
    def kind_steps(self) -> tuple[frozenset[CodeKind], ...]:
        """The kinds of element the role finds, then each set of kinds tried after them ("or else"), in order.

        These are Sphinx 9.2's ``object_types`` of the role and the fallbacks of its ``resolve_xref``.
        """
        return RoleName.KIND_STEPS[self.value]


@dataclass(frozen=True)
class RoleRef:
    """What a role's content says: the target it refers to and how its link text is chosen."""

    # Constants
    CALL_SUFFIX: ClassVar[str] = "()"
    """End of a role target that Sphinx's Python domain leaves out when it looks the target up."""

    SCHEME: ClassVar[str] = "role:"
    """Scheme of the link a role becomes; the rest of the link's target is the role's name, ``:`` and its content,
    percent-encoded."""

    TITLED_TARGET: ClassVar[re.Pattern[str]] = re.compile(r"^(?P<title>.*?)\s*<(?P<target>[^<>]+)>$", re.DOTALL)
    """A role's content in the ``Text <target>`` form."""

    # Fields
    name: RoleName
    """The role's name, which gives the kinds of element it finds."""

    content: str
    """The role's content as written between its backticks."""

    target: str
    """Dotted path of the target as written, without ``~``; a leading ``.`` makes it relative to the docstring."""

    title: str | None
    """Text given in the ``Text <target>`` form, or None."""

    show_last_part: bool
    """Whether the target was written with ``~``, so that only the last part of its path is shown."""

    @classmethod
    def parse(cls, name: RoleName, content: str) -> Self:
        """Read a role.

        Args:
            name: The role's name, kept on the ref to give the kinds its target finds.
            content: Text between the role's backticks: a target such as ``~.attempt``, optionally in the
                ``Text <target>`` form.
        """
        titled = cls.TITLED_TARGET.match(content)
        title, target = (titled["title"], titled["target"]) if titled and titled["title"] else (None, content)
        target = target.strip()
        return cls(name, content, target.removeprefix("~"), title, target.startswith("~"))

    @classmethod
    def parse_source(cls, source: str) -> Self | None:
        """Read a role as written, such as `` :meth:`.attempt` ``; None when it is no Python role.

        Args:
            source: The role's name between colons, optionally after ``:py``, then its content in backticks.
        """
        role_start = RoleRule.ROLE_START.match(source)
        if role_start is None or role_start[1] not in RoleName:
            return None
        return cls.parse(RoleName(role_start[1]), source[role_start.end() :].strip("`"))

    @classmethod
    def parse_href(cls, href: str) -> Self | None:
        """Read the role a link's target stands for; None when the target is no Python role's link.

        Args:
            href: Percent-decoded target of a link: :attr:`SCHEME`, the role's name, ``:`` and its content, as
                :meth:`make_href` writes it.
        """
        if not href.startswith(cls.SCHEME):
            return None
        name, _, content = href[len(cls.SCHEME) :].partition(":")
        if name not in RoleName:
            return None  # a link written as such in a docstring, which no role became
        return cls.parse(RoleName(name), content)

    @classmethod
    def make_href(cls, name: RoleName, content: str) -> str:
        """Return the percent-encoded target of the link a role becomes.

        Args:
            name: The role's name, written before its content.
            content: The text between the role's backticks, percent-encoded into the target.
        """
        return f"{cls.SCHEME}{name}:{quote(content, safe='')}"

    @property
    def internal_text(self) -> str:
        """The role's text on the ``internal`` renderer: its title, else its target, only its last part after ``~``.

        Docs: behavior/code-reference.md
        """
        if self.title is not None:
            return self.title
        return self.target.rpartition(".")[2] if self.show_last_part else self.target

    @property
    def sphinx_text(self) -> str:
        """The text of the role on the ``sphinx`` renderer, as Sphinx writes it for a target it does not find.

        Its title, else its target without a leading ``.`` and without a trailing :attr:`CALL_SUFFIX`, only its last
        part after ``~``, followed by :attr:`CALL_SUFFIX` for :attr:`RoleName.FUNC` and :attr:`RoleName.METH`.

        Docs: behavior/code-reference.md
        """
        if self.title is not None:
            return self.title
        target = self.target.removesuffix(self.CALL_SUFFIX)
        text = target.rpartition(".")[2] if self.show_last_part else target.removeprefix(".")
        return f"{text}{self.CALL_SUFFIX}" if self.name in {RoleName.FUNC, RoleName.METH} else text

    def make_link_text(self, dotted_path: str) -> str:
        """Return the link text of the role once its target is found.

        Args:
            dotted_path: Full dotted path of the code element the target leads to.
        """
        if self.title is not None:
            return self.title
        return dotted_path.rpartition(".")[2] if self.show_last_part else dotted_path


class RoleRule:
    """The inline rule of markdown-it, ``sphinx_role``, that reads Python roles as links around a code span."""

    # Constants
    BACKTICK_RUN: ClassVar[re.Pattern[str]] = re.compile("`+")
    """A run of backticks, the delimiter of a role's content as of a code span."""

    ROLE_META_KEY: ClassVar[str] = "role"
    """Key of a role's link token's ``meta`` holding the role, a :class:`RoleRef`."""

    ROLE_START: ClassVar[re.Pattern[str]] = re.compile(r":(?:py:)?([a-z]+):(?=`)")
    """The start of a role, ``:name:`` or ``:py:name:`` right before a backtick; the group is the role's name."""

    RULE_NAME: ClassVar[str] = "sphinx_role"
    """Name of the rule in the parser's inline rules."""

    SOURCE_META_KEY: ClassVar[str] = "role_source"
    """Key of a role's link token's ``meta`` holding the role as written."""

    @staticmethod
    def install(md: MarkdownIt) -> None:
        """Make a parser read Python roles, before it reads code spans; a markdown-it plugin.

        Args:
            md: Parser that gets the rule.
        """
        md.inline.ruler.before("backticks", RoleRule.RULE_NAME, RoleRule.parse)

    @staticmethod
    def parse(state: StateInline, silent: bool) -> bool:
        """Read a Python role at the parser's position, as markdown-it calls an inline rule.

        A role is ``:name:`` or ``:py:name:`` with a name of :class:`RoleName`, directly followed by content in
        backticks closed by a run of as many backticks. Inside a link's text a role is left as written, since links do
        not nest.

        Args:
            state: Inline parser state; on a match its position moves past the role and, unless ``silent``, a link is
                pushed whose href is what :meth:`RoleRef.make_href` gives for the role and whose ``meta`` holds the
                role and the role as written (:attr:`ROLE_META_KEY`, :attr:`SOURCE_META_KEY`), around a code span of
                :attr:`RoleRef.internal_text`.
            silent: Only check for a role, as markdown-it does when it validates a construct, without pushing tokens.

        Returns:
            Whether a role was read.
        """
        if state.linkLevel > 0:
            return False
        role_start = RoleRule.ROLE_START.match(state.src, state.pos, state.posMax)
        if role_start is None or role_start[1] not in RoleName:
            return False
        opening_run = RoleRule.BACKTICK_RUN.match(state.src, role_start.end(), state.posMax)
        if opening_run is None:
            return False
        closing_run = next(
            (
                run
                for run in RoleRule.BACKTICK_RUN.finditer(state.src, opening_run.end(), state.posMax)
                if len(run[0]) == len(opening_run[0])
            ),
            None,
        )
        if closing_run is None:
            return False
        content = state.src[opening_run.end() : closing_run.start()].replace("\n", " ").strip()
        if not content:
            return False
        if not silent:
            role = RoleRef.parse(RoleName(role_start[1]), content)
            link_open = state.push("link_open", "a", 1)
            link_open.attrs = {"href": RoleRef.make_href(role.name, content)}
            link_open.meta = {
                RoleRule.ROLE_META_KEY: role,
                RoleRule.SOURCE_META_KEY: state.src[state.pos : closing_run.end()],
            }
            code_inline = state.push("code_inline", "code", 0)
            code_inline.markup = opening_run[0]
            code_inline.content = role.internal_text
            state.push("link_close", "a", -1)
        state.pos = closing_run.end()
        return True
