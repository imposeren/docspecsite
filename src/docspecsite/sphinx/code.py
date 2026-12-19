"""The `sphinx` renderer's code reference: sphinx-autoapi's pages of the code read at the ref.

The extension's handlers place docspecsite's links, chrome and warnings on them.

Docs: architecture/code-reference.md#code-reference-of-the-sphinx-renderer
Docs: architecture/site/sphinx.md#reliance-on-upstream-code
"""

import hashlib
import posixpath
import re
import shutil
import warnings
from collections.abc import Callable, Iterator, Mapping
from functools import cached_property
from pathlib import Path
from types import FunctionType
from typing import Any, ClassVar, Self, cast, override

import astroid
import griffe
from autoapi._objects import PythonObject
from docutils import nodes
from docutils.parsers.rst.states import Inliner
from jinja2 import Environment
from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.config import Config
from sphinx.domains.python import PythonDomain
from sphinx.transforms.post_transforms import SphinxPostTransform
from sphinx.util.docutils import SphinxRole
from sphinx.util.typing import ExtensionMetadata

from docspecsite import __version__
from docspecsite.codeindex import CodeTarget
from docspecsite.coderef import (
    UNKNOWN_ROLE_TARGET_WARNING,
    Codebase,
    CodeError,
    RoleLookup,
    make_several_matches_message,
    split_docs_lines,
)
from docspecsite.config import InheritedMembers
from docspecsite.docs import DOC_SUFFIX, DOCS_DIR
from docspecsite.errors import DocspecsiteWarning
from docspecsite.links import UNKNOWN_CODE_LINK_WARNING
from docspecsite.markdown import HtmlRenderer
from docspecsite.roles import RoleName, RoleRef
from docspecsite.statuses import Status
from docspecsite.urls import (
    CODE_INDEX_DOC,
    CODE_PAGES_DIR,
    INDEX_TITLES,
    MARKERS,
    SPHINX_CODE_PAGE,
    encode_href_path,
    make_doc_url,
    make_relative_url,
    make_sphinx_code_url,
)

from .docstrings import MarkdownDirective, MarkdownDocstring, MarkdownSummary, NapoleonKind
from .logs import ToolWarning
from .site import CODE_LINK_KEY, ChromeLink, PageChrome, SphinxSite

# The Python domain's lookup result: the matches' dotted paths, each with its entry.
type DomainMatches = list[tuple[str, Any]]

CODE_CONFIG = "docspecsite_code"
"""Sphinx setting that gives the build's :class:`SphinxCode`: a function returning it, which Sphinx does not keep with
its environment."""

DOCS_ROLE = "docspecsite-doc"
"""Role a ``Docs:`` line of a docstring becomes, resolved to a link to its doc while the code page is read."""

NAME_ROLE = "docspecsite-name"
"""Role autoapi's base class names are written with: a cross-reference like a name in a signature, plain text when the
code reference does not show the class."""


