"""The site's URLs and the resolution of the docs' links to them.

The URL of each page, how one page links to another, and what the links written in the docs point to on the site,
like ``reverse`` and ``resolve`` in ``django.urls``. A link's target is resolved once, as a value every site renderer
maps to its own URL.

Docs: meta/linking.md
Docs: architecture/site/index.md#the-renderer-seam
"""

import posixpath
import re
import warnings
from collections.abc import Callable, Collection, Container, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Protocol
from urllib.parse import quote

from .codeindex import CodeIndex, CodeTarget
from .config import ProjectConfig, SiteRendererName
from .docs import DOCS_DIR, derive_doc_path, is_redirect, is_template, make_dir_index_path
from .errors import DocspecsiteWarning
from .history import History, Version
from .links import (
    OUTSIDE_REPO_MESSAGE,
    UNKNOWN_CODE_LINK_WARNING,
    CodeRef,
    FrontMatterPath,
    Ref,
    SiblingRef,
    parse_body_ref,
)
from .markdown import Marker
from .problems import Problem
from .rules import CODE_LINKS_OPTION, RuleSet

URL_SCHEME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
CODE_INDEX_DOC = "reference/code/index.md"
STATUS_PAGE = "status.html"
"""Site path of the status page, the index page of every doc's status; every page links to it when it is built."""

LLMS_TXT = "llms.txt"
"""Site path of the plain-text listing of the docs for agents."""

TAG_PAGES_DIR = "tags/"
"""Site directory of the index pages of the tags."""

COMPONENT_PAGES_DIR = "components/"
"""Site directory of the index pages of the components."""

CODE_PAGES_DIR = "reference/code/"
"""Site directory of the code reference pages, one per module."""

INDEX_TITLES: Mapping[str, str] = MappingProxyType(
    {"index.md": "Home", "reference/index.md": "Reference", CODE_INDEX_DOC: "Code reference"}
)
"""The directory index docs above every code page, from the top, with the title each breadcrumb shows when the doc
has none."""

SPHINX_CODE_PAGE = "index.html"
"""Name of a code page of the ``sphinx`` renderer in the directory of its module's dotted path."""

SPHINX_PAGES: Mapping[str, str] = MappingProxyType(
    {"search.html": "the search page", "genindex.html": "the general index"}
)
"""The pages the ``sphinx`` renderer adds by their site paths, each named for the user."""

SPHINX_STATIC_DIR = "_static/"
"""Site directory of the ``sphinx`` renderer's static files, also those of docspecsite."""

DIFF_PAGE_SUFFIX = ".diff.html"
"""End of a diff page's site path, after the short id of the newer version."""

VERSIONS_DIR_NAME = "v"
"""Name of the directory beside a doc's page that holds the pages of its versions and their diffs."""

RESERVED_PATH_MESSAGE = "reserved path: the doc's page would take the URL of %s"

MARKERS: Mapping[str, Marker] = MappingProxyType(
    {
        "newer": Marker("newer", "newer doc"),
        "moved": Marker("moved", "→ moved"),
        "code-current": Marker("code-current", "current code — may differ from this version"),
        "code-gone": Marker("code-gone", "no longer exists"),
        "not-found": Marker("not-found", "not found"),
    }
)


@dataclass(frozen=True)
class DocTarget:
    """A link's target that is a version of a doc: the page of that version, or the doc's latest page."""

    path: str
    """Doc path relative to ``docs/``."""

    version: Version | None
    """The version whose page the link goes to; None for the doc's latest page."""

    suffix: str = ""
    """``?query`` and ``#anchor`` of the link, kept as written; empty for none."""


@dataclass(frozen=True)
class CodeElementTarget:
    """A link's target that is an element of the code reference."""

    dotted_path: str
    """Full dotted path of the code element, as the code index holds it."""


@dataclass(frozen=True)
class FileTarget:
    """A link's target that is a file the site copies from under ``docs/``."""

    site_url: str
    """Site-root-relative URL of the file, its path within ``docs/``, with the link's ``?query`` and ``#anchor``."""


@dataclass(frozen=True)
class UrlTarget:
    """A link's target every renderer uses as it is.

    It is a web link, a bare anchor, a page on the repository host, or a file at a sibling repo's web address.
    """

    url: str
    """The URL, absolute or as written in the doc."""


