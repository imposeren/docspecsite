"""The `sphinx` renderer: Sphinx run in-process, in a build directory of its own, over a source tree of the docs.

Docs: architecture/site/sphinx.md
Docs: architecture/site/sphinx.md#output-layout-of-the-sphinx-renderer
Docs: architecture/site/archive-pages.md#archive-pages
"""

import io
import posixpath
import tempfile
from collections.abc import Mapping
from pathlib import Path

from sphinx.application import Sphinx
from sphinx.util.docutils import docutils_namespace, patch_docutils

from docspecsite.docs import DOC_SUFFIX, DOCS_DIR
from docspecsite.errors import InternalErrorWarning
from docspecsite.site_renderers import (
    PageCount,
    PageCountLabel,
    PreparedSite,
    RenderedSite,
    RendererError,
    SiteRenderer,
    stage_file,
)
from docspecsite.urls import LLMS_TXT, SPHINX_STATIC_DIR, is_sphinx_static_path, make_doc_url

from .archive import SphinxArchive
from .code import SphinxCode
from .index_pages import SphinxIndexPages
from .logs import SphinxWarnings
from .site import SphinxSite


class SphinxRenderer(SiteRenderer):
    """The `sphinx` renderer."""

    def render(self, site: PreparedSite) -> RenderedSite:
        """Return the site's files, made by one :class:`SphinxBuild` from the prepared input.

        The build works in a new directory in the system's temporary directory, removed afterwards, also when the
        build fails.

        Args:
            site: The docs, code, links and files the build front prepared.

        Raises:
            RendererError: Sphinx failed; the exception was first issued as an internal error.
        """
        with tempfile.TemporaryDirectory(prefix=SphinxBuild.TEMP_DIR_PREFIX, ignore_cleanup_errors=True) as temp_dir:
            # Resolved as Sphinx resolves its source directory, so Sphinx's locations start with it.
            return SphinxBuild(site, Path(temp_dir).resolve()).run()


