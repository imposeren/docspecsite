"""The archive pages of the `sphinx` renderer: the page of each version and each diff, written by docspecsite.

A version found in the renderer's cache takes its body and Contents from there; any other is parsed by Sphinx as a
source of its own, and the renderer takes the body and the Contents that Sphinx made for it. A diff is taken from the
cache, or else highlighted with Pygments. The renderer writes every archive page itself, from the archive template,
through the front's page guard; the page that Sphinx writes for a version is no file of the site.

Docs: architecture/site/archive-pages.md#archive-pages
Docs: architecture/site/archive-pages.md#cache-of-the-sphinx-renderer
"""

import contextlib
import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from html import escape, unescape
from operator import attrgetter
from pathlib import Path
from typing import cast

from docutils import nodes
from jinja2 import Environment, PackageLoader, StrictUndefined
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import DiffLexer
from sphinx.application import Sphinx

from docspecsite.diskcache import HrefsCacheRoot
from docspecsite.docs import DOC_SUFFIX
from docspecsite.errors import DocspecsiteError
from docspecsite.history import Version
from docspecsite.markdown import MarkdownText
from docspecsite.site_renderers import MERMAID_SCRIPT, stage_file
from docspecsite.text import make_unified_diff
from docspecsite.urls import SPHINX_STATIC_DIR, make_diff_url, make_doc_url, make_relative_url

from .code import SphinxCode
from .site import LinkKind, PlacedLink, SphinxPage, SphinxSite, VersionPageMaker


class ArchiveError(DocspecsiteError):
    """An archive page that cannot be written."""


@dataclass(frozen=True)
class ArchiveBody:
    """The middle of a version's archive page, as Sphinx made it for the version's source."""

    body_html: str
    """The body, its title included."""

    contents_html: str | None
    """The Contents: a list of the headings below the title; None when the version has none."""

    has_mermaid: bool
    """Whether the version's text has a Mermaid diagram, as found before Sphinx parsed it; kept with the body, so a
    page whose body comes from the cache loads the Mermaid script as the page made without the cache does."""


@dataclass(frozen=True)
class DiffPage:
    """A diff page: a version compared with the one before it, under the chrome of the version's archive page."""

    version_page: SphinxPage
    """The archive page of the newer version, whose chrome the diff page shows; the diff page is in its directory."""

    previous_version: Version
    """The older version, the ``-`` side of the diff."""

    diff_html: str
    """The diff, highlighted as the block of a Sphinx code block."""

    @property
    def url(self) -> str:
        """Site path of the diff page."""
        version = self.version_page.version
        return make_diff_url(version.path, version.short_id)