type LinkTarget = DocTarget | CodeElementTarget | FileTarget | UrlTarget


@dataclass(frozen=True)
class ResolvedLink:
    """Where a link of a doc version goes, as a target each renderer maps to its own URL, with its markers."""

    target: LinkTarget | None
    """Where the link goes; None leaves the link text as plain text."""

    markers: tuple[Marker, ...] = ()
    """Labels shown after the link."""

    use_code_style: bool = False
    """Whether link text left without a target is shown as code, as a link to code would be."""


def make_doc_url(path: str) -> str:
    """Return the site URL of a doc: ``x/y.md`` becomes ``x/y.html``.

    Args:
        path: Doc path relative to ``docs/``; the URL of its latest page mirrors it.
    """
    return f"{path.removesuffix('.md')}.html"


def make_versions_dir(path: str) -> str:
    """Return the site directory of the version and diff pages of a doc, ``x/y/v/`` for ``x/y.md``.

    Args:
        path: Doc path relative to ``docs/``; the directory sits beside its page.
    """
    return f"{path.removesuffix('.md')}/{VERSIONS_DIR_NAME}/"


def is_index_page_path(path: str) -> bool:
    """Return whether a site path is that of an index page: a tag or component page, or the status board.

    Args:
        path: Site path relative to the site root.
    """
    return path == STATUS_PAGE or path.startswith((TAG_PAGES_DIR, COMPONENT_PAGES_DIR))


def is_sphinx_static_path(path: str) -> bool:
    """Return whether a site path is in the ``sphinx`` renderer's static files' directory, which it keeps for itself.

    Args:
        path: Site path relative to the site root.
    """
    return path.startswith(SPHINX_STATIC_DIR)


def find_reserved_owner(path: str, doc_paths: Container[str], renderers: Container[SiteRendererName]) -> str | None:
    """Return which generated pages a doc's page would take the URL of, or None when the doc's path is not reserved.

    Reserved are the status page's path, every path under the tag, component and code reference page directories but
    the code reference's entry page, and every path under the version page directory of another doc; when the
    ``sphinx`` renderer counts, also the paths of its search page and general index and every path under its static
    files' directory. The result names the pages for the user, such as ``the status board``.

    Docs: architecture/site/index.md#output-layout

    Args:
        path: Doc path relative to ``docs/``.
        doc_paths: Paths of every doc, relative to ``docs/``; a doc owns the version page directory beside its page.
        renderers: The site renderers whose generated pages count.
    """
    url = make_doc_url(path)
    if url == STATUS_PAGE:
        return "the status board"
    if url.startswith(TAG_PAGES_DIR):
        return "the tag pages"
    if url.startswith(COMPONENT_PAGES_DIR):
        return "the component pages"
    if url.startswith(CODE_PAGES_DIR) and path != CODE_INDEX_DOC:
        return "the code reference pages"
    for directory in PurePosixPath(path).parents:
        owner_path = f"{directory.parent}.md"
        if directory.name == VERSIONS_DIR_NAME and directory.parent.name and owner_path in doc_paths:
            return f"the version pages of {DOCS_DIR}{owner_path}"
    if SiteRendererName.SPHINX in renderers:
        if url in SPHINX_PAGES:
            return SPHINX_PAGES[url]
        if is_sphinx_static_path(url):
            return "the site's static files"
    return None


def map_reserved_owners(doc_paths: Collection[str], renderers: Container[SiteRendererName]) -> dict[str, str]:
    """Return which generated pages the page of each doc at a reserved path would take the URL of, by doc path.

    The owners are named as the ``find_reserved_owner`` function names them.

    Args:
        doc_paths: Paths of every doc, relative to ``docs/``; docs at paths that are not reserved get no entry.
        renderers: The site renderers whose generated pages count.
    """
    return {path: owner for path in doc_paths if (owner := find_reserved_owner(path, doc_paths, renderers)) is not None}


def make_version_url(path: str, vid: str) -> str:
    """Return the site URL of the page of a version of a doc.

    Args:
        path: Doc path relative to ``docs/``; the version pages sit in a ``v/`` directory beside its page.
        vid: :attr:`Version.short_id <docspecsite.history.Version.short_id>` of the version: a short commit SHA hash,
            or ``worktree`` for the working copy.
    """
    return f"{make_versions_dir(path)}{vid}.html"


