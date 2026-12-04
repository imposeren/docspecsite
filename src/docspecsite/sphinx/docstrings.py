"""Markdown docstrings on the `sphinx` renderer: napoleon's Google-style sections, then one Markdown parse.

The Markdown parse runs inside autoapi's reStructuredText pages.

Docs: architecture/code-reference.md#code-reference-of-the-sphinx-renderer
Docs: architecture/site/sphinx.md#reliance-on-upstream-code
"""

import dataclasses
import itertools
from collections.abc import Iterator, Sequence
from typing import Any, ClassVar, Literal, cast, override
from urllib.parse import unquote

from autoapi.directives import AutoapiSummary
from docutils import nodes
from docutils.parsers.rst import roles
from docutils.parsers.rst.states import Inliner, RSTState
from docutils.utils import new_document
from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.field_list import parseNameMarker
from myst_parser.config.main import MdParserConfig
from myst_parser.mdit_to_docutils.base import token_line
from myst_parser.parsers.mdit import create_md_parser
from sphinx import addnodes
from sphinx.ext.napoleon import Config as NapoleonConfig
from sphinx.ext.napoleon.docstring import GoogleDocstring
from sphinx.util.docutils import SphinxDirective

from docspecsite.coderef import extract_summary_line
from docspecsite.links import parse_code_target
from docspecsite.roles import RoleRef, RoleRule

from .parser import DocspecsiteMystRenderer

# napoleon's kind of a docstring's element.
type NapoleonKind = Literal["module", "class", "exception", "function", "method"]
# An item of autosummary's table: the element's short name, its signature, its summary and its dotted path.
type SummaryItem = tuple[str, str, str, str]


class MarkdownDocstring(GoogleDocstring):
    """napoleon's Google-style conversion into Markdown: the supported sections are fields, as napoleon writes them.

    Each other section of the Google style becomes a field named :attr:`SECTION_FIELD` and the section's name, which
    :class:`MarkdownDirective` makes a definition-list item. A ``Returns:`` or ``Yields:`` section is a description
    only, and a module's ``Attributes:`` section is one field listing the attributes.

    The class overrides private methods of Sphinx 9.2's napoleon (``GoogleDocstring``), which a guard test pins;
    each override names its fallback.
    """

    # Labels
    MODULE_ATTRIBUTES_LABEL = "Variables"

    # Sections
    SECTION_FIELD = "docspecsite-section"
    """Name the field of a section that is not supported starts with, followed by a space and the section's name."""

    UNSUPPORTED_SECTIONS: ClassVar[tuple[str, ...]] = (
        "Attention",
        "Caution",
        "Danger",
        "Error",
        "Example",
        "Examples",
        "Hint",
        "Important",
        "Methods",
        "Note",
        "Notes",
        "References",
        "See Also",
        "Tip",
        "Todo",
        "Warning",
        "Warnings",
    )
    """The sections of the Google style the code reference does not support, which napoleon would make directives."""

    # napoleon
    CONFIG: ClassVar[NapoleonConfig] = NapoleonConfig(
        napoleon_numpy_docstring=False,
        napoleon_use_ivar=True,
        napoleon_custom_sections=list(UNSUPPORTED_SECTIONS),
    )
    """napoleon's settings: Google style only, a class's ``Attributes:`` as fields that Sphinx groups into a list,
    and every section that is not supported read as a custom section, which napoleon gives to
    ``_parse_custom_generic_section``."""

    @classmethod
    def convert_lines(cls, lines: list[str], kind: NapoleonKind, name: str) -> list[str]:
        """Return the lines of a docstring with its supported sections as fields and the others as section fields.

        Args:
            lines: The docstring's lines, without its ``Docs:`` lines.
            kind: napoleon's kind of the docstring's element, such as ``"module"`` or ``"method"``.
            name: The element's dotted path.
        """
        return cls(lines, cls.CONFIG, what=kind, name=name).lines()

    @override
    def _parse_custom_generic_section(self, section: str) -> list[str]:
        """Return a section that is not supported as a field of :attr:`SECTION_FIELD` and its name, with its text.

        Napoleon gives the section as a rubric line, an empty line and the section's dedented lines. Fallback: a
        pass of docspecsite's own that finds these sections before napoleon and puts them after the docstring's text.

        Args:
            section: The section's name as written.
        """
        rubric_lines = super()._parse_custom_generic_section(section)
        return ["", f":{self.SECTION_FIELD} {section.strip()}:", *MarkdownDirective.indent_lines(rubric_lines[1:])]

    @override
    def _consume_returns_section(self, preprocess_types: bool = False) -> list[tuple[str, str, list[str]]]:
        """Return a ``Returns:`` or ``Yields:`` section as one description without a type, so the signature's shows.

        napoleon would read the text before a colon on the section's first line as the type. Fallback: napoleon's own
        reading, where such a text replaces the signature's type.

        Args:
            preprocess_types: Unused: there is no type to convert; given by napoleon.
        """
        lines = self._dedent(self._consume_to_next_section())
        return [("", "", type(self)(lines, self._config).lines())] if lines else []

    @override
    def _parse_attributes_section(self, section: str) -> list[str]:
        """Return an ``Attributes:`` section: a class's as napoleon writes it, a module's as one field of all of them.

        Sphinx groups the attribute fields of a class's description into a list, but leaves those of a module's
        docstring as written. Fallback: a module's ``Attributes:`` section read as a section that is not supported.

        Args:
            section: The section's name as written.
        """
        if self._what != "module":
            return super()._parse_attributes_section(section)
        return self._format_fields(self.MODULE_ATTRIBUTES_LABEL, self._consume_fields())


