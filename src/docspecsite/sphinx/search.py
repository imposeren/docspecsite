"""The HTML builder of the `sphinx` renderer, which keeps the versions it parses out of the search index.

Docs: architecture/site/sphinx.md
"""

from typing import override

from docutils import nodes
from sphinx.builders.html import StandaloneHTMLBuilder

from .site import PAGE_EVENT, SphinxPage


class DocspecsiteHTMLBuilder(StandaloneHTMLBuilder):
    """Sphinx's HTML builder, feeding no version source to the search index: neither its words, title nor file name."""

    @override
    def index_page(self, pagename: str, doctree: nodes.document, title: str) -> None:
        """Add a page to the search index, unless it is a version source's, found through the page event.

        It overrides Sphinx 9.2's ``StandaloneHTMLBuilder.index_page``, which Sphinx does not document as an
        interface; a guard test pins it. Fallback: the version docnames pruned from the builder's ``IndexBuilder``
        before it is dumped.

        Args:
            pagename: Sphinx's name of the page.
            doctree: The page's document.
            title: The page's title.
        """
        page: SphinxPage | None = self.events.emit_firstresult(PAGE_EVENT, pagename)
        if page is not None and page.is_version_source:
            return
        super().index_page(pagename, doctree, title)