class SphinxCode:
    """The code part of one Sphinx build: the code files autoapi reads, its configuration and the handlers."""

    # Paths
    CODE_DIR = "code"
    """Directory of the Sphinx build directory that the packages' code files are copied into for autoapi."""

    TEMPLATE_DIR = Path(__file__).parent / "autoapi_templates"
    """Directory of docspecsite's overrides of autoapi's templates."""

    # Extensions
    EXTENSIONS = ("autoapi.extension", "sphinx.ext.linkcode", "docspecsite.sphinx.code")
    """The Sphinx extensions of the code reference, in the order Sphinx sets them up: autoapi before the code
    reference's own, which connects to its event."""

    # autoapi
    AUTOAPI_OPTIONS = ("members", "undoc-members", "show-inheritance", "show-module-summary")
    """What autoapi documents: public members, documented or not, with base classes and a module summary; no private,
    special or imported members of their own, and inherited members only as :attr:`INHERITED_MEMBERS_OPTION` adds."""

    INHERITED_MEMBERS_OPTION = "inherited-members"
    """autoapi's option that documents the members a class inherits as entries of the class."""

    KINDS_WITH_DOCSTRINGS_AS_WRITTEN = frozenset({"attribute", "data", "property"})
    """Kinds of autoapi objects whose docstrings napoleon leaves alone: it reads ``Word: text`` there as a type."""

    NAPOLEON_KINDS: ClassVar[Mapping[str, NapoleonKind]] = {
        "package": "module",
        "module": "module",
        "class": "class",
        "exception": "exception",
        "function": "function",
        "method": "method",
    }
    """napoleon's kind of docstring for each other autoapi kind."""

    # Pages
    DOCS_LINES_CLASS = "docs-links"
    """Class of the element holding a docstring's "Docs" list, as on the `internal` renderer's code pages."""

    # Sphinx
    DIRECTIVE = re.compile(r"^(?P<indent> *)\.\. py:(?P<kind>\w+):: (?P<name>[\w.]+)")
    """A directive of the Python domain in a generated code page source, with the dotted name it documents."""

    ENTRY_PAGE = CODE_INDEX_DOC.removesuffix(DOC_SUFFIX)
    """Sphinx's name of the code reference's entry page."""

    SOURCE_SUFFIX = ".rst"
    """Suffix of the code page sources autoapi writes."""

    # Messages
    UNPARSED_FILE_WARNING = "%s: cannot parse the code file; left out"

    # While Sphinx runs
    app: Sphinx | None
    """The application of the build, once :meth:`connect` has connected the handlers; None before."""

    warning_list: list[ToolWarning]
    """The handlers' own warnings, issued after Sphinx's, in the order they were given."""

    # Copied files
    repo_paths_by_copy: dict[str, str]
    """Repo path of each code file copied for autoapi, by the copy's path."""

    # Arguments of __init__
    sphinx_site: SphinxSite
    """See :meth:`__init__`."""

    codebase: Codebase
    """See :meth:`__init__`."""

    code_dir: Path
    """See :meth:`__init__`."""

    def __init__(self, sphinx_site: SphinxSite, codebase: Codebase, code_dir: Path) -> None:
        """Copy the code files of the loaded modules for autoapi; warn about each package file that was not loaded.

        Args:
            sphinx_site: The doc pages of the build, which decide where links to docs go.
            codebase: The code loaded at the ref; its modules' files are copied.
            code_dir: New directory in the Sphinx build directory that receives the copies, by package.
        """
        self.sphinx_site = sphinx_site
        self.codebase = codebase
        self.code_dir = code_dir
        self.app = None
        self.warning_list = []
        self.repo_paths_by_copy = {}
        for package in codebase.packages_by_name.values():
            loaded_files = set()
            for module in self.iter_all_modules(codebase, package.name):
                filepath = module.filepath
                if isinstance(filepath, list):
                    continue  # a namespace package has no file of its own
                loaded_files.add(filepath)
                copy = code_dir / filepath.relative_to(package.package_dir.parent)
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(filepath, copy)
                self.repo_paths_by_copy[str(copy)] = codebase.get_repo_path(module)
                self.register_copy(module.path, copy)
            for file in sorted(package.package_dir.rglob("*.py")):
                if file not in loaded_files and (file.parent / "__init__.py") in loaded_files:
                    repo_path = posixpath.join(package.repo_code_dir, file.relative_to(package.package_dir.parent))
                    warnings.warn(
                        DocspecsiteWarning(self.UNPARSED_FILE_WARNING, posixpath.normpath(repo_path)), stacklevel=1
                    )

    @classmethod
    def for_site(cls, sphinx_site: SphinxSite, build_dir: Path) -> Self | None:
        """Return the code reference of a build; None without the code part, without loaded code or without a package.

        Autoapi, which makes the code pages, needs a package directory to read.

        Args:
            sphinx_site: The doc pages of the build.
            build_dir: The Sphinx build directory, which receives the copies of the code files in :attr:`CODE_DIR`.
        """
        codebase = sphinx_site.site.codebase
        if codebase is None or not codebase.packages_by_name or not sphinx_site.site.docs.is_code_part_built:
            return None
        return cls(sphinx_site, codebase, build_dir / cls.CODE_DIR)

    @staticmethod
    def register_copy(module_path: str, copy: Path) -> None:
        """Make astroid read a module from its copy wherever the code imports it, as autoapi does for its pages.

        It relies on astroid 4.3's ``AstroidManager.astroid_cache`` and ``ast_from_file``, and on ``cache_module``
        keeping the first module of a name, which astroid does not document as an interface; a guard test pins them.
        Fallback: the copies' directory put first on Python's import path for the Sphinx run.

        autoapi finds a class's bases, and so its inherited members, by astroid's inference, which reads an imported
        module from the paths Python imports from; the copies are on none of them. astroid's cache of modules by
        name is where it looks first, so the copy replaces whatever an earlier build or the environment gave for
        that name.

        Args:
            module_path: The module's dotted path.
            copy: The module's copied file.
        """
        astroid.MANAGER.astroid_cache.pop(module_path, None)
        astroid.MANAGER.ast_from_file(str(copy), module_path, source=True)

    @staticmethod
    def iter_all_modules(codebase: Codebase, package_name: str) -> Iterator[griffe.Module]:
        """Return the modules griffe loaded of a package, private ones included, the package first.

        Args:
            codebase: The loaded code whose modules are walked.
            package_name: Name of one of its packages.
        """
        package = next((module for module in codebase.modules if module.path == package_name), None)
        stack = [package] if package is not None else []
        while stack:
            module = stack.pop()
            yield module
            stack.extend(member for member in module.modules.values() if not member.is_alias)

    @cached_property
    def blob_base_url(self) -> str | None:
        """URL to which a repo path is appended for a source link at the built revision; None without ``source_url``."""
        site = self.sphinx_site.site
        source_url = site.config.source_url
        return f"{source_url}/blob/{site.docs.history.head}" if source_url else None

    @cached_property
    def fingerprint(self) -> str:
        """A hash of the code files the build reads and of the ``inherited_members`` setting.

        It covers each copied code file's repo path and bytes: where a link to a code element leads, and whether it
        gets the "no longer exists" marker, depends only on these.

        Docs: architecture/site/archive-pages.md#cache-of-the-sphinx-renderer
        """
        digest = hashlib.sha256(f"{self.codebase.inherited_members}\0".encode())
        for copy_path, repo_path in sorted(self.repo_paths_by_copy.items(), key=lambda item: item[1]):
            digest.update(f"{repo_path}\0".encode())
            digest.update(hashlib.sha256(Path(copy_path).read_bytes()).digest())
        return digest.hexdigest()

    def make_config(self) -> dict[str, object]:
        """Return the configuration of autoapi, linkcode and the Python domain's warnings, as overrides."""

        # Functions, not bound methods, which Sphinx would try to keep with its environment.
        def find_code() -> SphinxCode:
            return self

        def prepare_jinja_env(jinja_env: Environment) -> None:
            self.prepare_jinja_env(jinja_env)

        def resolve_source_link(domain: str, info: Mapping[str, str]) -> str | None:
            return self.resolve_source_link(domain, info)

        lists_inherited = self.codebase.inherited_members is InheritedMembers.PROJECT
        return {
            "autoapi_dirs": [str(self.code_dir / name) for name in sorted(self.codebase.packages_by_name)],
            "autoapi_root": CODE_PAGES_DIR.removesuffix("/"),
            "autoapi_add_toctree_entry": False,
            # The sources are read again to map a warning's line to its code; the build directory goes anyway.
            "autoapi_keep_files": True,
            "autoapi_options": [*self.AUTOAPI_OPTIONS, *([self.INHERITED_MEMBERS_OPTION] if lists_inherited else [])],
            "autoapi_python_class_content": "class",
            "autoapi_template_dir": str(self.TEMPLATE_DIR),
            CODE_CONFIG: find_code,
            "autoapi_prepare_jinja_env": prepare_jinja_env,
            "linkcode_resolve": resolve_source_link,
            # A role with several matches is warned about by :class:`DocstringRoles`, in the code check's words.
            "suppress_warnings": ["ref.python"],
        }

    # --- Sphinx handlers ---

    @property
    def objects_by_id(self) -> Mapping[str, PythonObject]:
        """autoapi's objects by dotted path, which it reads as the builder is set up.

        That is ``env.autoapi_all_objects``, which sphinx-autoapi 3.9.0's ``Mapper.map`` sets and autoapi does not
        document; a guard test pins it. Fallback: the objects collected from autoapi's ``autoapi-skip-member`` event,
        which passes each of them.

        Raises:
            RuntimeError: The handlers are not connected, so autoapi has not run.
        """
        if self.app is None:
            raise RuntimeError("the code reference's handlers are not connected")
        # autoapi's own attribute of the environment, which Sphinx's type does not declare.
        objects: Mapping[str, PythonObject] = self.app.env.autoapi_all_objects  # pyrefly: ignore[missing-attribute]
        return objects

    def connect(self, app: Sphinx) -> None:
        """Connect the code reference's handlers to a Sphinx application, once its settings are read.

        This is before autoapi reads the code and gives its docstrings to the docstring handler.

        Args:
            app: The application of this build.
        """
        self.app = app
        app.add_role(DOCS_ROLE, DocsLineRole(self))
        app.add_role(NAME_ROLE, SphinxCode.make_name_nodes)
        app.add_directive(MarkdownDirective.NAME, MarkdownDirective)
        app.add_directive(MarkdownSummary.NAME, MarkdownSummary, override=True)
        app.connect("autodoc-process-docstring", self.process_docstring)
        app.connect("autoapi-skip-member", self.decide_skip)
        app.connect("doctree-read", self.add_navigation, priority=SphinxSite.NAVIGATION_PRIORITY)
        app.connect("html-page-context", self.add_chrome)
        app.add_post_transform(DocstringRoles)

    def prepare_jinja_env(self, jinja_env: Environment) -> None:
        """Give autoapi's templates the inherited members' notes (``autoapi_prepare_jinja_env``).

        Args:
            jinja_env: The environment autoapi renders its templates with.
        """
        cast(dict[str, object], jinja_env.globals).update(
            docspecsite_should_list=self.should_list, docspecsite_make_inherited_note=self.make_inherited_note
        )

    def should_list(self, member: PythonObject) -> bool:
        """Return whether the code reference lists an inherited member under the class that inherits it.

        That is when docspecsite's own load of the code has the member as an element at the inheriting class's path
        (:attr:`~docspecsite.coderef.Codebase.index`), so the site lists what the code check finds: only with the
        ``inherited_members`` setting ``"project"``, and only a member of a class in the project's own packages that
        reaches the inheriting class through the project's own classes alone. autoapi's own list goes on through a
        class of another package that astroid can import.

        Docs: behavior/code-reference.md#requirements

        Args:
            member: autoapi's object of a member a class inherits, as a child of that class, at the inheriting class's
                path.
        """
        return member.id in self.codebase.index

    def make_inherited_note(self, member: PythonObject) -> str:
        """Return the "Inherited from" note of an inherited member, as reStructuredText.

        The defining class is read from the ``inherited_from`` key of autoapi's object data, which sphinx-autoapi
        3.9.0's ``Parser`` writes and autoapi does not document; a guard test pins it. Fallback: the defining class
        found in docspecsite's own load of the code, along the class's bases.

        The note names the full dotted path of the member where it is defined, a cross-reference that is plain text
        when the code reference does not show it.

        Docs: behavior/code-reference.md#requirements

        Args:
            member: autoapi's object of a member a class inherits, as a child of that class.
        """
        return f"Inherited from :{NAME_ROLE}:`{member.obj['inherited_from']['full_name']}.{member.short_name}`"

    def decide_skip(
        self, app: Sphinx, what: str, name: str, obj: PythonObject, skip: bool, options: object
    ) -> bool | None:
        """Return whether autoapi leaves an object out, or None for autoapi's choice (``autoapi-skip-member`` handler).

        An inherited member that the code reference does not list (:meth:`should_list`) is left out. A public member of
        a module that autoapi hides only because the module's ``__all__`` leaves it out is shown, since the code
        reference shows every public member, as the code check reads them. That reads the ``hide`` key that
        sphinx-autoapi 3.9.0's ``Mapper._hide_yo_kids`` sets, which autoapi does not document; a guard test pins it.
        Fallback: the code files copied for autoapi without their ``__all__``.

        Docs: behavior/code-reference.md#requirements

        Args:
            app: The application; unused, given by the event.
            what: autoapi's kind of the object; unused, given by the event.
            name: The object's dotted path.
            obj: autoapi's object.
            skip: Whether autoapi leaves the object out.
            options: autoapi's options; unused, given by the event.
        """
        if obj.inherited:
            return None if self.should_list(obj) else True
        if skip and obj.obj.get("hide") and not obj.imported and self.is_hidden_by_all(name):
            return obj.is_private_member or obj.is_special_member
        return None

    def is_hidden_by_all(self, dotted_path: str) -> bool:
        """Return whether a module's ``__all__``, as griffe reads it, leaves out a member of the module.

        Args:
            dotted_path: Dotted path of a code element.
        """
        module_path, _, name = dotted_path.rpartition(".")
        module = next((m for m in self.codebase.modules if m.path == module_path), None)
        exports = module.exports if module is not None else None
        return exports is not None and name not in {str(export) for export in exports}

    def process_docstring(
        self, app: Sphinx, what: str, name: str, obj: object, options: object, lines: list[str]
    ) -> None:
        """Turn ``Docs:`` lines into a "Docs" list, read Google-style sections and wrap the Markdown in its directive.

        This is the handler of ``autodoc-process-docstring``. Attribute, data and property docstrings keep their text
        as written, without napoleon's conversion.

        Args:
            app: The application; unused, given by the event.
            what: autoapi's kind of the object.
            name: The object's name, for napoleon.
            obj: Unused, given by the event; autoapi gives None.
            options: Unused, given by the event.
            lines: The docstring's lines, changed in place.
        """
        targets, text = split_docs_lines("\n".join(lines))
        text_lines = text.split("\n")
        napoleon_kind = self.NAPOLEON_KINDS.get(what)
        if napoleon_kind is not None and what not in self.KINDS_WITH_DOCSTRINGS_AS_WRITTEN:
            text_lines = MarkdownDocstring.convert_lines(text_lines, napoleon_kind, name)
        text_lines = MarkdownDirective.wrap_lines(text_lines)
        if targets:
            docs_list = (f"   - :{DOCS_ROLE}:`{target}`" for target in targets)
            text_lines += ["", f".. container:: {self.DOCS_LINES_CLASS}", "", "   .. rubric:: Docs", "", *docs_list, ""]
        lines[:] = text_lines

    @staticmethod
    def make_name_nodes(
        name: str,
        rawtext: str,
        text: str,
        lineno: int,
        inliner: Inliner,
        options: Mapping[str, object] | None = None,
        content: list[str] | None = None,
    ) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Return a base class's name as a cross-reference that is plain text when not found (a docutils role).

        Args:
            name: The role's name; unused.
            rawtext: The role as written.
            text: The class's dotted path.
            lineno: Unused, given by docutils.
            inliner: The inliner, whose Sphinx environment gives the module and class the name is written in.
            options: Unused, given by docutils.
            content: Unused, given by docutils.
        """
        literal = nodes.literal(rawtext, text, classes=["xref", "py", "py-class"])
        xref = addnodes.pending_xref("", literal, refdomain="py", reftype="class", reftarget=text)
        # The module and class the name is written in, as Sphinx's own roles keep them: a base class of the same
        # module is written by its bare name.
        ref_context = inliner.document.settings.env.ref_context
        xref["py:module"] = ref_context.get("py:module")
        xref["py:class"] = ref_context.get("py:class")
        return [xref], []

    def resolve_source_link(self, domain: str, info: Mapping[str, str]) -> str | None:
        """Return the URL of a code element's source lines at the built revision, or None (``linkcode_resolve``).

        The lines are the ``from_line_no`` and ``to_line_no`` keys of autoapi's object data, which sphinx-autoapi
        3.9.0's ``Parser`` writes and autoapi does not document; a guard test pins it. Fallback: the lines of the
        element in docspecsite's own load of the code.

        There is none without ``source_url``, for an element autoapi did not read, and for a file that differs from
        the built revision's.

        Args:
            domain: The element's Sphinx domain; only Python elements have one.
            info: The element's ``module`` and its ``fullname`` within it.
        """
        if domain != "py" or self.blob_base_url is None:
            return None
        module_id = info["module"]
        element = self.objects_by_id.get(f"{module_id}.{info['fullname']}")
        if element is None or self.find_repo_path(module_id) is None:
            return None  # a page of a changed file has none, an inherited member's from another file included
        if element.inherited:
            # Its lines are those of its definition, in the defining module's file.
            module_id = self.find_module_id(str(element.obj["inherited_from"]["full_name"]))
        repo_path = self.find_repo_path(module_id) if module_id is not None else None
        if repo_path is None or "from_line_no" not in element.obj:
            return None
        line_anchor = f"L{element.obj['from_line_no']}-L{element.obj['to_line_no']}"
        return f"{self.blob_base_url}/{encode_href_path(repo_path)}#{line_anchor}"

    def find_module_id(self, dotted_path: str) -> str | None:
        """Return the dotted path of the module autoapi read that holds an element, or None.

        Args:
            dotted_path: The element's dotted path where it is defined.
        """
        while dotted_path:
            obj = self.objects_by_id.get(dotted_path)
            if obj is not None and obj.type in ("module", "package"):
                return dotted_path
            dotted_path = dotted_path.rpartition(".")[0]
        return None

    def find_repo_path(self, module_id: str) -> str | None:
        """Return the repo path of a module's file for its source links, or None when it has none.

        None for a module autoapi did not read and for a file that differs from the built revision's.

        Args:
            module_id: The module's dotted path.
        """
        module = self.objects_by_id.get(module_id)
        if module is None:
            return None
        repo_path = self.repo_paths_by_copy.get(str(module.obj["file_path"]))
        if repo_path is None or repo_path in self.sphinx_site.site.changed_code_paths:
            return None
        return repo_path

    # --- pages ---

    @classmethod
    def parse_module_path(cls, docname: str) -> str | None:
        """Return the dotted path of the module a code page shows, or None when the page is no code page.

        Args:
            docname: Sphinx's name of a page.
        """
        suffix = f"/{posixpath.splitext(SPHINX_CODE_PAGE)[0]}"
        if not docname.startswith(CODE_PAGES_DIR) or not docname.endswith(suffix) or docname == cls.ENTRY_PAGE:
            return None
        return docname.removeprefix(CODE_PAGES_DIR).removesuffix(suffix).replace("/", ".")

    @property
    def package_docnames(self) -> list[str]:
        """Sphinx's names of the top-level packages' pages, by package name."""
        return [
            make_sphinx_code_url(CodeTarget(name, None)).removesuffix(".html")
            for name in sorted(self.codebase.packages_by_name)
            if name in self.objects_by_id
        ]

    def add_navigation(self, app: Sphinx, doctree: nodes.document) -> None:
        """Give the code reference's entry page a hidden toctree of the packages (``doctree-read`` handler).

        In a build without the docs part the root page shows the entry page, and holds the toctree instead. Without the
        entry page's page, the packages' pages are orphans for Sphinx, as a doc page with no index above it is.

        Args:
            app: The application whose current document is read.
            doctree: The document just read.
        """
        docname = app.env.docname
        navigation_docname = (
            SphinxSite.ROOT_DOC.removesuffix(DOC_SUFFIX) if self.sphinx_site.is_entry_page_root else self.ENTRY_PAGE
        )
        has_navigation_page = navigation_docname in self.sphinx_site.pages_by_docname
        if docname == navigation_docname and has_navigation_page:
            self.sphinx_site.append_toctree(doctree, docname, self.package_docnames)
        elif not has_navigation_page and docname in self.package_docnames:
            app.env.metadata[docname]["orphan"] = True

    def make_chrome(self, module_path: str, page_url: str) -> PageChrome:
        """Return what a code page shows around its body, as the `internal` renderer's code page shows it.

        Args:
            module_path: Dotted path of the page's module.
            page_url: Site path of the page; every address is relative to it.
        """
        site = self.sphinx_site.site
        docs = site.docs
        titles = docs.latest_docs.titles
        # The index docs above, as on the `internal` renderer: one missing from the history is left out, one whose
        # page is not built is text.
        breadcrumb = [
            ChromeLink(
                titles.get(path, INDEX_TITLES[path]),
                make_relative_url(make_doc_url(path), page_url) if path in self.sphinx_site.page_paths else None,
            )
            for path in INDEX_TITLES
            if path in docs.history.versions_by_path
        ]
        for parent in self.codebase.list_shown_parents(module_path):
            parent_url = make_sphinx_code_url(CodeTarget(parent, None))
            breadcrumb.append(ChromeLink(parent, make_relative_url(parent_url, page_url)))
        described_in = [
            self.sphinx_site.make_doc_link(path, titles.get(path, path), page_url)
            for path in docs.group_describing_docs(self.codebase.index).get(module_path, ())
        ]
        repo_path = self.find_repo_path(module_path)
        return PageChrome(
            statuses=(Status.IMPLEMENTED,),
            components=tuple(
                self.sphinx_site.make_component_link(component, page_url)
                for component in site.config.find_components(module_path)
            ),
            tags=(),
            breadcrumb=tuple(breadcrumb),
            redirect=None,
            related=(),
            backlinks=(),
            status_href=self.sphinx_site.make_status_href(page_url),
            described_in=tuple(described_in),
            source_href=(
                f"{self.blob_base_url}/{encode_href_path(repo_path)}"
                if repo_path is not None and self.blob_base_url is not None
                else None
            ),
        )

    def add_chrome(
        self,
        app: Sphinx,
        pagename: str,
        templatename: str,
        context: dict[str, object],
        doctree: nodes.document | None,
    ) -> None:
        """Give a code page's template its chrome (``html-page-context`` handler).

        Args:
            app: The application; unused, given by the event.
            pagename: Sphinx's name of the page being written.
            templatename: The page's template; unused, given by the event.
            context: The template's context; ``docspecsite_chrome`` is set for a code page.
            doctree: The page's document; unused, given by the event.
        """
        module_path = self.parse_module_path(pagename)
        if module_path is not None and module_path in self.objects_by_id:
            context["docspecsite_chrome"] = self.make_chrome(module_path, f"{pagename}.html")

    # --- warnings ---

    @cached_property
    def modules_longest_first(self) -> list[griffe.Module]:
        """The loaded modules, the longest dotted path first, so that a module is found before its package."""
        return sorted(self.codebase.modules, key=lambda m: len(m.path), reverse=True)

    def find_object(self, dotted_path: str) -> griffe.Object | None:
        """Return griffe's object of a code element, or of the nearest element above it that griffe holds.

        Args:
            dotted_path: The element's dotted path.
        """
        module = next(
            (m for m in self.modules_longest_first if dotted_path == m.path or dotted_path.startswith(f"{m.path}.")),
            None,
        )
        if module is None:
            return None
        rest = dotted_path.removeprefix(module.path).removeprefix(".")
        while rest:
            try:
                return module[rest]
            except KeyError:
                rest = rest.rpartition(".")[0]
        return module

    def locate_docstring(self, dotted_path: str, reference_text: str | None = None) -> str | None:
        """Return where a warning about a docstring points: the code file and the line, or None for nowhere.

        The line is the reference's when it is given and the code check finds it, else the docstring's first line;
        the file alone when the docstring has no line.

        Args:
            dotted_path: Dotted path of the element whose docstring the warning is about.
            reference_text: The role or link the warning is about, as written; None for the docstring as a whole.
        """
        obj = self.find_object(dotted_path)
        if obj is None:
            return None
        holder = Codebase.find_docstring_holder(obj)
        try:
            file = self.codebase.get_repo_path(holder)
            findings = self.codebase.collect_reference_findings_of(holder) if reference_text is not None else []
        except CodeError:
            return None
        line = next((finding.line_number for finding in findings if finding.text == reference_text), None)
        if line is None and holder.docstring is not None:
            line = holder.docstring.lineno
        return f"{file}:{line}" if line is not None else file

    def is_code_source(self, source_path: str) -> bool:
        """Return whether a source is a generated code page's.

        Args:
            source_path: Path of the source relative to Sphinx's source directory.
        """
        docname = source_path.removesuffix(self.SOURCE_SUFFIX)
        return docname != source_path and self.parse_module_path(docname) is not None

    def locate_source_line(self, source_path: str, line_number: int | None) -> str | None:
        """Return where a warning at a line of a generated code page source points.

        The enclosing elements are read from the directive lines that sphinx-autoapi 3.9.0's templates write
        (:attr:`DIRECTIVE`); a guard test pins the templates. Fallback: the warning pointed at the code file alone.

        That is the code file and the line of the docstring there, the code file alone without one, or None when the
        code is not found.

        Args:
            source_path: Path of a code page's source relative to Sphinx's source directory.
            line_number: The 1-based line in the source; None for the source as a whole.
        """
        module_path = self.parse_module_path(source_path.removesuffix(self.SOURCE_SUFFIX))
        source_file = self.sphinx_site.source_dir / source_path
        if module_path is None or not source_file.is_file():
            return None
        if line_number is None:
            return self.locate_docstring(module_path)
        # The directives enclosing the line, each with its indentation and its dotted name.
        enclosing: list[tuple[int, str]] = []
        current_module_path = module_path
        for text in source_file.read_text(encoding="utf-8").split("\n")[:line_number]:
            if not text.strip():
                continue
            indent = len(text) - len(text.lstrip(" "))
            enclosing = [(level, name) for level, name in enclosing if level < indent]
            directive = self.DIRECTIVE.match(text)
            if directive is None:
                continue
            if directive["kind"] == "module":
                current_module_path = directive["name"]
            else:
                enclosing.append((indent, directive["name"].removeprefix(f"{current_module_path}.")))
        return self.locate_docstring(".".join([current_module_path, *(name for _, name in enclosing)]))

    def replace_copy_paths(self, message: str) -> str:
        """Return a message with the paths of the copied code files replaced by their repo paths.

        Args:
            message: A warning's text, which may name a copied code file.
        """
        for copy, repo_path in self.repo_paths_by_copy.items():
            message = message.replace(copy, repo_path)
        return message

    def warn(self, where: str | None, message: str, *values: object) -> None:
        """Add a warning of the code reference to the run's warnings.

        Args:
            where: Where the warning points; None for nowhere.
            message: Static ``%``-style template.
            *values: Values filled into the template.
        """
        tool_warning = (where, message % values)
        if tool_warning not in self.warning_list:
            self.warning_list.append(tool_warning)


class DocsLineRole(SphinxRole):
    """The role a ``Docs:`` line of a docstring becomes: a link to its doc, relative to the code page being read."""

    # Arguments of __init__
    code: SphinxCode
    """See :meth:`__init__`."""

    def __init__(self, code: SphinxCode) -> None:
        """Prepare the role of a build.

        Args:
            code: The build's code reference, whose docs the lines link to.
        """
        self.code = code

    @override
    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Return the link of the ``Docs:`` line in the role's text to its doc.

        The text is a doc path relative to ``docs/`` with an optional ``#anchor``. The link shows the doc's title and
        goes where :meth:`~docspecsite.sitedocs.SiteDocs.locate_doc_target` says; without an address it is the doc's
        path as text.
        """
        docs = self.code.sphinx_site.docs
        path = self.text.partition("#")[0]
        url = docs.locate_doc_target(self.text)
        if url is None:
            return [nodes.Text(path)], []
        href = make_relative_url(url, f"{self.env.docname}.html")
        return [nodes.reference(self.rawtext, docs.latest_docs.titles.get(path, path), refuri=href)], []