class DocstringMystRenderer(DocspecsiteMystRenderer):
    """The docstring parse's renderer, which maps docspecsite's Markdown onto Sphinx's nodes.

    Each Python role becomes Sphinx's role of its name, a ``code:`` link its source, and a heading a rubric.

    It renders into a document of its own, which :meth:`parse_markdown` makes for a directive of a code page.
    """

    # Options
    INLINER_OPTION = "docspecsite_inliner"
    """Option of the markdown-it parser that gives the reStructuredText inliner the roles are run with."""

    # Rules
    FIELD_LIST_RULE = "fieldlist"
    """Name of mdit-py-plugins' field-list rule and of MyST's extension that adds it."""

    @classmethod
    def parse_markdown(cls, text: str, state: RSTState, line_offset: int) -> list[nodes.Node]:
        """Return the nodes of Markdown text read inside a reStructuredText page.

        The parser is the docs' MyST parser with docspecsite's role rule and MyST's field-list extension added, so
        the fields napoleon writes are a field list.

        This takes MyST-Parser 5.2.0's ``DocutilsRenderer.render_restructuredtext`` in reverse, and runs MyST's
        ``render``, ``setup_render`` and ``_render_finalise`` on a document of its own; a guard test pins them.
        Fallback: docstrings read as reStructuredText, with Sphinx's ``default_role`` set so that single backticks
        are code; Markdown lists, links and fenced code blocks in docstrings are then no longer shown as Markdown.

        Args:
            text: The Markdown text.
            state: The reStructuredText state of the directive or table the text is in; its document is the page.
            line_offset: 0-based line of the page that the text's first line is on, so warnings name the page's line.
        """
        document = state.document
        page_config: MdParserConfig = document.settings.env.myst_config
        extensions = {*page_config.enable_extensions, cls.FIELD_LIST_RULE}
        config = dataclasses.replace(page_config, enable_extensions=extensions)
        md = create_md_parser(config, cls).use(RoleRule.install).use(cls.require_space_after_field_name)
        # A document of its own that shares the page's settings and reporter, with the text moved down to its line.
        text_document = new_document(document["source"], document.settings)
        text_document.reporter = document.reporter
        md.options["document"] = text_document
        md.options[cls.INLINER_OPTION] = state.inliner
        md.render("\n" * line_offset + text)
        return list(text_document.children)

    @staticmethod
    def require_space_after_field_name(md: MarkdownIt) -> None:
        """Make the field-list rule of a parser read a field only where a space or the line's end follows its name.

        That is the field of reStructuredText, which napoleon writes; a line that starts with a role, such as
        ``:class:`Report` is made``, is then text with a role. A markdown-it plugin.

        The rule's function is read from markdown-it 4.3's ``Ruler.__rules__``, its only access to it, and the name is
        read with mdit-py-plugins 0.7.0's ``parseNameMarker``; a guard test pins both and the rule. Fallback: a copy of
        the field-list rule with the space required, pinned and tested.

        Args:
            md: Parser with mdit-py-plugins' field-list rule.
        """
        rule_name = DocstringMystRenderer.FIELD_LIST_RULE
        field_list_rule = next(rule for rule in md.block.ruler.__rules__ if rule.name == rule_name)
        read_field_list = field_list_rule.fn

        def read_field_list_with_space(state: StateBlock, start_line: int, end_line: int, silent: bool) -> bool:
            # parseNameMarker gives the position after the name's closing colon, or -1 when there is no name.
            name_end_pos, _ = parseNameMarker(state, start_line)
            if 0 <= name_end_pos < state.eMarks[start_line] and not state.src[name_end_pos].isspace():
                return False
            return read_field_list(state, start_line, end_line, silent)

        md.block.ruler.at(rule_name, read_field_list_with_space, {"alt": field_list_rule.alt})

    @override
    def render_heading(self, token: SyntaxTreeNode) -> None:
        """Render a heading as a rubric: a title line in the element's description, without a section or an id.

        Args:
            token: The heading's token.
        """
        rubric = nodes.rubric(token.content, "")
        self.add_line_and_source_path(rubric, token)
        with self.current_node_context(rubric, append=True):
            self.render_children(token)

    @override
    def render_link(self, token: SyntaxTreeNode) -> None:
        """Render a Python role as Sphinx's role of its name, a ``code:`` link as written, and other links as MyST does.

        Args:
            token: The link's token; a role's carries the role in its ``meta``, as
                :class:`~docspecsite.roles.RoleRule` writes it.
        """
        role: RoleRef | None = token.meta.get(RoleRule.ROLE_META_KEY)
        href = str(token.attrGet("href") or "")
        if role is not None:
            self.render_role(token, role)
        elif parse_code_target(unquote(href)) is not None:
            is_autolink = token.markup == "autolink"
            self.current_node.append(nodes.Text("<" if is_autolink else "["))
            self.render_children(token)
            self.current_node.append(nodes.Text(">" if is_autolink else f"]({href})"))
        else:
            super().render_link(token)

    def render_role(self, token: SyntaxTreeNode, role: RoleRef) -> None:
        """Render a Python role through Sphinx's role of its name, as in reStructuredText.

        The line is read with MyST-Parser 5.2.0's ``token_line``, which a guard test pins. Fallback: the line of the
        token's ``map``, read here.

        Args:
            token: The role's token, which holds the role as written and gives its line.
            role: The role.
        """
        name = role.name.value
        role_source: str = token.meta[RoleRule.SOURCE_META_KEY]
        line_number = token_line(token, 0)
        inliner: Inliner = self.md_options[self.INLINER_OPTION]
        language_module = cast(Any, self.language_module_rst)  # a module of docutils' languages, as roles.role needs
        role_function, lookup_messages = roles.role(name, language_module, line_number, self.reporter)
        if role_function is None:
            raise ValueError(f"Sphinx has no role {name!r}")
        role_nodes, role_messages = role_function(name, role_source, role.content, line_number, inliner, {}, [])
        self.current_node.extend([*lookup_messages, *role_nodes, *role_messages])


