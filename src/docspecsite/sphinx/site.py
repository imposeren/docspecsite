"""The `sphinx` renderer's pages of one build, and the extension's handlers that place them on Sphinx's pages.

Every link of a page and its chrome (breadcrumb, badges, panels, redirect notice) are resolved here before Sphinx
runs, so no resolver warning is issued inside Sphinx; the handlers only place the results.

Docs: architecture/site/sphinx.md
Docs: architecture/site/archive-pages.md#archive-pages
Docs: architecture/site/index.md#page-anatomy
"""

import posixpath
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import cached_property, partial
from pathlib import Path
from typing import Literal, assert_never, override

from docutils import nodes
from sphinx import addnodes
from sphinx.application import Sphinx

from docspecsite.docs import DOC_SUFFIX, DocStatus, find_redirect_label, is_redirect, make_string_tuple
from docspecsite.history import History, Version
from docspecsite.links import FrontMatterPath, list_front_matter_paths
from docspecsite.markdown import BodyRenderer, MarkdownText, Marker
from docspecsite.rules import CODE_LINKS_OPTION
from docspecsite.site_renderers import PreparedSite
from docspecsite.sitedocs import OldBanner, SiteDocs
from docspecsite.urls import (
    CODE_INDEX_DOC,
    STATUS_PAGE,
    CodeElementTarget,
    DocTarget,
    FileTarget,
    LinkTarget,
    PageLinks,
    ResolvedLink,
    UrlTarget,
    encode_href_path,
    is_usable_tag,
    list_index_paths_above,
    make_component_url,
    make_diff_url,
    make_doc_url,
    make_relative_url,
    make_tag_url,
    make_version_url,
    make_versions_dir,
)

PAGE_EVENT = "docspecsite-page"
"""Sphinx event that gives the :class:`SphinxPage` of a docname, or None for a source that is not a docspecsite page."""

CODE_LINK_KEY = "docspecsite_code_link"
"""Attribute of a cross-reference node that a ``code:`` link of a doc became; a role's node has none."""


class LinkKind(StrEnum):
    """How a link of a doc is placed on its Sphinx page."""

    SOURCE = "source"
    """A link to another doc's source in the source tree, which MyST turns into a link to its page and checks."""

    URL = "url"
    """A plain reference to a URL: a copied file relative to the page, or a web address."""

    ANCHOR = "anchor"
    """A link to a heading of the same page, which MyST checks."""

    CODE = "code"
    """A cross-reference of the Python domain to a code element of the code reference, by its dotted path."""

    TEXT = "text"
    """No link: the link's text."""


@dataclass(frozen=True)
class PlacedLink:
    """Where a link of a doc goes on its Sphinx page, with the markers shown after it."""

    kind: LinkKind
    """How the link is placed."""

    href: str = ""
    """The source path, URL, ``#anchor`` or code element's dotted path the link goes to; empty for a link that is
    text."""

    markers: tuple[Marker, ...] = ()
    """Labels shown after the link."""

    use_code_style: bool = False
    """Whether a link placed as text is shown as code."""


@dataclass(frozen=True)
class ChromeLink:
    """A link in a page's chrome: breadcrumb, badges, panels and the redirect notice."""

    title: str
    """Text of the link."""

    href: str | None
    """Address of the link, relative to the page; None shows the title as text."""

    markers: tuple[Marker, ...] = ()
    """Labels shown after the link."""


@dataclass(frozen=True)
class RedirectNotice:
    """The notice of a redirect doc."""

    label: str
    """What happened to the doc, from :data:`~docspecsite.docs.REDIRECT_LABELS`; the kind itself when it has no
    label."""

    targets: tuple[ChromeLink, ...]
    """Links to where readers should go instead."""

    reason: str
    """Why the doc redirects; empty when it gives none."""


@dataclass(frozen=True)
class PickerEntry:
    """An entry of the version picker: one version of the doc."""

    label: str
    """Name of the version, as :attr:`~docspecsite.history.Version.label` gives it."""

    href: str
    """Address of the version's page, relative to the page holding the picker."""

    is_current: bool
    """Whether the entry is the version the page shows."""


