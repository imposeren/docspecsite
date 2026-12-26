"""The Markdown parser of the `sphinx` renderer: MyST-Parser's, with docspecsite's links, images and fences.

Docs: architecture/site/sphinx.md
Docs: architecture/site/sphinx.md#reliance-on-upstream-code
"""

from functools import cached_property
from html import escape
from typing import assert_never, override
from urllib.parse import unquote

from docutils import nodes
from markdown_it.tree import SyntaxTreeNode
from myst_parser.config.main import MdParserConfig, TopmatterReadError, merge_file_level, read_topmatter
from myst_parser.mdit_to_docutils.base import token_line
from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer
from myst_parser.parsers.mdit import create_md_parser
from myst_parser.parsers.sphinx_ import MystParser
from myst_parser.warnings_ import MystWarnings, create_warning
from sphinx import addnodes

from docspecsite.markdown import HtmlRenderer

from .site import CODE_LINK_KEY, PAGE_EVENT, LinkKind, PlacedLink, SphinxPage


class DocspecsiteMystRenderer(SphinxRenderer):
    """MyST's Sphinx renderer, placing each link and image where docspecsite resolved it, and every fence as code.

    It overrides and calls methods of MyST-Parser 5.2.0's ``DocutilsRenderer`` (``render_link``, ``render_link_url``,
    ``render_link_anchor``, ``render_image``, ``render_fence``, ``create_highlighted_code_block``) and its
    ``token_line``, which MyST does not document as an interface; a guard test pins them, and each method that relies on
    them names its fallback.

    The links of a page come from the page's :class:`~docspecsite.sphinx.site.SphinxPage`, which the renderer asks
    for through the :data:`~docspecsite.sphinx.site.PAGE_EVENT` event; a link the page does not know, and every link of
    a source that is not a docspecsite page, is MyST's own.
    """

    # Values
    CODE_LANGUAGE = "none"
    """Highlighting language of a fence MyST would read as a directive: none, so Sphinx gives no lexer warning."""

    @cached_property
    def page(self) -> SphinxPage | None:
        """The docspecsite page being parsed, or None when the source is not one."""
        page: SphinxPage | None = self.sphinx_env.events.emit_firstresult(PAGE_EVENT, self.sphinx_env.docname)
        return page

    def find_placed_link(self, href: str) -> PlacedLink | None:
        """Return where a link or image target of the page goes, or None when docspecsite did not resolve it.

        Args:
            href: The target as markdown-it gives it, percent-encoded.
        """
        if self.page is None:
            return None
        return self.page.links_by_href.get(unquote(href))

    @override
    def render_link(self, token: SyntaxTreeNode) -> None:
        """Render a link where docspecsite resolved it, followed by its markers.

        A link to a doc goes through MyST's own link to the doc's source, so its anchor is checked; a link to a copied
        file or a URL is a plain reference; a bare anchor is MyST's; a link without a target is its text. Fallback:
        the placed targets written into the text of the source tree, so MyST's own link rendering reads them.

        Args:
            token: The link's token; its ``href`` is replaced by the placed one.
        """
        placed_link = self.find_placed_link(str(token.attrGet("href") or ""))
        if placed_link is None:
            super().render_link(token)
            return
        match placed_link.kind:
            case LinkKind.SOURCE:
                token.attrs["href"] = HtmlRenderer.quote_href(placed_link.href)
                super().render_link(token)
            case LinkKind.URL:
                token.attrs["href"] = HtmlRenderer.quote_href(placed_link.href)
                self.render_link_url(token)
            case LinkKind.ANCHOR:
                self.render_link_anchor(token, placed_link.href)
            case LinkKind.CODE:
                self.render_code_link(token, placed_link.href)
            case LinkKind.TEXT:
                self.render_link_text(token, use_code_style=placed_link.use_code_style)
            case _:
                assert_never(placed_link.kind)
        if placed_link.markers:
            self.current_node.append(
                nodes.raw("", HtmlRenderer.render_markers_html(placed_link.markers), format="html")
            )

    def render_code_link(self, token: SyntaxTreeNode, dotted_path: str) -> None:
        """Render a ``code:`` link as a cross-reference of the Python domain to its code element.

        Sphinx 9.2's resolver keeps the reference's first child as its content, which a guard test pins. Fallback: the
        link's text as one text node, without its code style.

        Args:
            token: The link's token; its content is the reference's text.
            dotted_path: Full dotted path of the code element.
        """
        xref = addnodes.pending_xref(
            "", refdomain="py", reftype="obj", reftarget=dotted_path, refexplicit=True, refdoc=self.sphinx_env.docname
        )
        xref[CODE_LINK_KEY] = True
        self.add_line_and_source_path(xref, token)
        # Sphinx's resolver keeps the first child as the reference's content, so the text is one node.
        with self.current_node_context(xref, append=True), self.current_node_context(nodes.inline(), append=True):
            self.render_children(token)

    def render_link_text(self, token: SyntaxTreeNode, *, use_code_style: bool) -> None:
        """Render the content of a link without a target, in code style when asked.

        Args:
            token: The link's token.
            use_code_style: Show the content as code, unless it is one code span already.
        """
        children = token.children or []
        if use_code_style and not (len(children) == 1 and children[0].type == "code_inline"):
            with self.current_node_context(nodes.literal(), append=True):
                self.render_children(token)
        else:
            self.render_children(token)

    @override
    def render_image(self, token: SyntaxTreeNode) -> None:
        """Render an embedded image that docspecsite resolved as an HTML image at its placed address.

        Sphinx would collect a local image into ``_images/``; as an HTML element it points at the site's copy of the
        file at the file's own path, at the web address of an image in a listed sibling repo, or at its target as
        written when that is not found. Fallback: Sphinx's own collection of images, with ``_images/`` added to the
        output layout and to the reserved paths.

        Args:
            token: The image's token.
        """
        source = str(token.attrGet("src") or "")
        placed_link = self.find_placed_link(source)
        if placed_link is None or placed_link.kind is LinkKind.SOURCE:
            super().render_image(token)
            return
        address = placed_link.href if placed_link.kind is LinkKind.URL else source
        title = token.attrGet("title")
        title_html = f' title="{escape(str(title))}"' if title else ""
        alt = escape(self.renderInlineAsText(token.children or []))
        src = escape(HtmlRenderer.quote_href(address))
        image = nodes.raw("", f'<img src="{src}" alt="{alt}"{title_html}>', format="html")
        self.add_line_and_source_path(image, token)
        self.current_node.append(image)

    @override
    def render_fence(self, token: SyntaxTreeNode) -> None:
        """Render a fenced code block; one whose info starts with ``{``, a directive for MyST, stays code too.

        Fallback: a pinned, tested patch of MyST's fence rendering.

        Args:
            token: The fence's token.
        """
        info = (token.info or "").strip()
        if not info.startswith("{"):
            super().render_fence(token)
            return
        node = self.create_highlighted_code_block(
            token.content,
            self.CODE_LANGUAGE,
            source=self.document["source"],
            line=token_line(token, 0) or None,
        )
        self.current_node.append(node)


class DocspecsiteMystParser(MystParser):
    """MyST's parser, rendering with :class:`DocspecsiteMystRenderer`."""

    @override
    def parse(self, inputstring: str, document: nodes.document) -> None:
        """Parse a source into a document as MyST-Parser 5.2.0's ``MystParser.parse`` does, with docspecsite's renderer.

        Fallback: MyST's renderer class replaced in its module by a pinned, tested patch, so MyST's own parse renders
        with docspecsite's renderer.

        Args:
            inputstring: The source text.
            document: The document the parsed nodes are added to.
        """
        # MyST names its renderer class inside this method, so the method is its body with the renderer replaced; a
        # test fails when upstream's body changes.
        config: MdParserConfig = document.settings.env.myst_config
        try:
            topmatter = read_topmatter(inputstring)
        except TopmatterReadError:
            pass  # MyST reports it during the render
        else:
            if topmatter:

                def add_warning(wtype: MystWarnings, msg: str) -> None:
                    create_warning(document, msg, wtype, line=1, append_to=document)

                config = merge_file_level(config, topmatter, add_warning)
        parser = create_md_parser(config, DocspecsiteMystRenderer)
        parser.options["document"] = document
        parser.render(inputstring)
