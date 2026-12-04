"""The `sphinx` renderer's tag, component and status index pages, made from the shared index entries.

Each page is made before Sphinx runs and handed to Sphinx as a generated page, which the page template draws in the
`internal` renderer's markup.

Docs: architecture/site/sphinx.md
"""

import html
import posixpath
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import partial
from typing import Self

from sphinx.application import Sphinx

from docspecsite.codeindex import CodeTarget
from docspecsite.indexes import IndexEntry, IndexGroup, SiteIndex
from docspecsite.urls import STATUS_PAGE, encode_href_path, make_doc_url, make_relative_url, make_sphinx_code_url

from .site import ChromeLink, SphinxSite


@dataclass(frozen=True)
class IndexItem:
    """An entry of an index page: a doc, with a link to its latest page."""

    entry: IndexEntry
    """The doc: its title is the link's text, then come a marker per status value and its summary."""

    href: str
    """Address of the doc's page, percent-encoded and relative to the index page."""


@dataclass(frozen=True)
class IndexSection:
    """A part of an index page: a group of the status board, or the whole listing of a tag or component page."""

    heading: str | None
    """The group's name, shown as its heading; None for a listing without a heading."""

    items: tuple[IndexItem, ...]
    """The entries listed, in listing order; empty for a section with subsections."""

    subsections: tuple[IndexSection, ...] = ()
    """The nested groups in their order, each with a heading one level deeper; empty for a listing."""


@dataclass(frozen=True)
class IndexPage:
    """An index page of the Sphinx build: a tag or component page, or the status board."""

    url: str
    """Site path of the page."""

    title: str
    """Title of the page, shown as its heading."""

    home: ChromeLink
    """The breadcrumb's link to the home page; its title as text when the home doc has no page."""

    status_href: str
    """Address of the status page, relative to the page."""

    sections: tuple[IndexSection, ...]
    """What the page lists, in order."""

    @property
    def pagename(self) -> str:
        """Sphinx's name of the page: its site path without ``.html``."""
        return posixpath.splitext(self.url)[0]


class SphinxIndexPages:
    """The index pages of one Sphinx build and the handler that hands them to Sphinx.

    The pages are made from the shared index entries.
    """

    # Sphinx
    TEMPLATE = "page.html"
    """Template the generated pages are drawn with: furo's page, with the index branch of docspecsite's chrome."""

    # Pages
    pages: list[IndexPage]
    """The pages made, in the order of :meth:`make_page_makers`; those that failed are left out."""

    # Arguments of __init__
    sphinx_site: SphinxSite
    """See :meth:`__init__`."""

    site_index: SiteIndex
    """See :meth:`__init__`."""

    def __init__(self, sphinx_site: SphinxSite, site_index: SiteIndex) -> None:
        """Make the index pages, each through the front's page guard under its site path.

        Args:
            sphinx_site: The doc pages of the build, which decide whether the home doc has a page.
            site_index: The entries the pages list and their grouping; each entry is a doc with a page.
        """
        self.sphinx_site = sphinx_site
        self.site_index = site_index
        attempt = sphinx_site.site.attempt
        self.pages = [page for url, make in self.make_page_makers().items() if (page := attempt(url, make)) is not None]

    @classmethod
    def for_site(cls, sphinx_site: SphinxSite) -> Self | None:
        """Return the index pages of a build; None without the docs part.

        Args:
            sphinx_site: The doc pages of the build.
        """
        site_index = sphinx_site.site.site_index
        if site_index is None:
            return None
        return cls(sphinx_site, site_index)

    @property
    def page_urls(self) -> frozenset[str]:
        """Site paths of the pages made."""
        return frozenset(page.url for page in self.pages)

    # --- pages ---

    def make_items(self, entries: Iterable[IndexEntry], page_url: str) -> tuple[IndexItem, ...]:
        """Return the items of entries in listing order, with links relative to a page.

        Args:
            entries: Docs to list, in any order.
            page_url: Site path of the index page holding the items.
        """
        return tuple(
            IndexItem(entry, make_relative_url(encode_href_path(self.make_entry_url(entry)), page_url))
            for entry in self.site_index.sort_entries(entries)
        )

    @staticmethod
    def make_entry_url(entry: IndexEntry) -> str:
        """Return the site path of an entry's page: a doc's latest page, or a code module's page.

        Args:
            entry: A doc or a code module listed on an index page.
        """
        return make_sphinx_code_url(CodeTarget(entry.path, None)) if entry.is_code_module else make_doc_url(entry.path)

    def make_sections(self, groups: Iterable[IndexGroup]) -> tuple[IndexSection, ...]:
        """Return the status board's sections of its groups, each with its subgroups' or its entries' own.

        Args:
            groups: Groups of the status board in their order.
        """
        return tuple(
            IndexSection(group.name, self.make_items(group.entries, STATUS_PAGE), self.make_sections(group.subgroups))
            for group in groups
        )

    def make_page(self, url: str, title: str, sections: tuple[IndexSection, ...]) -> IndexPage:
        """Return an index page.

        Args:
            url: Site path of the page.
            title: Title of the page.
            sections: What the page lists, in order.
        """
        sphinx_site = self.sphinx_site
        home_href = make_relative_url(make_doc_url(SphinxSite.ROOT_DOC), url) if sphinx_site.has_root_page else None
        return IndexPage(
            url=url,
            title=title,
            home=ChromeLink(self.site_index.site_title, home_href),
            status_href=make_relative_url(STATUS_PAGE, url),
            sections=sections,
        )

    def make_listing_page(self, url: str, title: str, entries: list[IndexEntry]) -> IndexPage:
        """Return a tag or component page: one listing without a heading.

        Args:
            url: Site path of the page.
            title: Title of the page.
            entries: Docs the page lists, in any order.
        """
        return self.make_page(url, title, (IndexSection(None, self.make_items(entries, url)),))

    def make_page_makers(self) -> dict[str, Callable[[], IndexPage]]:
        """Return how to make each index page, by site path: one per tag and component, and the status board."""
        site_index = self.site_index
        makers: dict[str, Callable[[], IndexPage]] = {
            page.url: partial(self.make_listing_page, page.url, page.title, page.entries)
            for page in site_index.list_listing_pages()
        }
        makers[STATUS_PAGE] = lambda: self.make_page(
            STATUS_PAGE, SiteIndex.STATUS_PAGE_TITLE, self.make_sections(site_index.group_status_board())
        )
        return makers

    # --- Sphinx handlers ---

    def connect(self, app: Sphinx) -> None:
        """Connect the handler that hands the pages to a Sphinx application, before it builds.

        Args:
            app: The application of this build.
        """
        app.connect("html-collect-pages", self.collect_pages)

    def collect_pages(self, app: Sphinx) -> Iterator[tuple[str, dict[str, object], str]]:
        """Give Sphinx each index page to write: its name, its template's context and its template.

        This is the ``html-collect-pages`` handler.

        The context's ``docspecsite_index`` holds the page; its ``title`` is HTML, as Sphinx gives it for a document.

        Args:
            app: The application; unused, given by the event.
        """
        for page in self.pages:
            yield page.pagename, {"title": html.escape(page.title), "docspecsite_index": page}, self.TEMPLATE