class MarkdownDirective(SphinxDirective):
    """The directive that reads a docstring's Markdown, each section that is not supported as a definition list."""

    # Names
    NAME = "docspecsite-markdown"
    """The directive's name."""

    # Pages
    INDENT = "   "
    """Indentation of the directive's content and of a section field's text."""

    # docutils
    has_content = True

    @classmethod
    def indent_lines(cls, lines: Sequence[str]) -> list[str]:
        """Return lines indented by :attr:`INDENT`, with empty and blank lines left empty.

        Args:
            lines: The lines.
        """
        return [f"{cls.INDENT}{line}" if line.strip() else "" for line in lines]

    @classmethod
    def wrap_lines(cls, lines: Sequence[str]) -> list[str]:
        """Return the reStructuredText lines of the directive around a docstring's lines; none for a blank docstring.

        Args:
            lines: The lines napoleon gives, or the lines of a docstring as written.
        """
        if not any(line.strip() for line in lines):
            return []
        return [f".. {cls.NAME}::", "", *cls.indent_lines(lines), ""]

    @override
    def run(self) -> list[nodes.Node]:
        """Return the content's nodes, each field of a section that is not supported made a definition list."""
        content = nodes.Element(
            "", *DocstringMystRenderer.parse_markdown("\n".join(self.content), self.state, self.content_offset)
        )
        for field_list in list(content.findall(nodes.field_list)):
            if any(self.read_section_name(field) is not None for field in field_list.children):
                # Not replace_self, which would give the first new node the field list's classes.
                parent = cast(nodes.Element, field_list.parent)
                index = parent.index(field_list)
                parent[index : index + 1] = list(self.split_field_list(field_list))
        return content.children

    @staticmethod
    def read_section_name(field: nodes.Node) -> str | None:
        """Return the name of the section that is not supported a field holds, or None for another field.

        Args:
            field: A field of a field list.
        """
        prefix = f"{MarkdownDocstring.SECTION_FIELD} "
        name = cast(nodes.Element, field)[0].astext()
        return name.removeprefix(prefix) if name.startswith(prefix) else None

    @classmethod
    def split_field_list(cls, field_list: nodes.field_list) -> Iterator[nodes.Element]:
        """Yield a field list's fields in order: each section as a definition list, the other fields as field lists.

        Args:
            field_list: A field list holding fields of sections that are not supported.
        """
        for section_name, fields in itertools.groupby(list(field_list.children), key=cls.read_section_name):
            if section_name is None:
                other_fields = field_list.copy()
                other_fields.extend(fields)
                yield other_fields
                continue
            for field in fields:
                body = cast(nodes.Element, cast(nodes.Element, field)[1])
                term = nodes.term(section_name, section_name)
                item = nodes.definition_list_item("", term, nodes.definition("", *body.children))
                yield nodes.definition_list("", item)