class ArchiveCache(HrefsCacheRoot):
    """The `sphinx` renderer's cache of the middle of each archive page, kept between builds as plain text.

    It holds a version's body and Contents, as one JSON entry of two strings and whether the body has a diagram, and
    a diff's highlighted block, as one HTML entry; besides, the link hrefs of each blob, as the root it extends does.
    Nothing in it is loaded as code.
    """

    VARIANT_PREFIX = "sphinx"
    """Start of the cache root's variant, before the label of the built parts; it keeps the root apart from the
    other caches' roots of the same parts."""

    # Entry directories
    DIFFS_DIR = "diffs"
    """Directory of a cache root holding the highlighted diffs, one HTML entry per pair of versions."""

    VERSIONS_DIR = "versions"
    """Directory of a cache root holding the bodies and Contents of the versions, one JSON entry per key."""

    ENTRY_DIRS = (HrefsCacheRoot.HREFS_DIR, VERSIONS_DIR, DIFFS_DIR)
    """The entry directories :meth:`~docspecsite.diskcache.CacheRoot.prune` looks into."""

    def __init__(self, directory: Path, fingerprint: str, parts_label: str) -> None:
        """Prepare the cache in a directory.

        Args:
            directory: Directory holding the cache roots; this cache's root is made under it.
            fingerprint: Docspecsite version fingerprint; entries made under another one are never read.
            parts_label: Names of the parts built (:attr:`~docspecsite.sitedocs.SiteDocs.parts_label`); builds of
                different parts keep separate roots, so none throws away the entries of another.
        """
        super().__init__(directory, fingerprint, f"{self.VARIANT_PREFIX}-{parts_label}")

    def make_version_key(
        self, version: Version, links_by_href: Mapping[str, PlacedLink], code: SphinxCode | None
    ) -> str:
        """Return the key of a version's body and Contents: a hash of everything that decides them.

        That is the version's text, by its content key, how each of its links is placed, and the doc's path, as Sphinx
        resolves paths in the body and draws a link to a code element relative to the page. A version with a link to
        a code element also depends on the code, which Sphinx reads only after the lookup; for it the key also holds
        the code's fingerprint.

        Args:
            version: The version whose page is looked up.
            links_by_href: Where each link of the version goes, by the target as written.
            code: The code reference of the build, whose fingerprint a version with a code link depends on; None
                without one.
        """
        links_key = self.make_links_key(
            f"{href}\0{link.kind}\0{link.href}\0{';'.join(f'{css}:{text}' for css, text in link.markers)}"
            f"\0{link.use_code_style}"
            for href, link in links_by_href.items()
        )
        parts = [self.root.name, version.blob_sha, links_key, version.path]
        if any(link.kind is LinkKind.CODE for link in links_by_href.values()):
            parts.append(code.fingerprint if code is not None else "")
        return hashlib.sha256("\0".join(parts).encode()).hexdigest()

    def make_diff_key(self, previous_version: Version, version: Version) -> str:
        """Return the key of a diff's highlighted block: the content keys of its two versions.

        Args:
            previous_version: The older version, the ``-`` side.
            version: The newer version, the ``+`` side.
        """
        return hashlib.sha256(
            f"{self.root.name}\0diff\0{previous_version.blob_sha}\0{version.blob_sha}".encode()
        ).hexdigest()

    def load_version_body(self, key: str) -> ArchiveBody | None:
        """Return the body and Contents of a version stored under a key; None when the entry is missing or not valid.

        Args:
            key: The key, as :meth:`make_version_key` gives it; the entry counts as used, so it is not pruned.
        """
        return self.load_json(self._make_version_path(key), self._parse_version_body)

    def store_version_body(self, key: str, body: ArchiveBody) -> None:
        """Store the body and Contents of a version; a cache that cannot be written only disables caching.

        Args:
            key: The key, as :meth:`make_version_key` gives it.
            body: What Sphinx made for the version.
        """
        path = self._make_version_path(key)
        self.used_paths.add(path)
        self.store(path, json.dumps([body.body_html, body.contents_html, body.has_mermaid]).encode())

    def load_diff_html(self, key: str) -> str | None:
        """Return the highlighted diff stored under a key; None when the entry is missing or not UTF-8 text.

        Args:
            key: The key, as :meth:`make_diff_key` gives it; the entry counts as used, so it is not pruned.
        """
        return self.load_text(self._make_diff_path(key))

    def store_diff_html(self, key: str, diff_html: str) -> None:
        """Store a highlighted diff; a cache that cannot be written only disables caching.

        Args:
            key: The key, as :meth:`make_diff_key` gives it.
            diff_html: The highlighted block.
        """
        path = self._make_diff_path(key)
        self.used_paths.add(path)
        self.store(path, diff_html.encode())

    @staticmethod
    def _parse_version_body(stored: object) -> ArchiveBody | None:
        """Return the body and Contents a version's entry holds; None when it holds no valid ones.

        Args:
            stored: The entry's JSON value: the body, the Contents or None, and whether the body has a diagram.
        """
        match stored:
            case [str(body_html), str() | None as contents_html, bool(has_mermaid)]:
                return ArchiveBody(body_html, contents_html, has_mermaid)
            case _:
                return None

    def _make_version_path(self, key: str) -> Path:
        """Return the entry file of a version's body and Contents.

        Args:
            key: The entry's key.
        """
        return self.root / self.VERSIONS_DIR / f"{key}.json"

    def _make_diff_path(self, key: str) -> Path:
        """Return the entry file of a highlighted diff.

        Args:
            key: The entry's key.
        """
        return self.root / self.DIFFS_DIR / f"{key}.html"


