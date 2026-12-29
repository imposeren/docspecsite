"""The renderer seam: what the build front hands a site renderer, and what the renderer gives back.

The build front loads everything a renderer must not decide twice and passes it as one :class:`PreparedSite`; a
:class:`SiteRenderer` places it on pages and returns a :class:`RenderedSite`, the list of the site's files, which the
front writes.

Docs: architecture/site/index.md#the-renderer-seam
"""

import pkgutil
import tempfile
import warnings
from abc import ABC, abstractmethod
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar, Protocol

from .coderef import Codebase
from .config import ProjectConfig, SiteRendererName
from .docs import DOCS_DIR
from .errors import DocspecsiteError, DocspecsiteWarning
from .indexes import SiteIndex
from .sitedocs import SiteDocs
from .urls import LLMS_TXT, RESERVED_PATH_MESSAGE, Resolver, list_ancestor_directories

VENDOR_ENV = "DOCSPECSITE_VENDOR_DIR"
"""Environment variable naming the directory of the vendored third-party files the site uses."""

MERMAID_DIR = "mermaid"
"""Directory of the Mermaid bundle in the vendored files' directory."""

MERMAID_SCRIPT = "mermaid.min.js"
"""File name of the Mermaid script, in the bundle and in the site."""

MERMAID_LICENSE = "LICENSE"
"""File name of the Mermaid licence in the bundle."""

MERMAID_SITE_LICENSE = "mermaid.LICENSE.txt"
"""File name of the Mermaid licence in the site."""


class ReservedPathError(DocspecsiteError):
    """Error for a doc whose page would take the URL of a generated page."""


class RendererError(DocspecsiteError):
    """Error for a site renderer that failed as a whole, which stops the build; its text starts with the renderer."""


class PageCountLabel(StrEnum):
    """What a count of pages in the build's summary line counts."""

    RENDERED = "rendered"
    """Pages whose bodies were rendered in this build."""

    FROM_CACHE = "from cache"
    """Pages whose bodies came from an earlier build."""


class PageAttempt(Protocol):
    """How the build front runs the making of one page or file, keeping an error local to it."""

    is_strict: bool
    """Whether the build stops at the first error of a page, internal error or warning (``--strict``), so that the
    guard raises instead of recording."""

    def __call__[T](
        self, name: str, make: Callable[[], T], *, shown_dirs: Mapping[Path, str] = MappingProxyType({})
    ) -> T | None:
        """Call a function and return its result, or None when it fails; the front records the failure.

        Args:
            name: Name of the page or file in error lines and warnings, e.g. ``docs/<path>@<id>``.
            make: Builds the page, its HTML or another site file.
            shown_dirs: Absolute directories that the failure's message names in another form, each with the text
                that replaces its path and the ``/`` after it.
        """
        ...


@dataclass(frozen=True)
class PageCount:
    """One count of the build's summary line."""

    label: PageCountLabel
    """What is counted."""

    count: int
    """How many pages."""


@dataclass(frozen=True)
class RenderedSite:
    """What a renderer made: the site's files, ready in the staging directory."""

    files: Mapping[str, Path]
    """The file that holds each file of the site, by output path relative to the output directory: one staged in the
    staging directory, or a working-tree file under ``docs/`` that is copied as it is."""

    page_paths: frozenset[str]
    """Output paths of the files that are pages, counted in the summary line."""

    counts: tuple[PageCount, ...]
    """The labelled counts of the pages, in the order the summary line shows them."""


def stage_file(staging_dir: Path, data: bytes) -> Path:
    """Write a site file into the staging directory and return the staged file.

    The staged file gets a new name of its own, so no output path can lead out of the directory.

    Args:
        staging_dir: The build's staging directory, :attr:`PreparedSite.staging_dir`.
        data: Contents of the site file.
    """
    with tempfile.NamedTemporaryFile(dir=staging_dir, delete=False) as staged:
        staged.write(data)
    return Path(staged.name)


