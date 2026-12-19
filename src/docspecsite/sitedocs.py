"""The docs of one site build: their parsed versions, the parts built and which doc pages the build writes.

The build front makes it and hands it to the site renderer in the prepared input. The texts both renderers show on
the pages of older versions and on diff pages are made here, and each renderer only places them.

Docs: architecture/site/index.md#parts
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from html import escape
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar

from .codeindex import CodeIndex
from .config import ProjectConfig, SiteRendererName
from .diskcache import FrontMatterCache
from .docs import DOCS_DIR, Doc, make_string_tuple
from .docset import DocSet
from .history import History, Version
from .links import FrontMatterPath
from .markdown import MarkdownText
from .parts import Part
from .query import Backlink
from .rules import RuleSet
from .urls import (
    CODE_INDEX_DOC,
    encode_href_path,
    make_diff_url,
    make_doc_url,
    make_relative_url,
    make_version_url,
    map_reserved_owners,
)


@dataclass(frozen=True)
class OldBanner:
    """Banner of a page that shows a version other than the latest; each renderer's template places it.

    Docs: architecture/site/index.md#page-anatomy
    """

    LINK_TEXT: ClassVar[str] = "→ Latest version"

    version: Version
    """Version the page shows."""

    latest_url: str
    """Site-root-relative URL of the latest version's page."""

    @property
    def text(self) -> str:
        """Warning the banner shows before its link to the latest version: the version's date and short id."""
        return f"⚠ OLD VERSION — {self.version.date}, {self.version.short_id} — this is NOT the current spec."