@dataclass(frozen=True)
class PageChrome:
    """What a doc page shows around its body."""

    statuses: tuple[str, ...]
    """Statuses shown as badges, one each in this order; empty for no badge."""

    components: tuple[ChromeLink, ...]
    """Components, each linked to its index page."""

    tags: tuple[ChromeLink, ...]
    """Tags, each linked to its index page when it has one."""

    breadcrumb: tuple[ChromeLink, ...]
    """Links to the directory index docs above the doc, from the top."""

    redirect: RedirectNotice | None
    """Notice of a redirect doc; None for other docs."""

    related: tuple[ChromeLink, ...]
    """Links to the docs in the doc's ``related`` entry."""

    backlinks: tuple[ChromeLink, ...]
    """Links to the docs that link to the doc."""

    status_href: str | None
    """Address of the status page, relative to the page; None in a build without the docs part, which has none."""

    described_in: tuple[ChromeLink, ...] = ()
    """Links to the docs whose ``code`` front matter names a code page's module or one of its elements; empty on a
    doc page."""

    source_href: str | None = None
    """Address of a code page's module file on the repository host; None on a doc page and for a code page without
    source links."""

    picker: tuple[PickerEntry, ...] = ()
    """The version picker, newest version first; empty for a page without one, such as a versionless doc's."""

    diff_href: str | None = None
    """Address of the diff page of the version the page shows, relative to the page; None when it has none."""

    old_banner: OldBanner | None = None
    """Banner of a version other than the latest; None on the latest version."""


@dataclass(frozen=True)
class SphinxPage:
    """A doc page of the Sphinx build: the version it shows, where its links go and its chrome."""

    version: Version
    """The version the page shows: the doc's latest."""

    links_by_href: Mapping[str, PlacedLink]
    """Where each link and image target of the version goes, by the target as written."""

    chrome: PageChrome
    """What the page shows around its body."""

    has_mermaid: bool
    """Whether the body has a Mermaid diagram."""

    source_path: str
    """Path of the page's source in the source tree: the doc path, ``index.md`` for the code reference's entry page
    as the root page of a build without the docs part, or a version source's path."""

    is_version_source: bool = False
    """Whether the page is a version's archive page, whose source, when the version is parsed in this build, is a
    version source; False for a latest page."""

    @property
    def docname(self) -> str:
        """Sphinx's name of the page: its source path without ``.md``."""
        return self.source_path.removesuffix(DOC_SUFFIX)