def make_diff_url(path: str, vid: str) -> str:
    """Return the site URL of the diff page of a version of a doc.

    Args:
        path: Doc path relative to ``docs/``; the diff page sits beside its version pages.
        vid: :attr:`Version.short_id <docspecsite.history.Version.short_id>` of the newer version of the diff: a short
            commit SHA hash, or ``worktree``.
    """
    return f"{make_versions_dir(path)}{vid}{DIFF_PAGE_SUFFIX}"


def is_usable_tag(tag: str) -> bool:
    """Return whether a tag can name an index page file.

    It cannot contain ``/``, which would make a subdirectory, or NUL.

    Args:
        tag: Tag value from a doc's ``tags`` front matter.
    """
    return "/" not in tag and "\0" not in tag


def make_tag_url(tag: str) -> str:
    """Return the site path of the index page of a tag, ``tags/<tag>.html``.

    It is built from the decoded tag; see :func:`is_usable_tag`.

    Args:
        tag: Tag value from front matter, unencoded; it should pass :func:`is_usable_tag`.
    """
    return f"{TAG_PAGES_DIR}{tag}.html"


def make_component_url(component_id: str) -> str:
    """Return the site path of the index page of a component, ``components/<id>.html``.

    A ``/`` in the id makes subdirectories.

    Args:
        component_id: Component id from a doc's or code module's ``components``, unencoded.
    """
    return f"{COMPONENT_PAGES_DIR}{component_id}.html"


def encode_href_path(path: str) -> str:
    """Return a site or repo path as an href, with each ``/``-separated part percent-encoded.

    Args:
        path: Unencoded site or repo path, such as a tag index URL or a source file; ``/`` separators are kept.
    """
    return "/".join(quote(part, safe="") for part in path.split("/"))


def make_code_url(target: CodeTarget) -> str:
    """Return the site URL of the reference page of a code element, with the anchor of its member if it has one.

    Args:
        target: Where the element is shown: its module names the page, its anchor (if any) the member on it.
    """
    url = f"{CODE_PAGES_DIR}{target.module}.html"
    return f"{url}#{target.anchor}" if target.anchor else url


def make_sphinx_code_url(target: CodeTarget) -> str:
    """Return the site URL of a code element on the ``sphinx`` renderer's code reference, with its anchor if it has one.

    A module's page is ``reference/code/<dotted path with "/" for ".">/index.html``, packages and modules alike.

    Args:
        target: Where the element is shown: its module names the page, its anchor (if any) the element on it.
    """
    url = f"{CODE_PAGES_DIR}{target.module.replace('.', '/')}/{SPHINX_CODE_PAGE}"
    return f"{url}#{target.anchor}" if target.anchor else url


def split_suffix(href: str) -> tuple[str, str]:
    """Split an href into its path and its ``?query`` and ``#anchor`` part.

    Either part is empty when the href has none.

    Args:
        href: Link target as written in a doc, or a site-root-relative URL; it is cut at its first ``?`` or ``#``.
    """
    cut = min((i for i in (href.find("?"), href.find("#")) if i >= 0), default=len(href))
    return href[:cut], href[cut:]


def make_relative_url(url: str, page_url: str) -> str:
    """Return a site-root-relative URL made relative to a page.

    External URLs and bare anchors are returned unchanged.

    Args:
        url: Site-root-relative URL to link to, possibly with ``?query`` or ``#anchor``; external URLs and bare
            anchors pass through.
        page_url: Site path of the page that holds the link; the result is relative to its directory.
    """
    if URL_SCHEME_PATTERN.match(url) or url.startswith(("#", "?")):
        return url
    path, suffix = split_suffix(url)
    return posixpath.relpath(path, posixpath.dirname(page_url) or ".") + suffix


class DocPages(Protocol):
    """Which doc pages a build writes, and where links to the docs whose pages it does not write go."""

    def is_built_doc(self, path: str) -> bool:
        """Return whether the build writes the pages of a doc.

        Args:
            path: Doc path relative to ``docs/``.
        """
        ...

    def is_versionless(self, path: str) -> bool:
        """Return whether a doc has only its latest page: a link to it from an old version goes there.

        Args:
            path: Doc path relative to ``docs/``.
        """
        ...

    def locate_unbuilt_doc(self, path: str) -> str | None:
        """Return the external URL a link to a doc whose pages are not built goes to; None for text.

        Args:
            path: Doc path relative to ``docs/``.
        """
        ...