class DocstringRoles(SphinxPostTransform):
    """The roles of the docstrings and the ``code:`` links of the docs, resolved where the Python domain alone does not.

    Several matches warn in the code check's words, ``<class>.__init__`` leads to the class, other packages' names
    and builtins stay plain text, and every other target not found gets the "no longer exists" marker and a warning.
    The rules are the project's requirement DSR-34.

    The lookup follows Sphinx 9.2's ``PythonDomain.resolve_xref`` and calls its ``find_obj``; a role as written is
    told by the ``refwarn`` key that Sphinx's ``XRefRole`` sets, and its element by the ``module`` and ``fullname``
    keys of the Python domain's signatures. Sphinx documents none of these as an interface; a guard test pins them.
    Fallback: roles resolved by Sphinx alone, with its own warning for a target not found, without these rules.

    Docs: behavior/code-reference.md#requirements
    """

    # Sphinx
    default_priority = 5
    """Before Sphinx's own resolver (10), which would pick one of several matches without a word of its own."""

    LOOKUP_TYPES: ClassVar[Mapping[RoleName, tuple[str, ...]]] = {
        RoleName.CLASS: ("class", "data", "attr"),
        RoleName.ATTR: ("attr", "meth"),
        RoleName.METH: ("meth", "_prop"),
    }
    """The object types Sphinx 9.2's ``PythonDomain.resolve_xref`` looks a role up with, in order, by role; any other
    role looks up its own type only."""

    @override
    def run(self, **kwargs: object) -> None:
        """Resolve the roles and ``code:`` links of the page being written, where the lookup rules add to Sphinx's.

        Args:
            **kwargs: Unused, given by Sphinx.
        """
        code: SphinxCode = getattr(self.config, CODE_CONFIG)()
        domain = cast(PythonDomain, self.env.domains["py"])
        for node in list(self.document.findall(addnodes.pending_xref)):
            if node.get("refdomain") != "py":
                continue
            if node.get(CODE_LINK_KEY):
                self.resolve_code_link(code, domain, node)
            elif "refwarn" in node:  # a role as written: the nodes of signatures and fields have no such key
                self.resolve_role(code, domain, node)

    def find_matches(
        self, domain: PythonDomain, node: addnodes.pending_xref, target: str, role: RoleName
    ) -> DomainMatches:
        """Return the elements the Python domain finds for a cross-reference, as its ``resolve_xref`` looks them up.

        Args:
            domain: The Python domain.
            node: The cross-reference, which gives the module, class and search mode.
            target: The target looked up, without a leading ``.``.
            role: The role whose object types are looked up.
        """
        searchmode = 1 if node.hasattr("refspecific") else 0
        for object_type in self.LOOKUP_TYPES.get(role, (role.value,)):
            matches = domain.find_obj(
                self.env, node.get("py:module"), node.get("py:class"), target, object_type, searchmode
            )
            if matches:
                return matches
        return []

    @staticmethod
    def find_owner(node: nodes.Element) -> str | None:
        """Return the dotted path of the element whose docstring holds a node.

        That is the nearest enclosing directive's element, else the module.

        Args:
            node: A node of a code page.
        """
        parent = node.parent
        while parent is not None:
            if isinstance(parent, addnodes.desc):
                signature = parent.next_node(addnodes.desc_signature)
                if signature is not None and signature.get("fullname"):
                    return f"{signature['module']}.{signature['fullname']}"
            parent = parent.parent
        module = node.get("py:module")
        return str(module) if module else None

    def look_up_role(
        self, code: SphinxCode, domain: PythonDomain, node: addnodes.pending_xref
    ) -> tuple[RoleRef, RoleLookup] | None:
        """Return a role of a docstring and what the lookup finds for it; None for a node that is no Python role.

        The lookup is the code reference's, with the Python domain's matches.

        Args:
            code: The build's code reference, whose lookup adds its rules to the Python domain's matches.
            domain: The Python domain.
            node: The role's cross-reference.
        """
        role = RoleRef.parse_source(node.rawsource)
        if role is None:
            return None

        def find_matches(name: RoleName, target: str) -> tuple[str, ...]:
            return tuple(match for match, _ in self.find_matches(domain, node, target.removeprefix("."), name))

        return role, code.codebase.look_up_role(role, find_matches)

    def resolve_role(self, code: SphinxCode, domain: PythonDomain, node: addnodes.pending_xref) -> None:
        """Resolve a role of a docstring where the code reference's lookup rules say more than the Python domain.

        Args:
            code: The build's code reference.
            domain: The Python domain.
            node: The role's cross-reference.
        """
        looked_up = self.look_up_role(code, domain, node)
        if looked_up is None:
            return
        role, lookup = looked_up
        owner = self.find_owner(node)
        # A summary's role is the first line's again, which the element's own description reports.
        should_warn = not node.get(MarkdownSummary.SUMMARY_KEY)
        if lookup.has_several_matches and should_warn:
            where = code.locate_docstring(owner, node.rawsource) if owner else None
            code.warn(where, "%s", make_several_matches_message(role.target, sorted(lookup.matches)))
        if lookup.dotted_path is None:
            if not lookup.is_other_package:
                if should_warn:
                    where = code.locate_docstring(owner, node.rawsource) if owner else None
                    code.warn(where, UNKNOWN_ROLE_TARGET_WARNING, owner, role.content)
                self.mark_gone(node, nodes.literal(node.rawsource, role.sphinx_text))
            else:
                node.replace_self(node.children)
        elif role.target.removesuffix(RoleRef.CALL_SUFFIX).endswith(
            Codebase.INIT_SUFFIX
        ) and not lookup.dotted_path.endswith(Codebase.INIT_SUFFIX):
            # The class's __init__ is no element: the role leads to the class.
            reftarget = str(node["reftarget"]).removesuffix(RoleRef.CALL_SUFFIX)
            node["reftarget"] = reftarget.removesuffix(Codebase.INIT_SUFFIX)
            node["reftype"] = "class"

    def resolve_code_link(self, code: SphinxCode, domain: PythonDomain, node: addnodes.pending_xref) -> None:
        """Give a ``code:`` link that autoapi's objects do not hold the "no longer exists" marker and its warning.

        The warning is given for a latest page's link only, not for a version source's, and only when the page's doc
        has ``code_links = "checked"`` in its rule set.

        Args:
            code: The build's code reference.
            domain: The Python domain.
            node: The link's cross-reference.
        """
        target = str(node["reftarget"])
        if self.find_matches(domain, node, target, RoleName.OBJ):
            return
        source = node.source or ""
        doc_path = source.removeprefix(f"{code.sphinx_site.source_dir}/")
        # A version source's link is marked too, but only a latest page's warns: an old version cannot be fixed.
        if code.sphinx_site.should_warn_on_unknown_code_link(doc_path.removesuffix(DOC_SUFFIX)):
            where = f"{DOCS_DIR}{doc_path}:{node.line}" if node.line else f"{DOCS_DIR}{doc_path}"
            code.warn(where, UNKNOWN_CODE_LINK_WARNING, target)
        self.mark_gone(node, *node.children)

    @staticmethod
    def mark_gone(node: nodes.Element, *shown: nodes.Node) -> None:
        """Replace a cross-reference by what it shows and the "no longer exists" marker.

        Args:
            node: The cross-reference.
            *shown: The nodes shown in its place, before the marker.
        """
        marker = nodes.raw("", HtmlRenderer.render_markers_html((MARKERS["code-gone"],)), format="html")
        node.replace_self([*shown, marker])


def setup(app: Sphinx) -> ExtensionMetadata:
    """Set the code reference's extension up: its setting, and its handlers, connected once the settings are read.

    Args:
        app: The application being set up; autoapi is set up before.
    """
    app.add_config_value(CODE_CONFIG, None, "", types=frozenset({FunctionType}))
    app.connect("config-inited", connect_code)
    return {"version": __version__, "parallel_read_safe": False, "parallel_write_safe": False}


def connect_code(app: Sphinx, config: Config) -> None:
    """Connect the handlers of the build's code reference, from its setting (``config-inited`` handler).

    Args:
        app: The application being made.
        config: Its settings, which give the code reference.
    """
    find_code: Callable[[], SphinxCode] = getattr(config, CODE_CONFIG)
    find_code().connect(app)