class SphinxPageMaker:
    """The making of one doc page of the Sphinx build: where its links go and its chrome, relative to the page."""

    # Links
    links: PageLinks
    """Links of the version, as the resolver gives them."""

    # Arguments of __init__
    sphinx_site: SphinxSite
    """See :meth:`__init__`."""

    version: Version
    """See :meth:`__init__`."""

    # Where the page is
    source_path: str
    """Path of the page's source in the source tree: the one given to :meth:`__init__`, else the doc's own path."""

    def __init__(self, sphinx_site: SphinxSite, version: Version, source_path: str | None = None) -> None:
        """Prepare the making of a version's page.

        Args:
            sphinx_site: The pages of the build; which docs get a page decides where links go.
            version: The latest version of a doc that gets a page.
            source_path: Path of the page's source in the source tree, which its addresses are relative to; None for
                the doc's own path.
        """
        self.sphinx_site = sphinx_site
        self.version = version
        self.source_path = source_path if source_path is not None else version.path
        self.links = PageLinks(sphinx_site.site.resolver, version)

    @property
    def page_url(self) -> str:
        """Site path of the page; every address on it is relative to it."""
        return make_doc_url(self.source_path)

    def make_page(self, links_by_href: Mapping[str, PlacedLink], *, has_mermaid: bool) -> SphinxPage:
        """Return the page of the version.

        Args:
            links_by_href: Where each link and image target of the version goes, as :meth:`place_links` gives it.
            has_mermaid: Whether the version's body has a Mermaid diagram.
        """
        return SphinxPage(
            version=self.version,
            links_by_href=links_by_href,
            chrome=self.make_chrome(),
            has_mermaid=has_mermaid,
            source_path=self.source_path,
        )

    def place_links(self, hrefs: Iterable[str]) -> dict[str, PlacedLink]:
        """Return where each link and image target of the version goes on its page, by the target as written.

        Args:
            hrefs: The targets as written in the version's text; one written twice is placed once.
        """
        return {href: self.place_link(self.links.resolve_link(href)) for href in dict.fromkeys(hrefs)}

    @staticmethod
    def has_mermaid_diagram(markdown: MarkdownText) -> bool:
        """Return whether a text has a Mermaid diagram: a fenced code block in the ``mermaid`` language.

        Args:
            markdown: The text of a version.
        """
        return any(token.type == "fence" and BodyRenderer.is_mermaid_fence(token.info) for token in markdown.tokens)

    def place_link(self, link: ResolvedLink) -> PlacedLink:
        """Return where a resolved link of the version goes on its page.

        Args:
            link: The link's target and markers, as the resolver gives them.
        """
        markers = link.markers
        match link.target:
            case DocTarget(path=path, version=None, suffix=suffix) if path in self.sphinx_site.page_paths:
                source_href = posixpath.relpath(path, posixpath.dirname(self.source_path) or ".")
                anchor = suffix.partition("#")[2]
                return PlacedLink(LinkKind.SOURCE, f"{source_href}#{anchor}" if anchor else source_href, markers)
            case DocTarget() | None:
                return PlacedLink(LinkKind.TEXT, markers=markers, use_code_style=link.use_code_style)
            case CodeElementTarget(dotted_path=dotted_path):
                return PlacedLink(LinkKind.CODE, dotted_path, markers)
            case FileTarget(site_url=site_url):
                return PlacedLink(LinkKind.URL, make_relative_url(site_url, self.page_url), markers)
            case UrlTarget(url=url):
                return PlacedLink(LinkKind.ANCHOR if url.startswith("#") else LinkKind.URL, url, markers)
            case _:
                assert_never(link.target)

    def make_chrome_href(self, target: LinkTarget | None) -> str | None:
        """Return the address a chrome link to a target has on the page, or None when it is text.

        Args:
            target: Where the link goes, as the resolver gives it.
        """
        match target:
            case DocTarget(path=path, version=version, suffix=suffix) if path in self.sphinx_site.page_paths:
                url = make_doc_url(path) if version is None else make_version_url(path, version.short_id)
                return make_relative_url(url + suffix, self.page_url)
            case DocTarget() | CodeElementTarget() | None:
                return None
            case FileTarget(site_url=site_url):
                return make_relative_url(site_url, self.page_url)
            case UrlTarget(url=url):
                return url
            case _:
                assert_never(target)

    def make_front_matter_links(self, key: Literal["related", "redirect_to"]) -> tuple[ChromeLink, ...]:
        """Return the chrome links of a front-matter entry of the version; those that go nowhere are left out.

        Each path is resolved as a body link of the version is, except that a path to a listed sibling repo is left
        out, while a body link gets the repo's web address.

        Args:
            key: Field holding a path or a list of paths.
        """
        docs = self.sphinx_site.docs
        chrome_links: list[ChromeLink] = []
        for text in list_front_matter_paths(docs.get_front_matter(self.version) or {}, key):
            front_matter_path = FrontMatterPath.parse(text)
            link = self.links.resolve_front_matter_path(front_matter_path)
            href = self.make_chrome_href(link.target)
            if href is not None:
                chrome_links.append(ChromeLink(docs.find_front_matter_title(front_matter_path), href, link.markers))
        return tuple(chrome_links)

    def make_chrome(self) -> PageChrome:
        """Return what the page shows around its body."""
        sphinx_site = self.sphinx_site
        docs = sphinx_site.docs
        path = self.version.path
        front_matter = docs.get_front_matter(self.version) or {}
        rule_set = docs.resolve_rule_set(self.version)
        titles = docs.latest_docs.titles
        redirect = None
        if is_redirect(front_matter, rule_set):
            redirect = RedirectNotice(
                find_redirect_label(front_matter),
                self.make_front_matter_links("redirect_to"),
                str(front_matter.get("reason", "")),
            )
        return PageChrome(
            statuses=DocStatus.from_front_matter(front_matter, rule_set).values,
            components=tuple(
                sphinx_site.make_component_link(component, self.page_url)
                for component in make_string_tuple(front_matter.get("components"))
            ),
            tags=tuple(
                ChromeLink(f"#{tag}", make_relative_url(encode_href_path(make_tag_url(tag)), self.page_url))
                if is_usable_tag(tag) and sphinx_site.has_index_pages
                else ChromeLink(f"#{tag}", None)
                for tag in make_string_tuple(front_matter.get("tags"))
            ),
            breadcrumb=tuple(
                ChromeLink(
                    titles[index_path],
                    make_relative_url(make_doc_url(index_path), self.page_url)
                    if index_path in sphinx_site.page_paths
                    else None,
                )
                for index_path in list_index_paths_above(path, titles)
            ),
            redirect=redirect,
            related=self.make_front_matter_links("related"),
            backlinks=tuple(
                self.sphinx_site.make_doc_link(backlink.doc.path, backlink.title or backlink.doc.path, self.page_url)
                for backlink in docs.list_backlinks(path)
            ),
            status_href=sphinx_site.make_status_href(self.page_url),
            picker=self._make_picker(),
            diff_href=self._make_diff_href(),
            old_banner=docs.make_old_banner(self.version),
        )

    def _make_picker(self) -> tuple[PickerEntry, ...]:
        """Return the version picker of the page: every version of the doc, the version shown marked current.

        A version that is not valid UTF-8 has no page, so it is left out; a versionless doc has no picker.
        """
        docs = self.sphinx_site.docs
        history = self.sphinx_site.history
        path = self.version.path
        if docs.is_versionless(path):
            return ()
        return tuple(
            PickerEntry(
                version.label,
                make_relative_url(docs.make_version_page_url(version), self.page_url),
                is_current=version == self.version,
            )
            for version in history.versions_by_path[path]
            if history.is_decodable(version)
        )

    def _make_diff_href(self) -> str | None:
        """Return the address of the diff page of the version shown, relative to the page; None when it has none."""
        if self.sphinx_site.docs.find_diff_base(self.version) is None:
            return None
        return make_relative_url(make_diff_url(self.version.path, self.version.short_id), self.page_url)