class Resolver:
    """Resolver of the links of doc versions to targets and markers; it issues warnings about unresolvable links."""

    # Existing paths
    dirs: frozenset[str]
    """Repo paths of the directories that hold a file or a doc."""

    # Warnings
    is_dropped_repo_link_reported: bool
    """Whether a repository link turned into plain text has been warned about; only the first one is."""

    issued_warnings: set[str]
    """Texts of the warnings issued so far, each issued once."""

    # Arguments of __init__
    history: History
    """See :meth:`__init__`."""

    code: CodeIndex | None
    """See :meth:`__init__`."""

    config: ProjectConfig
    """See :meth:`__init__`."""

    front_matter_of: Callable[[Version], Mapping[str, object] | None]
    """See :meth:`__init__`."""

    doc_pages: DocPages
    """See :meth:`__init__`."""

    found_files: frozenset[str]
    """See :meth:`__init__`."""

    unbuilt_part_files: frozenset[str]
    """See :meth:`__init__`."""

    should_warn_on_dropped_repo_link: bool
    """See :meth:`__init__`."""

    def __init__(
        self,
        history: History,
        code: CodeIndex | None,
        config: ProjectConfig,
        front_matter_of: Callable[[Version], Mapping[str, object] | None],
        *,
        doc_pages: DocPages,
        found_files: frozenset[str],
        unbuilt_part_files: frozenset[str],
        should_warn_on_dropped_repo_link: bool = True,
    ) -> None:
        """Prepare to resolve links against the docs, found files and code of the ref.

        Docs: behavior/commands/build.md#what-the-build-does

        Args:
            history: Doc versions at the build ref; decide which docs exist, which version a link from an old version
                goes to, and which commit repository links point at.
            code: Public code elements that ``code:`` links may name, empty when the code is not loaded; None when the
                code part is not built: ``code:`` links are then code-styled plain text, without a warning.
            config: Settings whose ``source_url`` is the base URL of the repository on its host, to which
                ``tree/<commit>/...`` or ``blob/<commit>/...`` is appended for links to repo files outside the site;
                without it such links are plain text. Its ``sibling_repos`` give the web addresses for links to
                sibling repos.
            front_matter_of: Gives the front matter of a link's target version, to mark links to redirect docs; None
                when it did not load.
            doc_pages: Tells which docs have their pages built and which have only a latest page, and where a link
                to a doc whose pages are not built goes (plain text without a warning when nowhere).
            found_files: Repo paths of the files a link may lead to, besides the docs: the files of the ref's tree
                that the site does not leave out, and the files under ``docs/`` that it copies (also from the working
                tree). Those under ``docs/``, outside the doc templates, are linked on the site, the others on the
                repository host.
            unbuilt_part_files: Repo paths under ``docs/`` of files in found_files that the site does not copy because
                their part is not built; they are linked on the repository host like files outside ``docs/``.
            should_warn_on_dropped_repo_link: Whether to warn about the first repository link of a latest version
                turned into plain text for want of a ``source_url``; false when the caller reports the missing setting
                itself.
        """
        self.history = history
        self.code = code
        self.config = config
        self.front_matter_of = front_matter_of
        self.issued_warnings = set()
        self.doc_pages = doc_pages
        self.found_files = found_files
        self.unbuilt_part_files = unbuilt_part_files
        self.should_warn_on_dropped_repo_link = should_warn_on_dropped_repo_link
        self.is_dropped_repo_link_reported = False
        self.dirs = self.collect_directories(
            [*found_files, *(f"{DOCS_DIR}{path}" for path in history.versions_by_path)]
        )

    @staticmethod
    def collect_directories(paths: list[str]) -> frozenset[str]:
        """Return every directory that contains one of the paths.

        For ``a/b/c`` these are ``a`` and ``a/b``.

        Args:
            paths: Repo-relative file paths, from the tree, the extra files and the docs; only their parent directories
                are returned.
        """
        return frozenset(directory for path in paths for directory in list_ancestor_directories(path))

    def resolve_rule_set(self, version: Version) -> RuleSet:
        """Return the rule set of a version: the one its own path gives by today's settings.

        It says whether a version's front matter marks a redirect doc, and whether its unknown code links are reported.

        Args:
            version: Version of a doc, whose path may be one the doc no longer has.
        """
        return self.config.resolver.resolve(version.path).rule_set

    def warn(self, version: Version, message: str, *values: object) -> None:
        """Issue a warning about a version if it is the latest version of its doc.

        A warning already issued by this resolver is not issued again.

        Args:
            version: Version holding the problem link; warnings about older versions are dropped.
            message: Static ``%``-style template of what is wrong with the link, prefixed with the doc path and
                version id in the warning.
            values: Values filled into ``message``.
        """
        if not self.history.is_latest(version):
            return
        warning = DocspecsiteWarning("docs/%s@%s: " + message, version.path, version.short_id, *values)
        if str(warning) not in self.issued_warnings:
            self.issued_warnings.add(str(warning))
            warnings.warn(warning, stacklevel=2)

    def resolve_repo_link(self, version: Version, href: str, rest: str) -> ResolvedLink:
        """Return a link on the repository host, or plain text if no ``source_url`` is configured.

        The first link of a latest version turned into plain text issues a
        :exc:`~docspecsite.errors.DocspecsiteWarning` naming its version and ``href``, unless
        :attr:`should_warn_on_dropped_repo_link` is false; later ones and those of older versions issue none.

        Args:
            version: Version holding the link; named in the warning, and only a latest version is warned about.
            href: Link as written in the version; named in the warning.
            rest: Path after the source URL, e.g. ``blob/<commit>/<repo path>#anchor``.
        """
        source_url = self.config.source_url
        if source_url:
            return ResolvedLink(UrlTarget(f"{source_url}/{rest}"))
        if (
            self.should_warn_on_dropped_repo_link
            and not self.is_dropped_repo_link_reported
            and self.history.is_latest(version)
        ):
            self.is_dropped_repo_link_reported = True
            self.warn(
                version,
                "%s has no source_url: links to repository files, such as %s, are plain text",
                ProjectConfig.CONFIG_FILE,
                href,
            )
        return ResolvedLink(None)