class SphinxArchive:
    """The archive pages of one build: each version's page and each diff page of the built docs with versions."""

    # Sphinx's markup the pages are cut from
    STYLESHEET_HREF_PATTERN = re.compile(r'href="(?P<href>[^"]*)"')
    """The address in a stylesheet's ``<link>`` element, as the ``css_tag`` function of a page's context writes it."""

    HEADERLINK_PATTERN = re.compile(r'<a class="headerlink"[^>]*>.*?</a>', re.DOTALL)
    """The ``¶`` link that Sphinx 9.2 adds to a heading."""

    TAG_PATTERN = re.compile(r"<[^>]*>")
    """A start or end tag of an HTML element."""

    TITLE_PATTERN = re.compile(r'(?:<span id="[^"]*"></span>)*<h1>.*?</h1>\n?', re.DOTALL)
    """The title of a body that Sphinx 9.2 made: its first ``<h1>``, with the elements before it that carry its other
    ids."""

    TOC_ENTRY_TAG_PATTERN = re.compile(r"</?li>")
    """The start or the end of an entry of Sphinx 9.2's table of contents."""

    TOC_LIST_END = "</ul>\n"
    """The end of a list of Sphinx 9.2's table of contents."""

    TOC_LIST_START = "<ul>\n"
    """The start of a list of Sphinx 9.2's table of contents."""

    TOC_TITLE_ENTRY_PATTERN = re.compile(
        r'<ul>\n<li><a class="reference internal" href="#">(?:(?!</a>).)*</a>', re.DOTALL
    )
    """The start of Sphinx 9.2's table of contents of a page with a heading, up to the end of the link of its first
    entry: the title's, which links to ``#``."""

    # Diff pages
    DIFF_BLOCK_CLASS = "highlight-diff notranslate"
    """Class of the element around a highlighted diff: that of a Sphinx code block in the ``diff`` language, so the
    highlighting styles of the full pages apply."""

    DIFF_TITLE_PREFIX = "Diff: "
    """Start of a diff page's title, before the doc's title."""

    # Template
    MERMAID_SCRIPT_URL = f"{SPHINX_STATIC_DIR}{MERMAID_SCRIPT}"
    """Site path of the Mermaid bundle's script, which a page with a diagram loads."""

    TEMPLATE_NAME = "archive.html"
    """The archive template, in this package's ``templates`` directory."""

    # Pages
    bodies_by_docname: dict[str, ArchiveBody]
    """The bodies and Contents that Sphinx made for the version sources, by Sphinx's docname."""

    cache: ArchiveCache
    """The renderer's cache of the bodies and Contents of the versions and of the diffs."""

    cached_bodies_by_docname: dict[str, ArchiveBody]
    """The bodies and Contents of the versions found in the cache, by the docname of their archive page."""

    cached_page_urls: set[str]
    """Site paths of the archive pages whose body comes from the cache."""

    diff_pages: list[DiffPage]
    """The diff pages made, in doc path order and newest version first."""

    pages: list[SphinxPage]
    """The archive pages of the versions made, in doc path order and newest version first."""

    stylesheet_urls: list[str]
    """Site-root-relative addresses of the stylesheets a full page loads, in its order, with their ``?v=`` suffixes;
    empty until Sphinx writes the root page."""

    template_env: Environment
    """The Jinja environment of the archive template, escaping what it inserts."""

    version_keys_by_docname: dict[str, str]
    """The cache key of each version's body and Contents, by the docname of its archive page."""

    # Arguments of __init__
    sphinx_site: SphinxSite
    """See :meth:`__init__`."""

    code: SphinxCode | None
    """See :meth:`__init__`."""

    def __init__(self, sphinx_site: SphinxSite, code: SphinxCode | None) -> None:
        """Make the archive pages, look each version and diff up in the cache, and write the versions not found there.

        Each version not found in the cache is written into the source tree, for Sphinx to parse; a diff not found is
        highlighted. What is not found is stored by :meth:`write_pages`, so a build takes from the cache only what an
        earlier build stored. A page that cannot be made, such as a version that is not valid UTF-8, is left out
        through the front's page guard, and its source is not written.

        Args:
            sphinx_site: The pages of the build; its built docs get archive pages, and their versions not found in the
                cache are written into its source tree.
            code: The code reference of the build, whose fingerprint is part of the key of a version with a link to a
                code element; None without one.
        """
        self.sphinx_site = sphinx_site
        self.code = code
        site = sphinx_site.site
        self.bodies_by_docname = {}
        self.cache = ArchiveCache(site.cache_dir, site.cache_fingerprint, sphinx_site.docs.parts_label)
        self.cached_bodies_by_docname = {}
        self.cached_page_urls = set()
        self.diff_pages = []
        self.pages = []
        self.stylesheet_urls = []
        self.template_env = Environment(
            loader=PackageLoader("docspecsite.sphinx", "templates"),
            autoescape=True,
            undefined=StrictUndefined,
            keep_trailing_newline=True,
        )
        self.version_keys_by_docname = {}
        for path in sorted(sphinx_site.page_paths):
            if sphinx_site.docs.is_versionless(path):
                continue
            for version in sphinx_site.history.versions_by_path[path]:
                page = site.attempt(version.page_name, partial(self._make_page, version))
                if page is None:
                    continue
                self.pages.append(page)
                diff_base = sphinx_site.docs.find_diff_base(version)
                if diff_base is not None:
                    diff_page = site.attempt(version.page_name, partial(self._make_diff_page, page, diff_base))
                    if diff_page is not None:
                        self.diff_pages.append(diff_page)

    def _make_page(self, version: Version) -> SphinxPage:
        """Return the archive page of a version, with its body looked up in the cache.

        Found there, the body and Contents are kept for the page; otherwise the version's source is written into the
        source tree, for Sphinx to parse. Either way, the version's text is parsed by markdown-it only when its link
        targets or its body are not in the cache.

        Args:
            version: A version of a built doc that is not versionless.
        """
        markdown = MarkdownText(self.sphinx_site.history.read_text(version))
        maker = VersionPageMaker(self.sphinx_site, version)
        links_by_href = maker.place_links(
            self.cache.load_or_compute_hrefs(
                version.blob_sha, lambda: [link.target for link in markdown.extract_links()]
            )
        )
        key = self.cache.make_version_key(version, links_by_href, self.code)
        cached_body = self.cache.load_version_body(key)
        if cached_body is None:
            page = maker.make_page(links_by_href, has_mermaid=maker.has_mermaid_diagram(markdown))
            self.sphinx_site.add_version_source(page, markdown)
        else:
            page = maker.make_page(links_by_href, has_mermaid=cached_body.has_mermaid)
            self.cached_bodies_by_docname[page.docname] = cached_body
            self.cached_page_urls.add(make_doc_url(page.source_path))
        self.version_keys_by_docname[page.docname] = key
        return page

    def _make_diff_page(self, version_page: SphinxPage, previous_version: Version) -> DiffPage:
        """Return the diff page of a version, with its diff from the cache, or else highlighted.

        Args:
            version_page: The archive page of the version, the newer side.
            previous_version: The version just before it, as :meth:`~docspecsite.sitedocs.SiteDocs.find_diff_base`
                returns it.
        """
        version = version_page.version
        cached_html = self.cache.load_diff_html(self.cache.make_diff_key(previous_version, version))
        if cached_html is not None:
            diff_page = DiffPage(version_page, previous_version, cached_html)
            self.cached_page_urls.add(diff_page.url)
            return diff_page
        history = self.sphinx_site.history
        return DiffPage(
            version_page,
            previous_version,
            self._highlight_diff(history.read_text(previous_version), history.read_text(version)),
        )

    @classmethod
    def _highlight_diff(cls, old: str, new: str) -> str:
        """Return the unified diff of two texts highlighted with Pygments' ``diff`` lexer, as a Sphinx code block.

        Args:
            old: Text of the older version, the ``-`` side.
            new: Text of the newer version, the ``+`` side.
        """
        diff_text = "".join(f"{line}\n" for line in make_unified_diff(old, new))
        return f'<div class="{cls.DIFF_BLOCK_CLASS}">{highlight(diff_text, DiffLexer(), HtmlFormatter())}</div>\n'

    # --- Sphinx handlers ---

    def connect(self, app: Sphinx) -> None:
        """Connect the handler that takes the bodies and the stylesheets to a Sphinx application, before it builds.

        Args:
            app: The application of this build.
        """
        app.connect("html-page-context", self.take_page_parts)

    def take_page_parts(
        self,
        app: Sphinx,
        pagename: str,
        templatename: str,
        context: dict[str, object],
        doctree: nodes.document | None,
    ) -> None:
        """Keep what an archive page takes from a page Sphinx writes (``html-page-context`` handler).

        From a version source's page: its body and its Contents. From the root page: the stylesheets every full page
        loads, with addresses relative to the site's root, in the order the page writes them.

        Sphinx 9.2 sorts a page's ``css_files`` by their ``priority`` only after this event, just before it renders the
        page, and leaves the list as it is when an entry has none; the stylesheets are sorted the same way here, and a
        test of the archive page's stylesheets pins that order against the root page's. Fallback: the order of the
        stylesheet ``<link>`` elements in the root page that Sphinx writes.

        Args:
            app: The application, whose page event finds the page of a version source.
            pagename: Sphinx's name of the page being written.
            templatename: The page's template; unused, given by the event.
            context: The template's context; its documented ``body``, ``toc``, ``css_files`` and ``css_tag`` values are
                read.
            doctree: The page's document; unused, given by the event.
        """
        if pagename == SphinxSite.ROOT_DOC.removesuffix(DOC_SUFFIX):
            css_tag = cast(Callable[[object], str], context["css_tag"])
            css_files = cast(Sequence[object], context["css_files"])
            # The sort Sphinx applies after this event (StandaloneHTMLBuilder.handle_page), so that a stylesheet of a
            # lower priority added later, such as furo's extensions, still comes before the project's own.
            with contextlib.suppress(AttributeError):
                css_files = sorted(css_files, key=attrgetter("priority"))
            self.stylesheet_urls = [self._extract_stylesheet_href(css_tag(css)) for css in css_files]
        page = self.sphinx_site.find_page(app, pagename)
        if page is not None and page.is_version_source:
            self.bodies_by_docname[pagename] = ArchiveBody(
                str(context["body"]), self._extract_contents(str(context["toc"])), page.has_mermaid
            )

    @classmethod
    def _extract_stylesheet_href(cls, link_html: str) -> str:
        """Return the address of a stylesheet's ``<link>`` element.

        Sphinx 9.2's ``css_tag`` of a page's context writes the element with one ``href`` attribute, and the page's
        templates insert it as it is; a test of the archive page's stylesheets pins it. Fallback: the element written
        from the ``filename`` of the context's ``css_files`` entry, without the ``?v=`` suffix.

        Args:
            link_html: The element as ``css_tag`` writes it.

        Raises:
            ArchiveError: The element has no ``href`` attribute.
        """
        match = cls.STYLESHEET_HREF_PATTERN.search(link_html)
        if match is None:
            raise ArchiveError("stylesheet link without an address: %s", link_html)
        return match["href"]

    @classmethod
    def _extract_contents(cls, toc_html: str) -> str | None:
        """Return the Contents of an archive page from Sphinx's table of contents of its version, or None for none.

        The table's first entry is the title's, which Sphinx links to ``#`` and which the archive page shows above
        the Contents; the Contents list the entries inside it, the headings below the title, then the entries after
        it, the other top-level headings of a version that has several. A version without a heading below its title
        gets none. Sphinx 9.2's markup of the table is read, which the tests of the archive page's Contents pin.
        Fallback: the list built from the doctree's sections in a ``doctree-resolved`` handler.

        Args:
            toc_html: The ``toc`` value of the context of the version's page.

        Raises:
            ArchiveError: The title's entry does not end.
        """
        title_entry = cls.TOC_TITLE_ENTRY_PATTERN.match(toc_html)
        if title_entry is None:
            return None  # without a heading Sphinx makes a list without entries
        # The end of the title's entry is the </li> that closes its <li>: the entries nested in it open and close
        # their own in between.
        depth = 0
        title_entry_close_tag = None
        for tag in cls.TOC_ENTRY_TAG_PATTERN.finditer(toc_html, title_entry.start()):
            depth += 1 if tag[0] == "<li>" else -1
            if depth == 0:
                title_entry_close_tag = tag
                break
        if title_entry_close_tag is None:
            raise ArchiveError("table of contents with an unclosed entry: %s", toc_html)
        # Inside the title's entry, after its link: the list of the headings below the title, if any.
        nested_list = toc_html[title_entry.end() : title_entry_close_tag.start()]
        entries_html = nested_list.removeprefix(cls.TOC_LIST_START).removesuffix(cls.TOC_LIST_END)
        entries_html += toc_html[title_entry_close_tag.end() :].removeprefix("\n").removesuffix(cls.TOC_LIST_END)
        return f"{cls.TOC_LIST_START}{entries_html}{cls.TOC_LIST_END}" if entries_html else None

    # --- pages ---

    def write_pages(self) -> dict[str, Path]:
        """Store the bodies and diffs not found in the cache, write every archive page into staging, and prune.

        Each page is written through the front's page guard. The cache then keeps only the entries this build used.

        Returns:
            The staged file of each page written, by its output path; a page that fails is left out.
        """
        for docname, body in self.bodies_by_docname.items():
            self.cache.store_version_body(self.version_keys_by_docname[docname], body)
        staged_paths_by_url: dict[str, Path] = {}
        site = self.sphinx_site.site
        for page in self.pages:
            staged_path = site.attempt(page.version.page_name, partial(self._stage_page, page))
            if staged_path is not None:
                staged_paths_by_url[make_doc_url(page.source_path)] = staged_path
        for diff_page in self.diff_pages:
            version = diff_page.version_page.version
            if diff_page.url not in self.cached_page_urls:
                self.cache.store_diff_html(
                    self.cache.make_diff_key(diff_page.previous_version, version), diff_page.diff_html
                )
            staged_path = site.attempt(version.page_name, partial(self._stage_diff_page, diff_page))
            if staged_path is not None:
                staged_paths_by_url[diff_page.url] = staged_path
        self.cache.prune()
        return staged_paths_by_url

    def _stage_page(self, page: SphinxPage) -> Path:
        """Return the staged file of a version's archive page, written from the archive template.

        Args:
            page: The archive page of a version.
        """
        body = self._find_body(page)
        if body is None:
            raise ArchiveError("no body made for the version's page")
        title_html, body_html = self._split_title(body.body_html, self.sphinx_site.docs.find_title(page.version))
        html = self._render_page(
            page,
            make_doc_url(page.source_path),
            title=self._read_title_text(title_html),
            title_html=title_html,
            contents_html=body.contents_html,
            body_html=body_html,
            has_diagram=page.has_mermaid and self.sphinx_site.can_draw_diagrams,
        )
        return stage_file(self.sphinx_site.staging_dir, html.encode())

    def _stage_diff_page(self, diff_page: DiffPage) -> Path:
        """Return the staged file of a diff page, written from the archive template.

        Its title is that of the version's page; its body is the line naming and linking the two versions, made in
        every build, then the diff.

        Args:
            diff_page: The diff page.
        """
        version = diff_page.version_page.version
        # A version without a body has no page of its own, whose error the page guard reports; its diff page still
        # gets the title the version's page would have had.
        version_body = self._find_body(diff_page.version_page)
        version_title_html, _ = self._split_title(
            version_body.body_html if version_body is not None else "", self.sphinx_site.docs.find_title(version)
        )
        title = f"{self.DIFF_TITLE_PREFIX}{self._read_title_text(version_title_html)}"
        diff_line_html = self.sphinx_site.docs.make_diff_line_html(version, diff_page.previous_version)
        html = self._render_page(
            diff_page.version_page,
            diff_page.url,
            title=title,
            title_html=f"<h1>{escape(title)}</h1>\n",
            contents_html=None,
            body_html=f'<p class="diff-versions">{diff_line_html}</p>\n{diff_page.diff_html}',
            has_diagram=False,
        )
        return stage_file(self.sphinx_site.staging_dir, html.encode())

    def _find_body(self, page: SphinxPage) -> ArchiveBody | None:
        """Return the body and the Contents of a version's archive page: from the cache, else those Sphinx made.

        None when the version was not found in the cache and Sphinx made no page for its source.

        Args:
            page: The archive page of a version.
        """
        return self.cached_bodies_by_docname.get(page.docname) or self.bodies_by_docname.get(page.docname)

    def _render_page(
        self,
        page: SphinxPage,
        page_url: str,
        *,
        title: str,
        title_html: str,
        contents_html: str | None,
        body_html: str,
        has_diagram: bool,
    ) -> str:
        """Return the HTML of an archive page.

        Args:
            page: The archive page of the version the page shows, whose chrome it shows.
            page_url: Site path of the page, which its addresses are relative to.
            title: The page's title, as text.
            title_html: The page's title as the heading above the chrome.
            contents_html: The Contents list; None for none.
            body_html: The body below the Contents.
            has_diagram: Whether the page loads the Mermaid script, for a diagram in its body.
        """
        sphinx_site = self.sphinx_site
        home_url = make_doc_url(SphinxSite.ROOT_DOC)
        return self.template_env.get_template(self.TEMPLATE_NAME).render(
            site_title=sphinx_site.docs.site_title,
            home_href=make_relative_url(home_url, page_url) if sphinx_site.has_root_page else None,
            latest_href=make_relative_url(make_doc_url(page.version.path), page_url),
            stylesheet_hrefs=[make_relative_url(url, page_url) for url in self.stylesheet_urls],
            title=title,
            title_html=title_html,
            chrome=page.chrome,
            contents_html=contents_html,
            body_html=body_html,
            mermaid_href=make_relative_url(self.MERMAID_SCRIPT_URL, page_url) if has_diagram else None,
        )

    @classmethod
    def _read_title_text(cls, title_html: str) -> str:
        """Return the text of a title's HTML, without the heading's ``¶`` link, for the page's ``<title>``.

        Args:
            title_html: The title as :meth:`_split_title` gives it.
        """
        return unescape(cls.TAG_PATTERN.sub("", cls.HEADERLINK_PATTERN.sub("", title_html))).strip()

    @classmethod
    def _split_title(cls, body_html: str, title: str) -> tuple[str, str]:
        """Return the HTML of an archive page's title and of the body without it.

        Sphinx 9.2's markup of the body's first heading is read, which a test of the archive page's title pins.
        Fallback: the title taken out of the doctree in a ``doctree-resolved`` handler and rendered on its own.

        Args:
            body_html: The body Sphinx made for the version.
            title: The text of the heading for a body without an ``<h1>``.
        """
        match = cls.TITLE_PATTERN.search(body_html)
        if match is None:
            return f"<h1>{escape(title)}</h1>\n", body_html
        return match[0], body_html[: match.start()] + body_html[match.end() :]