class VersionPageMaker(SphinxPageMaker):
    """The making of the archive page of a version, at the version's own address, from a version source.

    Its links do not go through the source tree: a link to a doc is a plain reference to the URL of the doc's page,
    with the anchor as written, the slug, so the body does not depend on which versions are sources.
    """

    def __init__(self, sphinx_site: SphinxSite, version: Version) -> None:
        """Prepare the making of a version's archive page.

        Args:
            sphinx_site: The pages of the build; which docs get a page decides where links go.
            version: A version of a doc that gets pages, the latest included; the doc is not versionless.
        """
        super().__init__(sphinx_site, version, f"{make_versions_dir(version.path)}{version.short_id}{DOC_SUFFIX}")

    @override
    def make_page(self, links_by_href: Mapping[str, PlacedLink], *, has_mermaid: bool) -> SphinxPage:
        """Return the archive page of the version, marked as a version's page.

        Args:
            links_by_href: Where each link and image target of the version goes, as :meth:`place_links` gives it.
            has_mermaid: Whether the version's body has a Mermaid diagram.
        """
        return replace(super().make_page(links_by_href, has_mermaid=has_mermaid), is_version_source=True)

    @override
    def place_link(self, link: ResolvedLink) -> PlacedLink:
        """Return where a resolved link of the version goes on its archive page.

        A link to a doc that gets a page, and a link to a heading of the page itself, is a plain reference with the
        anchor as written; every other link is placed as on a latest page.

        Args:
            link: The link's target and markers, as the resolver gives them.
        """
        target = link.target
        if isinstance(target, DocTarget):
            href = self.make_chrome_href(target)
            if href is not None:
                return PlacedLink(LinkKind.URL, href, link.markers)
        elif isinstance(target, UrlTarget) and target.url.startswith("#"):
            return PlacedLink(LinkKind.URL, target.url, link.markers)
        return super().place_link(link)