class PageLinks:
    """Resolver of the links of one doc version to their targets and markers."""

    # Constants
    WEB_API_SCHEME_PATTERN = re.compile(r"^web-api:", re.IGNORECASE)
    """Scheme of a link to the web API, shown as plain text."""

    # Arguments of __init__
    resolver: Resolver
    """See :meth:`__init__`."""

    version: Version
    """See :meth:`__init__`."""

    def __init__(self, resolver: Resolver, version: Version) -> None:
        """Prepare to resolve the links of a version.

        Args:
            resolver: Resolver holding the docs, files and code that links are resolved against, and the warnings
                issued so far.
            version: Version holding the links; relative paths resolve against its doc, it picks the target versions,
                and only warnings about the latest version are issued.
        """
        self.resolver = resolver
        self.version = version

    def resolve_link(self, href: str) -> ResolvedLink:
        """Return the target and markers of a link of the version.

        A link that cannot be resolved becomes plain text (no target), with
        a :exc:`~docspecsite.errors.DocspecsiteWarning` if the version is the latest. Web links and bare anchors are
        returned unchanged.

        Args:
            href: Link target as written in the version's body (as
                :meth:`~docspecsite.markdown.MarkdownText.extract_links` returns it).
        """
        return self._resolve_href(href, may_lead_to_sibling=True)

    def resolve_front_matter_path(self, front_matter_path: FrontMatterPath) -> ResolvedLink:
        """Return the target and markers of a path in the version's front matter, as for a body link to it.

        So the target version and the markers match a body link's, and an old version's entry goes to the version
        current then. Unlike a body link, a path to a sibling repo has no target, whether or not the repo is listed.

        Args:
            front_matter_path: A path in ``related`` or ``redirect_to``.
        """
        # posixpath.relpath would resolve a path that leaves the repo against the working directory.
        way_up_to_docs = "../" * self.version.path.count("/")
        return self._resolve_href(
            way_up_to_docs + front_matter_path.path + front_matter_path.anchor_suffix,
            may_lead_to_sibling=False,
        )

    def _resolve_href(self, href: str, *, may_lead_to_sibling: bool) -> ResolvedLink:
        """Return the target and markers of a link, as :meth:`resolve_link` says.

        Args:
            href: Link target relative to the version's doc.
            may_lead_to_sibling: Whether a link to a listed sibling repo goes to the repo's web address. When false,
                it is a link that points outside the repository.
        """
        if self.WEB_API_SCHEME_PATTERN.match(href):
            return ResolvedLink(None)
        ref = parse_body_ref(self.version.repo_path, href, 0)
        if ref is None:
            return ResolvedLink(UrlTarget(href))
        if isinstance(ref, Problem):
            self.resolver.warn(self.version, "%s", ref.message)
            return ResolvedLink(None)
        if isinstance(ref, SiblingRef):
            address = self.resolver.config.sibling_repos.get(ref.repo_name) if may_lead_to_sibling else None
            return self._resolve_sibling_link(ref, address)
        if isinstance(ref, CodeRef):
            return self.resolve_code_link(ref)
        return self.resolve_path_link(ref, href)

    def _resolve_sibling_link(self, ref: SiblingRef, address: str | None) -> ResolvedLink:
        """Resolve a link to a sibling repo by the repo's web address, without reading that repo.

        It goes to the address, followed by the path in the repo and the link's ``?query`` and ``#anchor``, with no
        marker. A link without an address is plain text, with a warning if the version is the latest.

        Docs: architecture/history.md#links-to-sibling-repos

        Args:
            ref: Parsed link to a sibling repo.
            address: Web address of the repo in today's ``sibling_repos`` setting, or None when the link may not lead
                there: the repo is not listed, or the link is a front-matter path.
        """
        if address is None:
            self.resolver.warn(self.version, "%s", OUTSIDE_REPO_MESSAGE.format(href=ref.href))
            return ResolvedLink(None)
        url = f"{address}/{ref.path}" if ref.path else address
        _, suffix = split_suffix(ref.href)
        return ResolvedLink(UrlTarget(url + suffix))

    def resolve_code_link(self, ref: CodeRef) -> ResolvedLink:
        """Resolve a ``code:`` link to its code element, or to plain text with a marker if unknown.

        An older version's link gets the "current code" marker. Without the code part (:attr:`Resolver.code` is None)
        it is plain text in code style, with no marker and no warning. An unknown element gives no warning in a version
        whose rule set has ``code_links = "unchecked"``.

        Docs: behavior/code-reference.md#requirements

        Args:
            ref: Parsed ``code:`` link whose dotted path is looked up.
        """
        if self.resolver.code is None:
            return ResolvedLink(None, use_code_style=True)
        if ref.dotted_path not in self.resolver.code:
            if self.resolver.resolve_rule_set(self.version).get(CODE_LINKS_OPTION).should_report_unknown_links:
                self.resolver.warn(self.version, UNKNOWN_CODE_LINK_WARNING, ref.dotted_path)
            return ResolvedLink(None, (MARKERS["code-gone"],))
        markers = () if self.resolver.history.is_latest(self.version) else (MARKERS["code-current"],)
        return ResolvedLink(CodeElementTarget(ref.dotted_path), markers)

    def resolve_path_link(self, ref: Ref, href: str) -> ResolvedLink:
        """Resolve a local link.

        It goes to a site page, a file the site copies or the repository host. A file of a part that is not
        built is linked on the repository host like a file outside ``docs/``. A target that is neither a doc nor a found
        file becomes plain text with the "not found" marker. Repository links use the version's commit (the
        ref's head for the working copy).

        Args:
            ref: Parsed local link; its repo-relative target decides where the link goes.
            href: Link as written in the version; gives the ``?query`` and ``#anchor`` to keep, and the warning text.
        """
        resolver = self.resolver
        path, suffix = split_suffix(href)
        if not path:
            return ResolvedLink(UrlTarget(href))
        target = ref.target
        # The docs root has no "docs/" prefix to derive from; its doc path is empty, so its index doc is found.
        doc_path = "" if target == DOCS_DIR.removesuffix("/") else derive_doc_path(target)
        if doc_path is not None:
            if target in resolver.dirs:
                doc_path = resolver.history.find_doc_path(doc_path)
            if doc_path in resolver.history.versions_by_path:
                return self.resolve_doc_link(doc_path, suffix)
        commit_sha = self.version.commit.sha if self.version.commit is not None else resolver.history.head
        if target == ".":
            return resolver.resolve_repo_link(self.version, href, f"tree/{commit_sha}{suffix}")
        if target in resolver.dirs:
            return resolver.resolve_repo_link(self.version, href, f"tree/{commit_sha}/{target}{suffix}")
        if target not in resolver.found_files:
            resolver.warn(self.version, "unresolvable link: %s", href)
            return ResolvedLink(None, (MARKERS["not-found"],))
        # A found file under docs/ is one the site copies, whatever its name, unless it is a doc template or its part
        # is not built.
        if doc_path is not None and not is_template(doc_path) and target not in resolver.unbuilt_part_files:
            return ResolvedLink(FileTarget(target.removeprefix(DOCS_DIR) + suffix))
        return resolver.resolve_repo_link(self.version, href, f"blob/{commit_sha}/{target}{suffix}")

    def resolve_doc_link(self, path: str, suffix: str) -> ResolvedLink:
        """Resolve a link from the version to a doc.

        It goes to the version current when the linking version was written; from the latest version it goes to the
        latest page. Markers flag newer docs and redirect docs. A doc whose pages are not built is linked where
        :attr:`Resolver.doc_pages` says, or is plain text, with no warning. A versionless doc (the code reference
        index) has no old versions: a link to it from an old version goes to its latest page with the "current code"
        marker.

        Args:
            path: Path of the linked doc relative to ``docs/``; it must be a doc of the history.
            suffix: ``?query`` and ``#anchor`` of the link, kept with the target; may be empty.
        """
        doc_pages = self.resolver.doc_pages
        if not doc_pages.is_built_doc(path):
            url = doc_pages.locate_unbuilt_doc(path)
            return ResolvedLink(UrlTarget(url + suffix) if url is not None else None)
        history = self.resolver.history
        if doc_pages.is_versionless(path) and not history.is_latest(self.version):
            return ResolvedLink(DocTarget(path, None, suffix), (MARKERS["code-current"],))
        markers: list[Marker] = []
        if history.is_latest(self.version):
            target_version = history.find_latest(path)
            target = DocTarget(path, None, suffix)
        else:
            contemporary = history.find_contemporary(path, self.version)
            if contemporary is None:
                target_version = history.find_latest(path)
                target = DocTarget(path, None, suffix)
                markers.append(MARKERS["newer"])
            else:
                target_version = contemporary
                target = DocTarget(path, contemporary, suffix)
        front_matter = self.resolver.front_matter_of(target_version) or {}
        if is_redirect(front_matter, self.resolver.resolve_rule_set(target_version)):
            markers.append(MARKERS["moved"])
        return ResolvedLink(target, tuple(markers))