class SiteDocs:
    """The docs of one build: their parsed versions, and which of their pages the build writes.

    Docs: architecture/site/index.md#parts
    """

    # Helpers
    front_matter_cache: FrontMatterCache
    """Cache of the front matter splits, so a rebuild parses no unchanged doc again."""

    # Read from the history
    docs_by_path_and_blob: dict[tuple[str, str], Doc]
    """Parsed docs by doc path and blob SHA hash, so each blob of a doc is parsed once."""

    latest_docs: DocSet
    """Latest version of each doc that is valid UTF-8."""

    # Arguments of __init__
    history: History
    """See :meth:`__init__`."""

    parts: frozenset[Part]
    """See :meth:`__init__`."""

    config: ProjectConfig
    """See :meth:`__init__`."""

    renderer: SiteRendererName
    """See :meth:`__init__`."""

    def __init__(
        self,
        history: History,
        parts: frozenset[Part],
        config: ProjectConfig,
        renderer: SiteRendererName,
        *,
        cache_dir: Path,
        cache_fingerprint: str,
    ) -> None:
        """Parse the latest version of each doc.

        Args:
            history: Doc versions at the build ref, without docs whose names are not valid UTF-8.
            parts: The parts of the site this build produces.
            config: The project settings. Their ``source_url`` gives the links to docs whose pages are not built, and
                their resolver the rules of each doc version.
            renderer: The site renderer that draws the site; its generated pages decide which doc paths are reserved.
            cache_dir: Directory holding the cache roots; the front matter splits are kept in a root of their own
                under it, one per set of built parts.
            cache_fingerprint: Docspecsite version fingerprint; cache entries made under another one are never read.
        """
        self.history = history
        self.parts = parts
        self.config = config
        self.renderer = renderer
        self.front_matter_cache = FrontMatterCache(cache_dir, cache_fingerprint, self.parts_label)
        self.docs_by_path_and_blob = {}
        latest_versions = (history.find_latest(path) for path in sorted(history.versions_by_path))
        self.latest_docs = DocSet(self.parse_doc_version(v) for v in latest_versions if history.is_decodable(v))

    def parse_doc_version(self, version: Version) -> Doc:
        """Return the parsed doc of a version; the parse is reused for the same blob.

        The doc gets the rules of the version's own path, by today's settings.

        Args:
            version: Decodable version of a doc; its path and blob key the reused parse.
        """
        key = (version.path, version.blob_sha)
        if key not in self.docs_by_path_and_blob:
            text = self.history.read_text(version)
            split = self.front_matter_cache.load_or_compute_front_matter_split(
                version.blob_sha, lambda: MarkdownText(text).split_front_matter()
            )
            self.docs_by_path_and_blob[key] = Doc.parse(
                version.path, text, self.config.resolver.resolve(version.path), split
            )
        return self.docs_by_path_and_blob[key]

    def resolve_rule_set(self, version: Version) -> RuleSet:
        """Return the rule set of a version: the one its own path gives by today's settings.

        Args:
            version: Version of a doc, whose path may be one the doc no longer has.
        """
        return self.config.resolver.resolve(version.path).rule_set

    def get_front_matter(self, version: Version) -> Mapping[str, object] | None:
        """Return the front matter of a version.

        The result is None when the version has none or is not valid UTF-8; its own pages report the latter.

        Args:
            version: Version whose front matter is wanted, e.g. a page's own version or a link's target version.
        """
        return self.parse_doc_version(version).front_matter if self.history.is_decodable(version) else None

    def find_title(self, version: Version) -> str:
        """Return the title of a version: its front matter's ``title``, else its path.

        A version without a front-matter block has its first level-1 heading as its title, else its file name without
        ``.md`` (:attr:`~docspecsite.docs.Doc.title`).

        Args:
            version: Version of a doc; one that is not valid UTF-8 has its path as its title.
        """
        return self.parse_doc_version(version).title if self.history.is_decodable(version) else version.path

    def make_old_banner(self, version: Version) -> OldBanner | None:
        """Return the banner of a page that shows a version; None for the latest version, which has none.

        Args:
            version: Version the page shows.
        """
        if self.history.is_latest(version):
            return None
        return OldBanner(version, make_doc_url(version.path))

    def read_latest_text(self, path: str) -> str | None:
        """Return the text of the latest version of a doc, or None when there is no such doc or it is not valid UTF-8.

        Args:
            path: Doc path relative to ``docs/``, as the vocabulary names its source docs.
        """
        latest = self.history.find_latest(path) if path in self.history.versions_by_path else None
        return self.history.read_text(latest) if latest is not None and self.history.is_decodable(latest) else None

    @property
    def home_doc(self) -> Doc | None:
        """The latest version of the home doc, ``index.md``; None when there is none."""
        return self.latest_docs.by_path.get("index.md")

    def get_home_field(self, key: str, default: str) -> str:
        """Return a front-matter field of the home doc as text.

        Args:
            key: Field to read, e.g. ``title``.
            default: Text returned when there is no home doc, it has no front matter or the field is missing.
        """
        home_doc = self.home_doc
        front_matter = home_doc.front_matter if home_doc else None
        return str((front_matter or {}).get(key, default))

    @property
    def site_title(self) -> str:
        """Title of the home doc; ``Docs`` when it has none."""
        return self.get_home_field("title", "Docs")

    @property
    def site_summary(self) -> str:
        """Summary of the home doc, for ``llms.txt``; empty when it has none."""
        return self.get_home_field("summary", "")

    @staticmethod
    def compute_doc_part(path: str) -> Part:
        """Return the part of the site a doc belongs to.

        The code reference index is the entry page of the code reference, so it belongs to the code part; every other
        doc belongs to the docs part.

        Args:
            path: Doc path relative to ``docs/``.
        """
        return Part.CODE if path == CODE_INDEX_DOC else Part.DOCS

    @classmethod
    def is_code_doc(cls, path: str) -> bool:
        """Return whether a doc belongs to the code part of the site.

        Args:
            path: Doc path relative to ``docs/``.
        """
        return cls.compute_doc_part(path) is Part.CODE

    @classmethod
    def is_versionless(cls, path: str) -> bool:
        """Return whether a doc has only its latest version shown.

        A doc of the code part follows the code, so it has no ``/v/`` pages, diff page or version picker.

        Args:
            path: Doc path relative to ``docs/``.
        """
        return cls.is_code_doc(path)

    @cached_property
    def reserved_owners_by_path(self) -> Mapping[str, str]:
        """The generated pages whose URL the page of a doc at a reserved path would take, by the doc's path.

        Paths are relative to ``docs/``; docs at other paths have no entry.
        """
        return MappingProxyType(map_reserved_owners(self.history.versions_by_path, {self.renderer}))

    def is_built_doc(self, path: str) -> bool:
        """Return whether the pages of a doc are built, given the parts built.

        A doc at a reserved path, whose page would take the URL of a generated page, is never built.

        Args:
            path: Doc path relative to ``docs/``.
        """
        return self.is_doc_part_built(path) and path not in self.reserved_owners_by_path

    def is_doc_part_built(self, path: str) -> bool:
        """Return whether the part of the site that a doc belongs to is built.

        Args:
            path: Doc path relative to ``docs/``.
        """
        return self.compute_doc_part(path) in self.parts

    @property
    def parts_label(self) -> str:
        """The names of the parts built, sorted and joined by ``+``, e.g. ``code+docs``."""
        return "+".join(sorted(self.parts))

    @property
    def is_docs_part_built(self) -> bool:
        """Whether the docs part is built, and with it the index pages and ``llms.txt``."""
        return Part.DOCS in self.parts

    @property
    def is_code_part_built(self) -> bool:
        """Whether the code part is built: the code reference pages and their entry page."""
        return Part.CODE in self.parts

    def find_front_matter_title(self, front_matter_path: FrontMatterPath) -> str:
        """Return the title a page shows for a path in a doc's front matter: the latest title of the doc it names.

        Args:
            front_matter_path: A path in ``related`` or ``redirect_to``; shown as written when it names no doc.
        """
        return self.latest_docs.titles.get(self.history.find_doc_path(front_matter_path.path), front_matter_path.text)

    def list_backlinks(self, path: str) -> tuple[Backlink, ...]:
        """Return the backlinks a doc's pages show: the latest docs linking to it, sorted by source.

        A linking doc whose pages are not built is left out, except a doc of the docs part in a build without that
        part (a code-only build, whose entry page shows it); so the code reference's entry page is left out of a build
        without the code part.

        Args:
            path: Path relative to ``docs/`` of the linked doc.
        """
        return tuple(
            backlink
            for backlink in self.latest_docs.backlinks_by_target.get(path, ())
            if self.is_built_doc(backlink.doc.path)
            or not (self.is_code_doc(backlink.doc.path) or self.is_docs_part_built)
        )

    def locate_doc(self, path: str) -> str | None:
        """Return the URL a link to a doc goes to, or None to show the link as text.

        It is the doc's latest page, site-root-relative, when its pages are built, else where
        :meth:`locate_unbuilt_doc` says. A doc missing from the history has no page anywhere: None.

        Args:
            path: Doc path relative to ``docs/``, e.g. from a ``Docs:`` line or of a doc linking to another.
        """
        if path not in self.history.versions_by_path:
            return None
        if self.is_built_doc(path):
            return make_doc_url(path)
        return self.locate_unbuilt_doc(path)

    def locate_doc_target(self, target: str) -> str | None:
        """Return the URL a link to a doc's heading goes to, with the anchor, or None to show the doc's path as text.

        It is where :meth:`locate_doc` says, when the anchor, if any, names a heading of the doc's latest version as
        the code check finds headings; a heading that does not exist gives None, as a doc that does not exist does.
        A ``Docs:`` line of a docstring is such a link.

        Docs: behavior/code-reference.md#requirements

        Args:
            target: Doc path relative to ``docs/``, with an optional ``#anchor``, such as a ``Docs:`` line's.
        """
        path, sep, anchor = target.partition("#")
        url = self.locate_doc(path)
        if url is None:
            return None
        if anchor:
            doc = self.latest_docs.by_path.get(path)
            if doc is None or anchor not in doc.body_markdown.collect_heading_anchors():
                return None
        return url + sep + anchor

    def make_version_page_url(self, version: Version) -> str:
        """Return the site path of the page the picker and diff pages link a version to.

        It is the doc's page for the latest version, else the version's ``/v/`` page.

        Args:
            version: Version of a doc whose pages are built.
        """
        if self.history.is_latest(version):
            return make_doc_url(version.path)
        return make_version_url(version.path, version.short_id)

    def find_diff_base(self, version: Version) -> Version | None:
        """Return the earlier version that the diff page of a version compares it with: the one just before it.

        None means the version has no diff page: a versionless doc's version and a doc's first version have none. A
        version that is not valid UTF-8 has no diff and is no version's previous one; its own pages report it.

        Args:
            version: Version whose diff page is considered.
        """
        if self.is_versionless(version.path):
            return None
        history = self.history
        previous = history.find_previous(version)
        if previous is None:
            return None
        return previous if history.is_decodable(previous) and history.is_decodable(version) else None

    def make_diff_line_html(self, version: Version, previous: Version) -> str:
        """Return the HTML of a diff page's line naming the versions it compares: "Changes from <label> to <label>".

        Each label links to that version's page, the older one's ``/v/`` page and the newer one's page as
        :meth:`make_version_page_url` gives it, with hrefs relative to the diff page. Each renderer places the line
        above its diff.

        Docs: architecture/site/index.md#the-renderer-seam

        Args:
            version: Version the diff page is for, the newer side.
            previous: Version just before ``version``, as :meth:`find_diff_base` returns it; the older side.
        """
        diff_url = make_diff_url(version.path, version.short_id)
        previous_href = escape(make_relative_url(make_version_url(previous.path, previous.short_id), diff_url))
        version_href = escape(make_relative_url(self.make_version_page_url(version), diff_url))
        return (
            f'Changes from <a href="{previous_href}">{escape(previous.label)}</a>'
            f' to <a href="{version_href}">{escape(version.label)}</a>'
        )

    def group_describing_docs(self, code_index: CodeIndex) -> dict[str, list[str]]:
        """Return the latest docs whose ``code`` front matter names a module or one of its elements, by module path.

        Each module's docs are in doc order, each once; an entry that names no element of the index stands for a
        module of its own name.

        Docs: behavior/code-reference.md#requirements

        Args:
            code_index: The code elements, which give the module of each entry.
        """
        paths_by_module: dict[str, list[str]] = {}
        for doc in self.latest_docs:
            # Ordered set of the module paths the doc's ``code`` entries name (an unresolved entry as itself).
            module_paths: dict[str, None] = {}
            for entry in make_string_tuple((doc.front_matter or {}).get("code")):
                target = code_index.get(entry)
                module_paths[target.module if target is not None else entry] = None
            for module_path in module_paths:
                paths_by_module.setdefault(module_path, []).append(doc.path)
        return paths_by_module

    def locate_unbuilt_doc(self, path: str) -> str | None:
        """Return the URL a link to a doc whose pages are not built goes to, or None to show the link as text.

        A doc of the docs part is linked from the code reference, so the link goes to the doc's Markdown file at the
        built commit on the repository host, given by ``source_url``; None when the settings have no ``source_url`` or
        the doc is not in the built commit (a working-tree doc). A doc of the code part is linked from the docs, which
        never link outside the site for it: None. A doc missing from the history has no page anywhere: None.

        Args:
            path: Doc path relative to ``docs/``, e.g. from a ``Docs:`` line, a doc whose ``code`` names a module or a
                link in a doc's body or front matter.
        """
        if path not in self.history.versions_by_path:
            return None
        if self.is_code_doc(path):
            return None  # the code part's entry page, linked from the docs
        source_url = self.config.source_url
        if not source_url:
            return None
        if f"{DOCS_DIR}{path}" not in self.history.tree:
            return None  # a working-tree doc, not in the built commit
        return f"{source_url}/blob/{self.history.head}/{DOCS_DIR}{encode_href_path(path)}"
