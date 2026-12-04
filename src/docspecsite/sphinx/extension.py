"""docspecsite's Sphinx extension: MyST-Parser with docspecsite's parser, its HTML builder, and the page event.

The pages of a build and the handlers that place them come from :class:`~docspecsite.sphinx.site.SphinxSite`,
:class:`~docspecsite.sphinx.code.SphinxCode` and :class:`~docspecsite.sphinx.archive.SphinxArchive`, which the renderer
connects to the application of each build.

Docs: architecture/site/sphinx.md
"""

from sphinx.application import Sphinx
from sphinx.util.typing import ExtensionMetadata

from docspecsite import __version__

from .parser import DocspecsiteMystParser
from .search import DocspecsiteHTMLBuilder
from .site import PAGE_EVENT


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set the extension up: MyST-Parser with docspecsite's parser, the HTML builder, and the page event.

    The HTML builder keeps the versions out of the search index.

    Args:
        app: The application being set up.
    """
    app.setup_extension("myst_parser")
    app.add_source_parser(DocspecsiteMystParser, override=True)
    app.add_builder(DocspecsiteHTMLBuilder, override=True)
    app.add_event(PAGE_EVENT)
    # The pages of a build live outside Sphinx's environment, which a parallel read would not share.
    return {"version": __version__, "parallel_read_safe": False, "parallel_write_safe": True}