class MarkdownSummary(AutoapiSummary):
    """autoapi's summary table, with each element's summary the first line of its docstring as written, as Markdown.

    It wraps sphinx-autoapi 3.9.0's ``AutoapiSummary.get_items``, reads the raw docstring from the ``doc`` key of
    autoapi's object data, and fills in the cells of Sphinx 9.2's ``Autosummary.get_table``; a guard test pins them.
    Fallback: autoapi's own summary table, with each summary read as reStructuredText.
    """

    # Names
    NAME = "autoapisummary"
    """autoapi's directive of a code page's summary tables, which this class replaces."""

    # Nodes
    SUMMARY_KEY = "docspecsite_summary"
    """Key of a cross-reference made from a summary, whose problems the element's own description reports."""

    @override
    def get_items(self, names: list[str]) -> list[SummaryItem]:
        """Return the table's items, each with the first line of the element's docstring as written as its summary.

        Args:
            names: The dotted paths of the elements the table lists.
        """
        objects = self.env.autoapi_all_objects  # pyrefly: ignore[missing-attribute]
        return [
            (short_name, signature, extract_summary_line(objects[dotted_path].obj["doc"]), dotted_path)
            for short_name, signature, _, dotted_path in super().get_items(names)
        ]

    @override
    def get_table(self, items: list[tuple[str, str | None, str, str]]) -> list[nodes.Node]:
        """Return autosummary's table, with each summary read as Markdown instead of reStructuredText.

        A cross-reference of a summary is marked with :attr:`SUMMARY_KEY`, and a link to a doc is its text, so the
        problems of a summary are reported once, at the element's own description. A summary whose first block is
        not text, such as a list, is shown as its text.

        Args:
            items: The table's items, from :meth:`get_items`.
        """
        table_nodes = super().get_table(
            [(short_name, signature, "", dotted_path) for short_name, signature, _, dotted_path in items]
        )
        rows = [row for table in table_nodes for row in table.findall(nodes.row)]
        for row, (_, _, summary, _) in zip(rows, items, strict=True):
            summary_nodes = DocstringMystRenderer.parse_markdown(summary, self.state, self.lineno - 1)
            if not summary_nodes:
                continue
            first_block = summary_nodes[0]
            shown = (
                list(first_block.children)
                if isinstance(first_block, nodes.TextElement)
                else [nodes.Text(first_block.astext())]
            )
            # The summary's cell, which autosummary gives one paragraph.
            summary_paragraph = cast(nodes.Element, cast(nodes.Element, row[1])[0])
            summary_paragraph.extend(shown)
            for xref in list(summary_paragraph.findall(addnodes.pending_xref)):
                if xref.get("refdomain") == "py":
                    xref[self.SUMMARY_KEY] = True
                else:
                    xref.replace_self(xref.children)
        return table_nodes