def is_relative_down(path: str) -> bool:
    """Return whether a path is a non-empty relative path without ``..`` or NUL.

    Args:
        path: Site path to be written under the output directory, or a page URL to be linked as an index.
    """
    pure = PurePosixPath(path)
    return bool(path) and "\0" not in path and not pure.is_absolute() and ".." not in pure.parts


def list_ancestor_directories(path: str) -> list[str]:
    """Return the ancestor directories of a path, shortest first.

    For ``a/b/c`` these are ``a`` and ``a/b``.

    Args:
        path: Slash-separated file path, repo- or site-relative; an empty result means it has no directory part.
    """
    parts = path.split("/")
    return ["/".join(parts[:i]) for i in range(1, len(parts))]


def list_index_paths_above(path: str, doc_paths: Container[str]) -> list[str]:
    """Return the paths of the directory index docs above a doc, the docs root's first.

    They are the ``index.md`` of every directory above the doc, its own directory included, that is a doc; an
    ``index.md`` is not above itself. The breadcrumb links them, and the last one is the doc's parent in the
    navigation.

    Args:
        path: Doc path relative to ``docs/``.
        doc_paths: Paths of the docs relative to ``docs/``; an index doc not in it is left out.
    """
    index_paths = (make_dir_index_path(directory) for directory in ["", *list_ancestor_directories(path)])
    return [index_path for index_path in index_paths if index_path != path and index_path in doc_paths]