class SphinxBuild:
    """One build of the `sphinx` renderer, in a new Sphinx build directory of its own."""

    # Names
    NAME = "sphinx"
    """Name of the renderer in error lines."""

    TEMP_DIR_PREFIX = "docspecsite-sphinx-"
    """Name prefix of a build directory in the system's temporary directory."""

    # Paths in the build directory
    DOCTREE_DIR = "doctrees"
    """Directory of Sphinx's environment and doctrees."""

    OUTPUT_DIR = "html"
    """Directory Sphinx writes the site to."""

    SOURCE_DIR = "source"
    """Directory of the source tree: the latest text of each doc at its own path."""

    # Package files
    PACKAGE_DIR = Path(__file__).parent
    """Directory of this package, holding the page templates and static files given to Sphinx."""

    # Sphinx's output
    KEPT_FILES = frozenset({".buildinfo", "objects.inv"})
    """Files of Sphinx's output that stay in the build directory: no page uses them."""

    # Warnings
    GENERATED_PATH_WARNING = "%s: path of a generated file; left out"

    # Pages
    archive: SphinxArchive
    """The archive pages of the build, whose versions are written into its source tree."""

    code: SphinxCode | None
    """The code reference of the build; None without loaded code or without a package in it, when autoapi, which needs
    a directory to read, is not run."""

    index_pages: SphinxIndexPages | None
    """The index pages of the build; None without the docs part."""

    sphinx_site: SphinxSite
    """The doc pages of the build, written into its source tree."""

    # Arguments of __init__
    site: PreparedSite
    """See :meth:`__init__`."""

    build_dir: Path
    """See :meth:`__init__`."""

    def __init__(self, site: PreparedSite, build_dir: Path) -> None:
        """Prepare a build: make the doc, index and archive pages and write their sources into the build directory.

        A version whose archive page's body is in the renderer's cache gets no source. The Mermaid bundle is loaded when
        a page has a diagram, once every page is made.

        Args:
            site: The docs, code, links and files the build front prepared.
            build_dir: The build's own new directory, as an absolute path without symlinks.
        """
        self.site = site
        self.build_dir = build_dir
        self.sphinx_site = SphinxSite(site, build_dir / self.SOURCE_DIR)
        self.index_pages = SphinxIndexPages.for_site(self.sphinx_site)
        self.code = SphinxCode.for_site(self.sphinx_site, build_dir)
        self.archive = SphinxArchive(self.sphinx_site, self.code)
        self.sphinx_site.load_mermaid_bundle(self.archive.pages)

    @property
    def shown_dirs(self) -> Mapping[Path, str]:
        """How messages show the build's directories.

        The source tree shows as ``docs/``, the rest of the build directory as paths within it.
        """
        return {self.sphinx_site.source_dir: DOCS_DIR, self.build_dir: ""}

    @property
    def _has_pages_to_draw(self) -> bool:
        """Whether Sphinx has pages to draw: a doc's or a version's source, the index pages or the code pages."""
        return self.sphinx_site.has_sources or self.index_pages is not None or self.code is not None

    def run(self) -> RenderedSite:
        """Build the site and stage its files, ``llms.txt`` among them.

        Raises:
            RendererError: Sphinx failed; the exception was first issued as an internal error.
        """
        site = self.site
        sphinx_site = self.sphinx_site
        files: dict[str, Path] = {}
        if self._has_pages_to_draw:
            sphinx_site.write_root_placeholder()
            output_dir = self.run_sphinx()
            # The page of a placeholder root document is no doc page, and the archive pages replace Sphinx's own pages
            # of the versions.
            left_out = self.KEPT_FILES | {
                make_doc_url(page.source_path) for page in sphinx_site.version_pages_by_docname.values()
            }
            if not sphinx_site.has_root_page:
                left_out |= {make_doc_url(SphinxSite.ROOT_DOC)}
            for file in sorted(output_dir.rglob("*")):
                path = file.relative_to(output_dir).as_posix()
                if file.is_file() and path not in left_out:
                    files[path] = stage_file(site.staging_dir, file.read_bytes())
        archive_files = self.archive.write_pages()
        files.update(archive_files)
        for name, data in (sphinx_site.mermaid_files or {}).items():
            files[f"{SPHINX_STATIC_DIR}{name}"] = stage_file(site.staging_dir, data)
        llms_txt = site.make_llms_txt()
        if llms_txt is not None:
            files[LLMS_TXT] = stage_file(site.staging_dir, llms_txt)
        files.update(
            site.select_copied_files(files, self.GENERATED_PATH_WARNING, is_reserved_path=is_sphinx_static_path)
        )
        index_page_urls = self.index_pages.page_urls if self.index_pages is not None else frozenset()
        code_page_urls = {path for path in files if SphinxCode.parse_module_path(posixpath.splitext(path)[0])}
        made_page_urls = {make_doc_url(page.source_path) for page in sphinx_site.pages_by_docname.values()}
        made_page_urls |= index_page_urls | code_page_urls | archive_files.keys()
        written_page_urls = frozenset(made_page_urls & files.keys())
        from_cache_count = len(self.archive.cached_page_urls & written_page_urls)
        return RenderedSite(
            files=files,
            page_paths=written_page_urls,
            counts=(
                PageCount(PageCountLabel.RENDERED, len(written_page_urls) - from_cache_count),
                PageCount(PageCountLabel.FROM_CACHE, from_cache_count),
            ),
        )

    def make_config(self, title: str) -> dict[str, object]:
        """Return Sphinx's whole configuration, given as overrides: no ``conf.py`` is read.

        Args:
            title: The site's title, the title of ``docs/index.md``.
        """
        code_config = self.code.make_config() if self.code is not None else {}
        code_extensions = list(SphinxCode.EXTENSIONS) if self.code is not None else []
        return {
            **code_config,
            "extensions": ["docspecsite.sphinx.extension", *code_extensions],
            "project": title,
            "language": "en",
            "root_doc": SphinxSite.ROOT_DOC.removesuffix(DOC_SUFFIX),
            "templates_path": [str(self.PACKAGE_DIR / "templates")],
            "html_theme": "furo",
            "html_title": title,
            "html_static_path": [str(self.PACKAGE_DIR / "static")],
            "html_css_files": ["docspecsite.css"],
            "html_copy_source": False,
            "html_show_sourcelink": False,
            "html_show_sphinx": False,
            "html_domain_indices": False,
            # Plain CommonMark with tables and front matter: MyST's own syntax is switched off.
            "myst_disable_syntax": [
                "myst_line_comment",
                "myst_block_break",
                "myst_target",
                "myst_role",
                "footnote_def",
                "footnote_ref",
            ],
            # The heading anchors `check` validates.
            "myst_heading_anchors": 6,
            "myst_heading_slug_func": "mdit_py_plugins.anchors.index.slugify",
        }

    def run_sphinx(self) -> Path:
        """Run Sphinx over the source tree through the front's page guard, issue its warnings, and return the output.

        Sphinx 9.2's ``patch_docutils`` and ``docutils_namespace`` keep docutils' registries per run, as Sphinx's own
        command does; Sphinx does not document them, and a guard test pins them. Fallback: each Sphinx run in a process
        of its own.

        The warnings are issued also when Sphinx fails: those before the failure may explain it; in a strict build,
        where the first would end the build, they are not, and the failure's error line is all the build reports.

        Raises:
            RendererError: Sphinx failed; the exception was first issued as an internal error.
        """
        sphinx_warnings = SphinxWarnings(self.sphinx_site, self.build_dir, self.code)
        failures: list[Exception] = []

        def build() -> None:
            try:
                # Sphinx's own command keeps docutils' registries per run, so runs in one process do not clash.
                with patch_docutils(), docutils_namespace():
                    self.run_app(sphinx_warnings)
            except Exception as error:
                # Kept for the error line; the page guard reports it as an internal error first.
                failures.append(error)
                raise

        try:
            self.site.attempt(self.NAME, build, shown_dirs=self.shown_dirs)
        except InternalErrorWarning:
            # A strict build makes the page guard's warning about the failure fatal; the failure still ends the build
            # with its own error line, before the warnings, whose first would end it under its own message. Another
            # filter that turns the warning into an error keeps it raised.
            if failures and self.site.attempt.is_strict:
                raise self._make_renderer_error(failures[0]) from failures[0]
            raise
        sphinx_warnings.issue()
        if failures:
            raise self._make_renderer_error(failures[0]) from failures[0]
        return self.build_dir / self.OUTPUT_DIR

    def _make_renderer_error(self, failure: Exception) -> RendererError:
        """Return the error that ends the build for a failure inside Sphinx, without the build's directories.

        Args:
            failure: The exception Sphinx raised.
        """
        message = " ".join(str(failure).splitlines())
        for directory, text in self.shown_dirs.items():
            message = message.replace(f"{directory}/", text)
        return RendererError("%s: %s: %s", self.NAME, type(failure).__name__, message)

    def run_app(self, sphinx_warnings: SphinxWarnings) -> None:
        """Make the Sphinx application of the build and run it, collecting its warnings.

        Args:
            sphinx_warnings: Collects the warnings of the run.
        """
        init_warnings = io.StringIO()
        app = Sphinx(
            srcdir=self.sphinx_site.source_dir,
            confdir=None,
            outdir=self.build_dir / self.OUTPUT_DIR,
            doctreedir=self.build_dir / self.DOCTREE_DIR,
            buildername="html",
            confoverrides=self.make_config(self.site.docs.site_title),
            status=None,
            warning=init_warnings,
            freshenv=True,
        )
        sphinx_warnings.add_init_text(init_warnings.getvalue())
        self.sphinx_site.connect(app)
        self.archive.connect(app)
        if self.index_pages is not None:
            self.index_pages.connect(app)
        with sphinx_warnings.collect(app):
            app.build(force_all=True)