class SphinxSite:
    """The doc pages of one Sphinx build, written into its source tree, and the handlers that place them."""

    # Sphinx
    NAVIGATION_PRIORITY = 400
    """Priority of the ``doctree-read`` handler that adds the navigation: before Sphinx's own collectors (500), so its
    toctree collector notes the inserted toctrees."""

    OUT_OF_SITE_FIELDS_TEXT = "orphan: true\nnosearch: true\n"
    """Front-matter lines, read by Sphinx, of a source whose page is no part of Sphinx's navigation and search."""

    ROOT_DOC = "index.md"
    """Path of the doc whose page is Sphinx's root document."""

    ROOT_PLACEHOLDER_TEXT = f"---\n{OUT_OF_SITE_FIELDS_TEXT}---\n"
    """Source written for Sphinx's root document when the root doc has no page, which Sphinx cannot build without;
    out of the navigation and search, and its page is left out of the site."""

    TITLE_PRIORITY: int = 300
    """Priority of the ``doctree-read`` handler that gives a page without a title heading its title: before the one
    that adds the navigation, which puts a toctree into the page's first section."""

    # Pages
    mermaid_files: Mapping[str, bytes] | None
    """The Mermaid bundle's files by name, for the site's static files; None when no page has a diagram, the bundle is
    not found, or before :meth:`load_mermaid_bundle`."""

    pages_by_docname: dict[str, SphinxPage]
    """The latest pages made, by Sphinx's docname; the navigation and the warnings know only these."""

    version_pages_by_docname: dict[str, SphinxPage]
    """The archive pages of the versions that are sources in the tree, by Sphinx's docname, as
    :meth:`add_version_source` adds them."""

    # Arguments of __init__
    site: PreparedSite
    """See :meth:`__init__`."""

    source_dir: Path
    """See :meth:`__init__`."""

    def __init__(self, site: PreparedSite, source_dir: Path) -> None:
        """Make the latest doc pages and write each doc's latest text into the source tree.

        A page that cannot be made is left out through the front's page guard, and its source is not written; a doc
        at a reserved path gets no page.

        Args:
            site: The docs, code, links and files the build front prepared.
            source_dir: Sphinx's source directory; each doc's latest text is written at its own path in it.
        """
        self.site = site
        self.source_dir = source_dir
        self.mermaid_files = None
        self.pages_by_docname = {}
        self.version_pages_by_docname = {}
        site.report_reserved_docs()
        for path in sorted(self.page_paths):
            version = self.history.find_latest(path)
            page = site.attempt(version.page_name, partial(self.make_page, version))
            if page is not None:
                self.pages_by_docname[page.docname] = page
        # Without the docs part the code reference's entry page is written a second time as the root doc, so that
        # Sphinx's root document is a real page.
        if not self.has_root_page and self.is_entry_page_root and CODE_INDEX_DOC in self.made_page_paths:
            version = self.history.find_latest(CODE_INDEX_DOC)
            page = site.attempt(version.page_name, partial(self.make_page, version, self.ROOT_DOC))
            if page is not None:
                self.pages_by_docname[page.docname] = page

    @property
    def docs(self) -> SiteDocs:
        """The docs of the build, as the build front prepared them."""
        return self.site.docs

    @property
    def history(self) -> History:
        """Doc versions at the build ref, as the build front loaded them."""
        return self.docs.history

    @property
    def staging_dir(self) -> Path:
        """Directory the build front stages the site's files in."""
        return self.site.staging_dir

    @cached_property
    def page_paths(self) -> frozenset[str]:
        """Paths relative to ``docs/`` of the docs that get a page: the built docs.

        Links go to their pages, also to one that fails, as with the `internal` renderer.
        """
        return frozenset(filter(self.site.docs.is_built_doc, self.history.versions_by_path))

    @cached_property
    def made_page_paths(self) -> frozenset[str]:
        """Paths relative to ``docs/`` of the docs whose page was made, whose sources are in the source tree.

        Read once the doc pages are made, before the entry page is made as the root page too.
        """
        return frozenset(page.version.path for page in self.pages_by_docname.values())

    @property
    def has_root_page(self) -> bool:
        """Whether Sphinx's root document is a doc page.

        That is the root doc's, or the code reference's entry page in a build without the docs part.
        """
        return self.ROOT_DOC.removesuffix(DOC_SUFFIX) in self.pages_by_docname

    @property
    def has_index_pages(self) -> bool:
        """Whether the build has index pages, so that components, tags and the status board are links."""
        return self.site.site_index is not None

    @property
    def is_entry_page_root(self) -> bool:
        """Whether the code reference's entry page stands as Sphinx's root document: without the docs part."""
        return not self.site.docs.is_docs_part_built

    def make_component_link(self, component: str, page_url: str) -> ChromeLink:
        """Return the chrome link of a component: to its index page when the build has index pages, else text.

        Args:
            component: The component's id.
            page_url: Site path of the page holding the link.
        """
        href = make_relative_url(encode_href_path(make_component_url(component)), page_url)
        return ChromeLink(component, href if self.has_index_pages else None)

    def make_doc_link(self, path: str, title: str, page_url: str) -> ChromeLink:
        """Return a chrome link to a doc, or its path as text when the doc is located nowhere.

        The address is the one the ``locate_doc`` method of :class:`~docspecsite.sitedocs.SiteDocs` gives.

        Args:
            path: Doc path relative to ``docs/``.
            title: Text of the link when it goes somewhere.
            page_url: Site path of the page holding the link.
        """
        url = self.site.docs.locate_doc(path)
        if url is None:
            return ChromeLink(path, None)
        return ChromeLink(title, make_relative_url(url, page_url))

    def make_status_href(self, page_url: str) -> str | None:
        """Return the address of the status page relative to a page; None when the build has no status page.

        Args:
            page_url: Site path of the page holding the link.
        """
        return make_relative_url(STATUS_PAGE, page_url) if self.has_index_pages else None

    @cached_property
    def children_by_index(self) -> Mapping[str, list[str]]:
        """The made pages whose nearest directory index above is each index, by the index's path, in listing order."""
        children: dict[str, list[str]] = {}
        for path in sorted(self.made_page_paths, key=self.site.config.make_sort_key):
            index_paths = list_index_paths_above(path, self.made_page_paths)
            if index_paths:
                children.setdefault(index_paths[-1], []).append(path)
        return children

    @property
    def has_sources(self) -> bool:
        """Whether a latest doc or a version is a source in the source tree, so Sphinx has pages to build."""
        return bool(self.pages_by_docname or self.version_pages_by_docname)

    def is_version_source(self, docname: str) -> bool:
        """Return whether a source of the tree is a version's, written for its archive page.

        Args:
            docname: Sphinx's name of the source.
        """
        return docname in self.version_pages_by_docname

    def should_warn_on_unknown_code_link(self, docname: str) -> bool:
        """Return whether a ``code:`` link in a source that names no element of the code reference gets a warning.

        A version source's link gets none, since an old version cannot be fixed, and neither does a latest page's
        whose doc has ``code_links = "unchecked"`` in its rule set.

        Docs: behavior/code-reference.md#requirements

        Args:
            docname: Sphinx's name of the source holding the link.
        """
        if self.is_version_source(docname):
            return False
        page = self.pages_by_docname.get(docname)
        return (
            page is None
            or self.site.docs.resolve_rule_set(page.version).get(CODE_LINKS_OPTION).should_report_unknown_links
        )

    def load_mermaid_bundle(self, archive_pages: Iterable[SphinxPage]) -> None:
        """Load the Mermaid bundle's files when a latest page or an archive page has a diagram.

        The files are kept in :attr:`mermaid_files`.

        Called once every page is made, the versions' included, and before Sphinx runs. A missing bundle is warned
        about.

        Args:
            archive_pages: The archive pages of the build, those whose body comes from a cache included.
        """
        pages = (*self.pages_by_docname.values(), *archive_pages)
        self.mermaid_files = self.site.load_mermaid_bundle() if any(page.has_mermaid for page in pages) else None

    @property
    def can_draw_diagrams(self) -> bool:
        """Whether the Mermaid bundle is in the site, so pages with a diagram load it."""
        return self.mermaid_files is not None

    # --- pages ---

    def make_page(self, version: Version, source_path: str | None = None) -> SphinxPage:
        """Return a version's page, and write its text into the source tree once the page is made.

        Args:
            version: The latest version of a doc that gets a page.
            source_path: Path of the page's source in the source tree; None for the doc's own path.
        """
        text = self.history.read_text(version)
        markdown = MarkdownText(text)
        maker = SphinxPageMaker(self, version, source_path)
        page = maker.make_page(
            maker.place_links(link.target for link in markdown.extract_links()),
            has_mermaid=maker.has_mermaid_diagram(markdown),
        )
        self.write_source(page.source_path, text)
        return page

    def add_version_source(self, page: SphinxPage, markdown: MarkdownText) -> None:
        """Write a version's text into the source tree as its archive page's source, out of navigation and search.

        Args:
            page: The version's archive page, made by :class:`VersionPageMaker`; kept for the handlers.
            markdown: The version's text, the one the page was made from.
        """
        # The fields go after the opening line of the front matter, or form a new front matter when the version has
        # none. The lines of the text shift, which does not matter: warnings about a version source are dropped.
        text = markdown.text
        if markdown.split_front_matter().source is None:
            source_text = f"---\n{self.OUT_OF_SITE_FIELDS_TEXT}---\n{text}"
        else:
            opening_line, rest = text.split("\n", 1)
            source_text = f"{opening_line}\n{self.OUT_OF_SITE_FIELDS_TEXT}{rest}"
        self.write_source(page.source_path, source_text)
        self.version_pages_by_docname[page.docname] = page

    def write_root_placeholder(self) -> None:
        """Write the placeholder source of Sphinx's root document, when no doc page is the root page.

        Sphinx cannot build without its root document. Called once every source is in the tree, the versions'
        included, and only when Sphinx runs.
        """
        if not self.has_root_page:
            self.write_source(self.ROOT_DOC, self.ROOT_PLACEHOLDER_TEXT)

    def write_source(self, path: str, text: str) -> None:
        """Write a source into the source tree.

        Args:
            path: Path of the source relative to the source directory, the doc path.
            text: The source's text.
        """
        source_file = self.source_dir / path
        source_file.parent.mkdir(parents=True, exist_ok=True)
        source_file.write_text(text, encoding="utf-8")

    # --- Sphinx handlers ---

    def connect(self, app: Sphinx) -> None:
        """Connect the handlers that place the pages to a Sphinx application, before it builds.

        Args:
            app: The application of this build.
        """
        app.connect(PAGE_EVENT, self.find_page)
        app.connect("doctree-read", self.add_title, priority=self.TITLE_PRIORITY)
        app.connect("doctree-read", self.add_navigation, priority=self.NAVIGATION_PRIORITY)
        app.connect("doctree-resolved", self.draw_diagrams)
        app.connect("html-page-context", self.add_chrome)

    def find_page(self, app: Sphinx, docname: str) -> SphinxPage | None:
        """Return the page of a docname, or None when the source is not a docspecsite page (``PAGE_EVENT`` handler).

        Args:
            app: The application; unused, given by the event.
            docname: Sphinx's name of the source being parsed: a latest page's or a version's.
        """
        page = self.pages_by_docname.get(docname)
        return page if page is not None else self.version_pages_by_docname.get(docname)

    def add_title(self, app: Sphinx, doctree: nodes.document) -> None:
        """Give the page of a doc without front matter or a level-1 heading its title (``doctree-read`` handler).

        The page's whole body goes into one section headed by the doc's title, its file name without ``.md``, so
        Sphinx titles the page and lists it in the navigation as the `internal` renderer titles it. Sphinx would
        otherwise take the first heading of any level, or none.

        Docs: behavior/site.md#renderers

        Args:
            app: The application whose current document is read.
            doctree: The document just read.
        """
        page = self.pages_by_docname.get(app.env.docname)
        if page is None:
            return
        doc = self.docs.parse_doc_version(page.version)
        if doc.has_front_matter_block or MarkdownText(doc.body).get_title() is not None:
            return
        title = doc.title
        # A section of Sphinx's needs an id. The title's name gives it one, as a heading's text does.
        section = nodes.section(names=[nodes.fully_normalize_name(title)])
        doctree.note_implicit_target(section, section)
        section += nodes.title(title, title)
        body_nodes = list(doctree.children)
        doctree.clear()
        section.extend(body_nodes)
        doctree.append(section)

    def add_navigation(self, app: Sphinx, doctree: nodes.document) -> None:
        """Give a directory index doc a hidden toctree of its children (``doctree-read`` handler).

        The children are the made pages whose nearest index above is it, so Sphinx's navigation follows the docs' tree.
        A page with no index above it, other than the root doc's, is an orphan for Sphinx.

        Args:
            app: The application whose current document is read.
            doctree: The document just read.
        """
        docname = app.env.docname
        path = f"{docname}{DOC_SUFFIX}"
        if path not in self.made_page_paths:
            return
        if path != self.ROOT_DOC and not list_index_paths_above(path, self.made_page_paths):
            app.env.metadata[docname]["orphan"] = True
        children = self.children_by_index.get(path)
        if not children:
            return
        self.append_toctree(doctree, docname, [child.removesuffix(DOC_SUFFIX) for child in children])

    @staticmethod
    def append_toctree(doctree: nodes.document, docname: str, child_docnames: list[str]) -> None:
        """Give a page a hidden toctree of its children, under its title.

        The node is the one Sphinx 9.2's ``toctree`` directive makes (``TocTree.run``), made by hand; a guard test pins
        the directive. Fallback: the node that the directive makes when it runs on a reStructuredText snippet in a
        nested parse.

        Args:
            doctree: The page's document.
            docname: Sphinx's name of the page.
            child_docnames: Sphinx's names of the children, in order.
        """
        # The node the `toctree` directive makes, with every key it sets: Sphinx's toctree collector and the builders
        # read each of them. A maxdepth of -1 sets no depth limit.
        toctree = addnodes.toctree()
        toctree["parent"] = docname
        toctree["entries"] = [(None, child_docname) for child_docname in child_docnames]
        toctree["includefiles"] = child_docnames
        toctree["maxdepth"] = -1
        toctree["caption"] = None
        toctree["glob"] = False
        toctree["hidden"] = True
        toctree["includehidden"] = False
        toctree["numbered"] = 0
        toctree["titlesonly"] = False
        wrapper = nodes.compound("", toctree, classes=["toctree-wrapper"])
        # Inside the first section, as the directive under the title would be, so the children nest under the page's
        # title in the navigation; at the document's end when the page has no title.
        section = doctree.next_node(nodes.section)
        (section if section is not None else doctree).append(wrapper)

    def draw_diagrams(self, app: Sphinx, doctree: nodes.document, docname: str) -> None:
        """Turn the ``mermaid`` code blocks of a page into diagrams (``doctree-resolved`` handler).

        Without the Mermaid bundle they are shown as their source, as with the `internal` renderer.

        Args:
            app: The application; unused, given by the event.
            doctree: The resolved document of the page.
            docname: Sphinx's name of the page; only docspecsite pages are changed, the versions' included.
        """
        if self.find_page(app, docname) is None:
            return
        for block in list(doctree.findall(nodes.literal_block)):
            if block.get("language") == BodyRenderer.MERMAID_LANGUAGE:
                block.replace_self(nodes.raw("", BodyRenderer.render_mermaid_html(block.astext()), format="html"))

    def add_chrome(
        self,
        app: Sphinx,
        pagename: str,
        templatename: str,
        context: dict[str, object],
        doctree: nodes.document | None,
    ) -> None:
        """Give a page's template whether the site has a root page, and a doc page's template its chrome.

        An ``html-page-context`` handler.

        Args:
            app: The application; unused, given by the event.
            pagename: Sphinx's name of the page being written.
            templatename: The page's template; unused, given by the event.
            context: The template's context; ``docspecsite_has_root_page`` is set for every page, for the site's
                name in furo's bars, and ``docspecsite_chrome`` and ``docspecsite_has_mermaid`` for a doc page.
            doctree: The page's document; unused, given by the event.
        """
        context["docspecsite_has_root_page"] = self.has_root_page
        page = self.pages_by_docname.get(pagename)
        if page is None:
            return
        context["docspecsite_chrome"] = page.chrome
        context["docspecsite_has_mermaid"] = self.can_draw_diagrams and page.has_mermaid