@dataclass(frozen=True)
class PreparedSite:
    """Everything the build front prepares for a renderer: the docs, the code, the links, the files and the output."""

    docs: SiteDocs
    """The docs, their history and the parts built."""

    config: ProjectConfig
    """The project settings, with only the known ``code_components``."""

    resolver: Resolver
    """The version-aware target and marker of each link of the docs."""

    codebase: Codebase | None
    """The project code at the ref; None when the code part is not built or the code cannot be loaded."""

    changed_code_paths: frozenset[str]
    """Repo paths of the code files that differ from the built revision's; their pages have no source links."""

    site_index: SiteIndex | None
    """The index entries and their grouping, and the ``llms.txt`` text; None in a build without the docs part."""

    docs_files: Mapping[str, Path]
    """The staged file of each non-Markdown file under ``docs/`` that the site copies, by its repo path."""

    vendor_dir: Path | None
    """Directory of the vendored third-party files the site uses; None means there are none."""

    cache_dir: Path
    """Directory in the checked repo where a renderer keeps what it reuses between builds."""

    cache_fingerprint: str
    """Docspecsite version fingerprint, computed once per build; a renderer's cache entries made under another one are
    never read."""

    staging_dir: Path
    """Directory where the renderer stages the site's files (:func:`stage_file`); the front removes it."""

    attempt: PageAttempt
    """The front's page guard, which runs the making of each page or file so that an error stays local to it and
    ``--strict`` stops at the first."""

    def report_reserved_docs(self) -> None:
        """Record an error, through the page guard, for each doc of a built part at a reserved path.

        Such a doc gets no page: its page would take the URL of a generated page. Each is named ``docs/<path>``.
        """
        for path, owner in sorted(self.docs.reserved_owners_by_path.items()):
            if self.docs.is_doc_part_built(path):
                self.attempt(f"{DOCS_DIR}{path}", partial(self.refuse_reserved_doc, owner))

    @staticmethod
    def refuse_reserved_doc(owner: str) -> None:
        """Fail the page of a doc at a reserved path.

        Args:
            owner: The generated pages whose URL the doc's page would take, for the error message.

        Raises:
            ReservedPathError: Always.
        """
        raise ReservedPathError(RESERVED_PATH_MESSAGE, owner)

    def make_llms_txt(self) -> bytes | None:
        """Return the contents of the site's ``llms.txt``, made through the page guard under that name.

        None when the docs part is not built, or when making it failed (the page guard recorded the error).
        """
        site_index = self.site_index
        if site_index is None:
            return None
        return self.attempt(LLMS_TXT, lambda: site_index.make_llms_txt(self.docs.site_summary).encode())

    def load_mermaid_bundle(self) -> dict[str, bytes] | None:
        """Return the vendored Mermaid script and its licence by file name, or None when the bundle is not found.

        The renderer places them where its pages load them. A missing bundle is warned about, and the diagrams are then
        shown as source.
        """
        directory = self.vendor_dir / MERMAID_DIR if self.vendor_dir is not None else None
        script_file = directory / MERMAID_SCRIPT if directory is not None else None
        if directory is None or script_file is None or not script_file.is_file():
            where = f"in {directory}" if directory is not None else f"({VENDOR_ENV} is not set)"
            warnings.warn(
                DocspecsiteWarning("mermaid bundle not found %s; diagrams are shown as source", where), stacklevel=1
            )
            return None
        files = {MERMAID_SCRIPT: script_file.read_bytes()}
        license_file = directory / MERMAID_LICENSE
        if license_file.is_file():
            files[MERMAID_SITE_LICENSE] = license_file.read_bytes()
        return files

    def select_copied_files(
        self,
        generated_files: Collection[str],
        warning: str,
        *,
        is_reserved_path: Callable[[str], bool] | None = None,
    ) -> dict[str, Path]:
        """Return the copied files under ``docs/`` by site path, without those whose path the generated files take.

        A path is taken when it is a generated file's or one of its directories, or when a generated file's path is
        one of its own directories. Each file left out is warned about.

        Args:
            generated_files: Site paths of the site's generated files.
            warning: Template of the warning for a file left out, filled with the file's repo path.
            is_reserved_path: Whether the renderer keeps a site path for its own files, also when no generated file
                has it; None keeps none.
        """
        generated_dirs = {directory for path in generated_files for directory in list_ancestor_directories(path)}
        copied_files: dict[str, Path] = {}
        for path, staged_file in self.docs_files.items():
            site_path = path.removeprefix(DOCS_DIR)
            if (
                site_path in generated_files
                or site_path in generated_dirs
                or any(directory in generated_files for directory in list_ancestor_directories(site_path))
                or (is_reserved_path is not None and is_reserved_path(site_path))
            ):
                warnings.warn(DocspecsiteWarning(warning, path), stacklevel=1)
                continue
            copied_files[site_path] = staged_file
        return copied_files


class SiteRenderer(ABC):
    """A site renderer: it turns the prepared input into the site's files."""

    IMPORT_PATHS: ClassVar[Mapping[SiteRendererName, str]] = MappingProxyType(
        {
            SiteRendererName.SPHINX: "docspecsite.sphinx.renderer:SphinxRenderer",
            SiteRendererName.INTERNAL: "docspecsite.internal_renderer:InternalRenderer",
        }
    )
    """Where each renderer's class is, as ``<module>:<class>``; its module is imported only when it is used."""

    @classmethod
    def load(cls, name: SiteRendererName) -> SiteRenderer:
        """Return the site renderer of a name, importing its module only now.

        Args:
            name: The renderer to use.

        Raises:
            ModuleNotFoundError: A module that the renderer imports is not installed.
            TypeError: The renderer's import path does not name a site renderer class.
        """
        renderer_class = pkgutil.resolve_name(cls.IMPORT_PATHS[name])
        if not (isinstance(renderer_class, type) and issubclass(renderer_class, SiteRenderer)):
            raise TypeError(f"{cls.IMPORT_PATHS[name]} is not a site renderer")
        return renderer_class()

    @abstractmethod
    def render(self, site: PreparedSite) -> RenderedSite:
        """Return the site's files made from the prepared input.

        Args:
            site: The docs, code, links and files the build front prepared.
        """
