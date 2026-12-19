import hashlib
import inspect
import os
import re
import subprocess
import sys
import tempfile
import warnings
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Any, cast

import astroid
import autoapi
import furo
import pytest
import sphinx.util.logging as sphinx_logging
from astroid.manager import AstroidManager
from autoapi import _mapper as autoapi_mapper
from autoapi import _parser as autoapi_parser
from autoapi._objects import PythonObject
from autoapi.directives import AutoapiSummary
from conftest import (
    EXAMPLE_ROLE_LINE_NUMBER,
    EXAMPLE_SITE_BUILDER_LINE_NUMBER,
    EXAMPLE_WIDGETS_SITE_BUILDER,
    add_files,
    add_plugin_builder,
    add_turbo_builder,
    build_and_record,
    edit_text,
    extract_aside,
    find_page_count,
    init_git_repo,
    make_commit,
    read_site_file,
    set_inherited_members,
    shorten_sha,
    write_doc,
    write_example_ui,
    write_run_docstring,
    write_scenario_docs,
)
from markdown_it.ruler import Rule, Ruler
from mdit_py_plugins.field_list import fieldlist_plugin, parseNameMarker
from myst_parser.mdit_to_docutils.base import DocutilsRenderer, token_line
from myst_parser.parsers.sphinx_ import MystParser
from sphinx.application import Sphinx
from sphinx.builders.html import StandaloneHTMLBuilder
from sphinx.directives.other import TocTree
from sphinx.domains.python import PythonDomain
from sphinx.domains.python._object import PyObject
from sphinx.ext.autosummary import Autosummary
from sphinx.ext.napoleon import Config as NapoleonConfig
from sphinx.ext.napoleon.docstring import GoogleDocstring
from sphinx.roles import XRefRole
from sphinx.transforms.post_transforms import ReferencesResolver
from sphinx.util.docutils import docutils_namespace, patch_docutils

from docspecsite.build import BuildError, BuildResult, run_build
from docspecsite.cli import main
from docspecsite.coderef import CodeError
from docspecsite.config import ProjectConfig, SiteRendererName
from docspecsite.errors import DocspecsiteWarning, InternalErrorWarning
from docspecsite.markdown import MarkdownText
from docspecsite.parts import Part
from docspecsite.site_renderers import PageCountLabel, RendererError
from docspecsite.sphinx.docstrings import MarkdownDocstring
from docspecsite.sphinx.logs import SphinxWarnings
from docspecsite.sphinx.site import PageChrome, SphinxPageMaker, SphinxSite

_SUBPROCESS_TIMEOUT_S = 120
# The pages of ``git_repo``: its docs' and the status board.
_GIT_REPO_PAGES = frozenset(
    {"index.html", "roadmap.html", "meta/index.html", "meta/vocabulary.html", "architecture/index.html"}
    | {"architecture/components.html", "status.html"}
)
# The archive pages of ``git_repo``: each of its six docs has one version, the latest, with a page at its own address.
_GIT_REPO_VERSION_PAGE_COUNT = 6
# The hash of MyST-Parser 5.2.0's ``MystParser.parse`` source, whose body DocspecsiteMystParser.parse copies.
_MYST_PARSE_SHA256 = "0d71d5731b4a6f7c643ac3d578f5c690f02710b43d18b270160ccdab3b28a0aa"
# The hash of sphinx-autoapi 3.9.0's ``python/class.rst``, which docspecsite's class template copies and changes.
_AUTOAPI_CLASS_TEMPLATE_SHA256 = "54c7724b4284c9f57989e499ec1f71c5c6a0002d10a7a8f2caf01b746349f1dd"
# The hash of sphinx-autoapi 3.9.0's ``_link_objs``, whose ``:py:obj:`` roles the class template replaces.
_AUTOAPI_LINK_OBJS_SHA256 = "75da12758b095400e5c4ac047d6233a51ea7795c7d66178ff23bd328096db0a7"
# The hash of Sphinx 9.2's ``PythonDomain.find_obj``, whose steps docspecsite's own lookup follows.
_FIND_OBJ_SHA256 = "3ea0132d61ee27d8fef88f0318eb8c9df25f7064ee7b93f2581cb3756a0751d5"
# The hash of sphinx-autoapi 3.9.0's ``Mapper._hide_yo_kids``, whose hiding by ``__all__`` decide_skip undoes.
_HIDE_YO_KIDS_SHA256 = "51ce5da5b1d7128431364b4c6c303f5e9ca4f2c1a91fac9651b78f4d1bf3c237"
# The hash of astroid's ``AstroidManager.cache_module``, which keeps the first module of a name, as
# SphinxCode.register_copy needs.
_CACHE_MODULE_SHA256 = "08c8c465a67ca8c5ed5b13073f20893c4a78e230ca11d3ce066840c39d06502f"
# The hash of Sphinx 9.2's ``PythonDomain.resolve_xref``, whose lookup order DocstringRoles.LOOKUP_TYPES copies.
_RESOLVE_XREF_SHA256 = "06ecbe4048c2923088981e6587e2bd1d8c81d57f710164885875d51218fb0cf7"
# The hashes of the upstream code Markdown docstrings rely on, by object: MyST-Parser 5.2.0's reStructuredText parse
# inside Markdown, whose steps the docstring parse takes in reverse, and the renderer methods that parse runs; Sphinx
# 9.2 napoleon's generic section, which MarkdownDocstring turns into a definition-list item; mdit-py-plugins 0.7.0's
# field-list rule, which DocstringMystRenderer guards by its name and its name marker.
_MARKDOWN_DOCSTRING_UPSTREAM_SHA256 = {
    DocutilsRenderer.render_restructuredtext: "94028357c0e6b3027e7fe9ba7e7aac0738d3e8f0cd37d0f55114d1271c474d5b",
    DocutilsRenderer.render: "ca9b812b250f8ed2d87783286906e4584c8e6b53465b1a015c805219395561fc",
    DocutilsRenderer.setup_render: "09ae3e2fe89715fd2d705d1dd13e941631e5e3a104214f3f2145d0d7f213ab8c",
    DocutilsRenderer._render_finalise: "be55d58b62adfe11c45f6832d6c4128241d65711e09dd03ad99e331c69603e23",
    GoogleDocstring._parse_custom_generic_section: ("78b6e41dc110d6bbca4fb81fad5c84ae6f71b9cf3313b0c1e95f9afa30d9e903"),
    GoogleDocstring._parse_generic_section: "727aaab78a50217da365dadd9fc0ea8175d37b2c46d60d68fb7c9e5c2a557e8e",
    fieldlist_plugin: "c837ff3bc8af42d5a0cf1c16f44a5a2b81298bc366295d24a3bbe1a67bdd56f0",
    parseNameMarker: "012312a3dc8d0c6a118f6c6ccc78b73d178067d2dd009a0517ad2bee9fda2292",
    # MarkdownDocstring's overrides: napoleon's kind of docstring, the Returns and Yields sections, the attributes, and
    # the napoleon helpers they call.
    GoogleDocstring.__init__: "486893a3256303118d559f530da0efc5d7e3524aa457774ca07e117d836de8b0",
    GoogleDocstring._consume_returns_section: ("21da61f0cdf2d7ed0905514901658d1f8e7a42c31823d3c32734a887800c4d10"),
    GoogleDocstring._parse_returns_section: "ea852810d63e86a9d8f299823af8c53df517418305b1e432baee1db54cd25021",
    GoogleDocstring._parse_yields_section: "baec85fc66011d813130125a6e00e35b47ec8d0af576f9170fdb6259ae5a9d04",
    GoogleDocstring._parse_attributes_section: ("91072fa74a7756c5c9e48ef4d20e98721b2d631ba5840d10d7ca27dc563b20ba"),
    GoogleDocstring._format_fields: "57de6a23843a59d1d80f99ab4d210592934de7d7d84cf9760905cf97703f5b3a",
    GoogleDocstring._consume_fields: "a525aaf6c9dc84cd4cee5d3d125e1fd05241ad39ded95c6bf8d3067688c510d9",
    # DocstringMystRenderer.require_space_after_field_name: markdown-it 4.3's rules, read through Ruler.__rules__.
    Ruler.__init__: "60e282bbc5d9275747bd75eb1766498bc564095fe015eb76420b8008819aa83f",
    Ruler.at: "5cea7778bdb16766414ca8b53ab62c70ceda647cf1fd95a71597b637da5f852e",
    Rule: "9bb81ced6435f345353a5140a607d4738918161bd7c21441acbe420be5e295e8",
    # DocstringMystRenderer.render_role and DocspecsiteMystRenderer.render_fence: MyST's line of a token.
    token_line: "6a9e9f112b72efc43f45cd3c581a3baabe82aa6f35f3a88f152ed31981d3a47c",
    # DocstringMystRenderer.render_heading: MyST's heading, whose rubric form it takes without the heading's target.
    DocutilsRenderer.render_heading: "0055314ca6bd9a126abd0070eb7abb76780b48b64a6548fe23b7d94a4c716b04",
    # MarkdownSummary: sphinx-autoapi 3.9.0's items, its object's raw docstring, and the rows of Sphinx's table.
    AutoapiSummary.get_items: "254a590845822976ef26501eda51d014f070f5ec976c915582ec3a845530ae73",
    PythonObject.__init__: "dba78ac9e430323a8946ef9c9a31dc17523a41bf3da38ec3fd3a6ae51869bde6",
    Autosummary.get_table: "ea9fe43a8179d90fa7a00d136631afda3cbc8a9ff367580ab2a165ea5cf35815",
}
# The hashes of more upstream code the code reference relies on, by object, each with the code that relies on it.
_CODE_REFERENCE_UPSTREAM_SHA256 = {
    # SphinxCode.objects_by_id and MarkdownSummary.get_items: the objects sphinx-autoapi 3.9.0 keeps on the environment.
    autoapi_mapper.Mapper.map: "4daa49a09479c099939741535b13f8ac17baccce89475d4fd9c65059f44d173d",
    # SphinxCode.should_list, make_inherited_note, decide_skip and resolve_source_link: the object data autoapi writes.
    autoapi_parser.Parser: "6c8001fad448c1c8cfb72fa8294a7093a694e5d2e91ec4f013b72b66ccb284e8",
    # SphinxCode.register_copy: astroid's module cache and its read of a file into it.
    AstroidManager.__init__: "4b936f075c331b4e3429ef39b0c05bfbecfc72dd3a2aac7647be75bd9e135c36",
    AstroidManager.ast_from_file: "9ff3dbf22b573e0aea6d036ee530ef9d7ec1db7c35191c02af75a2432580f77b",
    # DocstringRoles.run tells a role as written by the "refwarn" key Sphinx 9.2's role sets; find_owner reads the
    # "module" and "fullname" keys of the Python domain's signatures.
    XRefRole.create_xref_node: "714df7174d661a8da24a2b5ddfc94dbfc54ce070d793f6790a841f3fc04076d0",
    PyObject.handle_signature: "487186b61aaa673a925723947a83284f92c15a4d592dc630c539ca366454cdbd",
}
# The hashes of sphinx-autoapi 3.9.0's templates whose directives SphinxCode.DIRECTIVE reads in the generated pages.
_AUTOAPI_TEMPLATES_SHA256 = {
    "attribute.rst": "b563580298526377922b5df004888458b36c029b9f1d2d8a75dc5cb1ce7e7bd8",
    "data.rst": "c6f6e47ef4f51e6b18d8810d995c589b26ea4a551542e4776bf65b1af4a14c5a",
    "exception.rst": "6e693a03813ed1efe1aafb621b1203994f3a84ea76777e2030f94a974aca1f7f",
    "function.rst": "5e803784f3aa4c402853dab4b196866ccbc95655ff589c4214edd438791af576",
    "method.rst": "e70723595acf1b1dea8db6c0a87ec3bc6d05a6117667b6a8e0b163a9295396c9",
    "module.rst": "20a02bf3c1942323b877df8fc7605355d8101361dda522d47cff30af2e017169",
    "package.rst": "1392ffa52d7881cddf44c96f090ddb7b37fa99c9691714e3549793aaa58a0d59",
    "property.rst": "7f39ee07206a9c0c9d17a967e20a2f8f2e767ec4638d513b25a6308e0cad7e7e",
}
# The hashes of the upstream code the rest of the renderer relies on, by object, each with the code that relies on it.
_SITE_UPSTREAM_SHA256 = {
    # DocspecsiteMystRenderer: the MyST-Parser 5.2.0 methods it overrides and calls.
    DocutilsRenderer.render_link: "915103f5319275ca802628d0cb9dba27f68727228425f816589c93d5aa694741",
    DocutilsRenderer.render_link_url: "3137ca4bb2750923c5eb1257977ac6781a31d49451e7c70136cb89817cbae144",
    DocutilsRenderer.render_link_anchor: "1fc907864f384bec8864412919bd991a92d8a80cef8db594b19aa77ee58e97e5",
    DocutilsRenderer.render_image: "48d1079c82ea245614371ff2142cd1bc8a551d68db2593529c1dc5a5224625ea",
    DocutilsRenderer.render_fence: "55c905b3464f23c298a36cbec5cc2232bcbba99da1c79be5309d2a4dba075039",
    DocutilsRenderer.create_highlighted_code_block: "93cb560d0ac328a642bc661ee0cf8f3d90aaeb7015e680e9eeb8b52efd2756ee",
    # DocspecsiteMystRenderer.render_code_link: Sphinx 9.2's resolver keeps a cross-reference's first child.
    ReferencesResolver.run: "37d46e3d62c168c2f98500cdf28c5207b09e96ac2568268847d1863eb2ec4f75",
    # SphinxWarnings.collect: Sphinx 9.2's warning handler, whose filters it runs, and its log records.
    sphinx_logging.setup: "fd9a17e25eb64f2834f99bf4dd09bb3f071786baa976e2465426012ca90f50fa",
    sphinx_logging.LogCollector: "dcdae6c288d69f25800acf0c4c7759a03969f1f8c05f0749cc38881d0b9814bb",
    sphinx_logging.WarningSuppressor: "6889906f5d852b6a6db1ae1e159014e60f95b69117c50d539d64a60acb786612",
    sphinx_logging.WarningLogRecordTranslator: "3de8a9aa8059becb1507d426ebcbbee2831c2e8ca42a4dba54ceb00c771e32e4",
    sphinx_logging.SphinxLogRecordTranslator: "535b3091ead8f26bdeaf67a014b408c61ae42f746367e8e167ca7d1a1473a2d9",
    sphinx_logging.OnceFilter: "ebb92e952c69a3c5f483ba6e64bc18d4383a1d7894afede56e9ce684eccd506a",
    sphinx_logging.SphinxLogRecord: "7771530a71e8a669c1b94c4553ac0034c817297fff59204afb4a6418fbcea202",
    # SphinxSite.append_toctree: the node Sphinx 9.2's toctree directive makes.
    TocTree.run: "20b5d7a1cd2579cce2762610b808f826236e364fa83c70a3b2ac39a261db88d8",
    TocTree.parse_content: "e4d6f0729b59160787ea22dfa66ebb8809dc145c75a43f38e2224fd05452a7c3",
    # SphinxRenderer.run_sphinx: Sphinx 9.2's set-up of docutils around a run, as its command line does it.
    patch_docutils: "6e327a5fa0003b1f6176918f53ddf70f12b93379b5350954fb319b343400dc00",
    docutils_namespace: "9f309eea266e59985ade1271bd4a8b7374a0652d2997eac8a87ffcaaab260ce6",
    # DocspecsiteHTMLBuilder.index_page: Sphinx 9.2's feed of a page to the search index, which it overrides.
    StandaloneHTMLBuilder.index_page: "3054ded06e186096d3de83f0376844d37e00f426519eec80324a87ec3389a18d",
}
# The hashes of furo's templates whose blocks docspecsite's page chrome (templates/page.html) fills or edits, and of
# the one whose brand link templates/sidebar/brand.html replaces without a home doc.
_FURO_TEMPLATES_SHA256 = {
    "page.html": "ad8bad98317b2e09e018cde7113e90a32b3a87e0440cfab385d1bb7ca1c9cd6d",
    "base.html": "c6b65a3fc4089f835cc613050c1aeaf2eecbdb66118195291c5ce7651e7095de",
    "sidebar/brand.html": "847f4c19956c8a1eb3a19119eb51141c952ec9d784c192b607964e89a8cd2c8e",
}


_BUILD_PAGE_PATH = "reference/code/example/build/index.html"
_UI_PAGE_PATH = "reference/code/example/ui/index.html"
_ROLE_LINK = re.compile(
    r'<a class="reference internal" href="(?P<href>[^"]*)"[^>]*><code class="xref py[^"]*">(?P<text>.*?)</code></a>'
)
_CODE_GONE_MARKER_HTML = '<span class="marker code-gone">no longer exists</span>'
_EXAMPLE_BLOB_URL = "https://github.com/o/r/blob"
"""Where the source links of the example package's pages start: the ``source_url`` of ``example_tree``, ``/blob``."""
# A Mermaid code block, as a doc holds it and as a page shows it
_MERMAID_DIAGRAM_HTML = '<pre class="mermaid">flowchart LR\n  a --&gt; b\n</pre>'
_MERMAID_FENCE = "```mermaid\nflowchart LR\n  a --> b\n```\n"
# The two versions of the usage doc that _commit_two_usage_versions commits, both titled _USAGE_TITLE
_USAGE_DOC_PATH = "meta/usage.md"
_USAGE_LATEST_DATE = "2026-11-04"
_USAGE_LATEST_SUBJECT = "change usage"
_USAGE_LATEST_TEXT = "The latest text."
_USAGE_OLD_DATE = "2026-11-03"
_USAGE_OLD_SUBJECT = "write usage"
_USAGE_TITLE = "Usage"


def _build(root: Path, site_dir: Path, vendor_dir: Path | None = None) -> tuple[BuildResult, list[str]]:
    return build_and_record(root, site_dir, vendor_dir=vendor_dir, renderer=SiteRendererName.SPHINX)


def _commit_doc(root: Path, path: str, body: str, **front_matter: object) -> None:
    write_doc(root, path, body, **front_matter)
    make_commit(root, f"write {path}", "2026-11-03T12:00:00+00:00")


@pytest.fixture
def site_dir(tmp_path: Path) -> Path:
    return tmp_path / "site"


@pytest.fixture
def system_temp_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make a new directory the system's temporary directory, as ``TMPDIR`` would, for this test's own process."""
    temp_dir = (tmp_path / "system-tmp").resolve()
    temp_dir.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_dir))
    return temp_dir


def _commit_two_usage_versions(root: Path, old_body: str, **old_front_matter: object) -> tuple[str, str]:
    """Commit :data:`_USAGE_DOC_PATH` twice and return the short ids of the older and the latest version.

    The older version, of :data:`_USAGE_OLD_DATE` and :data:`_USAGE_OLD_SUBJECT`, has a body and front matter of its
    own; the latest, of :data:`_USAGE_LATEST_DATE` and :data:`_USAGE_LATEST_SUBJECT`, holds :data:`_USAGE_LATEST_TEXT`.
    """
    write_doc(root, _USAGE_DOC_PATH, old_body, title=_USAGE_TITLE, **old_front_matter)
    old_sha = make_commit(root, f"spec: {_USAGE_OLD_SUBJECT}", f"{_USAGE_OLD_DATE}T12:00:00+00:00")
    write_doc(root, _USAGE_DOC_PATH, f"# {_USAGE_TITLE}\n\n{_USAGE_LATEST_TEXT}\n", title=_USAGE_TITLE)
    latest_sha = make_commit(root, f"spec: {_USAGE_LATEST_SUBJECT}", f"{_USAGE_LATEST_DATE}T12:00:00+00:00")
    return shorten_sha(old_sha), shorten_sha(latest_sha)


def _read_version_page(site_dir: Path, short_id: str) -> str:
    """Return the archive page of a version of ``docs/meta/usage.md``."""
    return read_site_file(site_dir, f"meta/usage/v/{short_id}.html")


def _read_site_bytes(site_dir: Path) -> dict[str, bytes]:
    """Return the bytes of every file of a site, by its path in the site."""
    return {file.relative_to(site_dir).as_posix(): file.read_bytes() for file in site_dir.rglob("*") if file.is_file()}


def _list_archive_cache_entries(root: Path, entry_dir_name: str) -> list[Path]:
    """Return the entry files in one entry directory of the `sphinx` renderer's cache roots of a repo."""
    return sorted((root / ".docspecsite-cache").glob(f"*-sphinx-*/{entry_dir_name}/*"))


def _commit_two_build_versions(root: Path, old_body: str) -> str:
    """Commit the example package, then ``docs/architecture/build.md`` twice; return the older version's short id.

    The older version holds a body of its own; the latest only its title.
    """
    _commit_example(root)
    write_doc(root, "architecture/build.md", old_body)
    old_sha = make_commit(root, "spec: write build", "2026-11-06T12:00:00+00:00")
    write_doc(root, "architecture/build.md", "# Build\n")
    make_commit(root, "spec: change build", "2026-11-07T12:00:00+00:00")
    return shorten_sha(old_sha)


def test_myst_parse_is_body_parser_copies() -> None:
    # Pins upstream code DocspecsiteMystParser.parse copies (DSS-0009): on a change, copy the new body and update.
    source = inspect.getsource(MystParser.parse)
    assert hashlib.sha256(source.encode()).hexdigest() == _MYST_PARSE_SHA256


def test_upstream_code_code_reference_copies_is_unchanged() -> None:
    template = Path(autoapi.__file__).parent / "templates/python/class.rst"
    assert hashlib.sha256(template.read_bytes()).hexdigest() == _AUTOAPI_CLASS_TEMPLATE_SHA256
    link_objs = inspect.getsource(autoapi_mapper._link_objs)
    assert hashlib.sha256(link_objs.encode()).hexdigest() == _AUTOAPI_LINK_OBJS_SHA256
    resolve_xref = inspect.getsource(PythonDomain.resolve_xref)
    assert hashlib.sha256(resolve_xref.encode()).hexdigest() == _RESOLVE_XREF_SHA256
    find_obj = inspect.getsource(PythonDomain.find_obj)
    assert hashlib.sha256(find_obj.encode()).hexdigest() == _FIND_OBJ_SHA256
    hide_yo_kids = inspect.getsource(autoapi_mapper.Mapper._hide_yo_kids)
    assert hashlib.sha256(hide_yo_kids.encode()).hexdigest() == _HIDE_YO_KIDS_SHA256
    cache_module = inspect.getsource(type(astroid.MANAGER).cache_module)
    assert hashlib.sha256(cache_module.encode()).hexdigest() == _CACHE_MODULE_SHA256


def _list_changed_upstream(hashes: Mapping[Any, str]) -> list[str]:
    """Return the names of the upstream objects whose source no longer has its hash."""
    return [
        upstream.__qualname__
        for upstream, sha256 in hashes.items()
        if hashlib.sha256(inspect.getsource(upstream).encode()).hexdigest() != sha256
    ]


def _list_changed_files(directory: Path, hashes: Mapping[str, str]) -> list[str]:
    """Return the names of the upstream files in a directory whose content no longer has its hash."""
    return [
        name for name, sha256 in hashes.items() if hashlib.sha256((directory / name).read_bytes()).hexdigest() != sha256
    ]


def test_upstream_code_markdown_docstrings_rely_on_is_unchanged() -> None:
    assert _list_changed_upstream(_MARKDOWN_DOCSTRING_UPSTREAM_SHA256) == []


def test_upstream_code_code_reference_relies_on_is_unchanged() -> None:
    assert _list_changed_upstream(_CODE_REFERENCE_UPSTREAM_SHA256) == []
    assert _list_changed_files(Path(autoapi.__file__).parent / "templates/python", _AUTOAPI_TEMPLATES_SHA256) == []


def test_upstream_code_site_relies_on_is_unchanged() -> None:
    assert _list_changed_upstream(_SITE_UPSTREAM_SHA256) == []
    assert _list_changed_files(Path(furo.__file__).parent / "theme/furo", _FURO_TEMPLATES_SHA256) == []


def test_sphinx_build_writes_latest_doc_pages_with_furo(git_repo: Path, site_dir: Path) -> None:
    result, messages = _build(git_repo, site_dir)
    assert result.page_count == len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT
    assert [(count.label, count.count) for count in result.counts] == [
        (PageCountLabel.RENDERED, len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT),
        (PageCountLabel.FROM_CACHE, 0),
    ]
    assert all((site_dir / page).is_file() for page in _GIT_REPO_PAGES)
    assert (site_dir / "search.html").is_file()
    assert (site_dir / "genindex.html").is_file()
    assert (site_dir / "_static/docspecsite.css").is_file()
    assert (site_dir / "llms.txt").is_file()
    assert "furo" in read_site_file(site_dir, "index.html")
    roadmap = read_site_file(site_dir, "roadmap.html")
    assert '<a class="sidebar-brand" href="index.html">' in roadmap
    assert '<a href="index.html"><div class="brand">' in roadmap
    for left_out in ("objects.inv", ".buildinfo", "_sources", "_images", "_downloads", "py-modindex.html"):
        assert not (site_dir / left_out).exists(), left_out
    assert messages == []


def test_each_sphinx_build_works_in_new_system_temporary_dir_removed_afterwards(
    git_repo: Path, site_dir: Path, system_temp_dir: Path, monkeypatch: pytest.MonkeyPatch
):
    add_chrome = SphinxSite.add_chrome
    output_dirs: set[Path] = set()

    def record_output_dir(self: SphinxSite, app: Sphinx, pagename: str, *args: Any) -> None:
        output_dirs.add(app.outdir)
        add_chrome(self, app, pagename, *args)

    monkeypatch.setattr(SphinxSite, "add_chrome", record_output_dir)
    _build(git_repo, site_dir)
    _build(git_repo, site_dir)
    assert len(output_dirs) == 2
    assert all(output_dir.is_relative_to(system_temp_dir) for output_dir in output_dirs)
    assert list(system_temp_dir.iterdir()) == []
    assert not (git_repo / ".docspecsite-cache/sphinx").exists()


def test_cache_dir_that_cannot_be_written_only_disables_caching(git_repo: Path, site_dir: Path):
    (git_repo / ".docspecsite-cache").write_text("not a directory", encoding="utf-8")
    result, _ = _build(git_repo, site_dir)
    assert result.page_count == len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT
    # A cache that cannot be written only disables caching: a second build takes nothing from it.
    second_result, _ = _build(git_repo, site_dir)
    assert second_result.page_count == len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT
    assert find_page_count(second_result, PageCountLabel.FROM_CACHE) == 0


def test_two_sphinx_builds_of_one_repo_at_same_time(git_repo: Path, tmp_path: Path) -> None:
    # Older versions and a diff, so both builds write and read the same cache entries.
    _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    command = [sys.executable, "-m", "docspecsite.cli", "--repo", str(git_repo), "build", "--renderer", "sphinx"]
    # Both builds take their build directories from one system temporary directory.
    shared_temp_dir = tmp_path / "system-tmp"
    shared_temp_dir.mkdir()
    env = {**os.environ, "TMPDIR": str(shared_temp_dir)}
    processes = [
        subprocess.Popen([*command, "--out", str(tmp_path / name)], stderr=subprocess.PIPE, env=env)
        for name in ("a", "b")
    ]
    for process in processes:
        _, stderr = process.communicate(timeout=_SUBPROCESS_TIMEOUT_S)
        assert process.returncode == 0, stderr
    assert sorted(p.relative_to(tmp_path / "a") for p in (tmp_path / "a").rglob("*")) == sorted(
        p.relative_to(tmp_path / "b") for p in (tmp_path / "b").rglob("*")
    )
    assert list(shared_temp_dir.iterdir()) == []
    assert not (git_repo / ".docspecsite-cache/sphinx").exists()


def test_myst_syntax_and_directive_fences_stay_plain_commonmark(git_repo: Path, site_dir: Path) -> None:
    body = "# X\n\n% not a comment\n\n+++\n\n```{note}\nnot a directive\n```\n"
    _commit_doc(git_repo, "meta/x.md", body)
    _, messages = _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert "% not a comment" in page
    assert "+++" in page
    assert "not a directive" in page
    assert 'class="admonition' not in page
    assert messages == []


def test_heading_link_uses_both_ids(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(
        git_repo, "meta/x.md", "# X\n\n## Don't\n\nSee [it](#dont) and [vocabulary](vocabulary.md#vocabulary).\n"
    )
    _, messages = _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert 'id="don-t"' in page
    assert 'id="dont"' in page
    assert 'href="#don-t"' in page
    assert 'href="vocabulary.html#vocabulary"' in page
    assert messages == []


def test_link_to_missing_target_shows_marker_and_warns(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [gone](missing.md) and [flow](img/flow.png).\n")
    _, messages = _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert page.count('<span class="marker not-found">not found</span>') == 2
    assert "gone" in page
    assert 'href="missing' not in page
    assert len([m for m in messages if m.startswith("docs/meta/x.md") and "missing.md" in m]) == 1


def test_link_to_redirect_doc_is_marked_moved(git_repo: Path, site_dir: Path) -> None:
    write_doc(git_repo, "meta/new.md", "# New\n")
    write_doc(
        git_repo,
        "meta/old.md",
        "# Old\n",
        status="redirect",
        redirect_kind="renamed",
        redirect_to=["meta/new.md"],
        reason="A better name.",
    )
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [old](old.md).\n")
    _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert '<a class="reference internal" href="old.html">' in page
    assert '<span class="marker moved">→ moved</span>' in page
    notice = read_site_file(site_dir, "meta/old.html")
    assert '<div class="redirect-notice">\n<strong>Renamed</strong>' in notice
    assert '<li><a href="new.html">new</a></li>' in notice
    assert '<p class="reason">A better name.</p>' in notice


def test_embedded_image_points_at_copied_file(git_repo: Path, site_dir: Path) -> None:
    (git_repo / "docs/meta/img").mkdir()
    (git_repo / "docs/meta/img/flow.png").write_bytes(b"png")
    _commit_doc(git_repo, "meta/x.md", "# X\n\n![The flow](img/flow.png)\n")
    _, messages = _build(git_repo, site_dir)
    assert '<img src="img/flow.png" alt="The flow">' in read_site_file(site_dir, "meta/x.html")
    assert (site_dir / "meta/img/flow.png").read_bytes() == b"png"
    assert not (site_dir / "_images").exists()
    assert messages == []


def test_embedded_image_address_is_percent_encoded(git_repo: Path, site_dir: Path) -> None:
    (git_repo / "docs/meta/my pic.png").write_bytes(b"png")
    _commit_doc(git_repo, "meta/x.md", "# X\n\n![A pic](my%20pic.png)\n")
    _build(git_repo, site_dir)
    assert '<img src="my%20pic.png" alt="A pic">' in read_site_file(site_dir, "meta/x.html")


def _find_line_number(root: Path, path: str, start: str) -> int:
    """Return the 1-based number of the first line of a doc's file that starts with a text."""
    lines = (root / "docs" / path).read_text(encoding="utf-8").splitlines()
    return next(number for number, line in enumerate(lines, 1) if line.startswith(start))


def test_warning_of_documentation_tool_names_doc_and_line(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n\nText.\n\nSee [vocabulary](vocabulary.md#no-such-heading).\n")
    _, messages = _build(git_repo, site_dir)
    line_number = _find_line_number(git_repo, "meta/x.md", "See [vocabulary]")
    message = "local id not found in doc 'meta/vocabulary': 'no-such-heading' [myst.xref_missing]"
    assert [m for m in messages if m.startswith("docs/meta/x.md")] == [f"docs/meta/x.md:{line_number}: {message}"]
    assert not [m for m in messages if ".docspecsite-cache" in m]


def test_removed_heading_warns_on_next_build(git_repo: Path, site_dir: Path) -> None:
    write_doc(git_repo, "meta/setup.md", "# Setup\n\n## Install\n")
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [install](setup.md#install).\n")
    _, first_messages = _build(git_repo, site_dir)
    assert first_messages == []
    _commit_doc(git_repo, "meta/setup.md", "# Setup\n")
    _, messages = _build(git_repo, site_dir)
    line_number = _find_line_number(git_repo, "meta/x.md", "See [install]")
    message = "local id not found in doc 'meta/setup': 'install' [myst.xref_missing]"
    assert [m for m in messages if m.startswith("docs/meta/x.md:")] == [f"docs/meta/x.md:{line_number}: {message}"]


def test_strict_stops_on_warning_of_documentation_tool(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [vocabulary](vocabulary.md#no-such-heading).\n")
    with pytest.raises(BuildError, match=r"^strict: docs/meta/x\.md:\d+: local id not found"):
        run_build(git_repo, "main", site_dir, renderer=SiteRendererName.SPHINX, is_strict=True)
    assert not site_dir.exists()


@pytest.fixture
def failing_sphinx(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make the extension's page chrome handler raise, as a bug inside Sphinx's run would."""

    def fail(self: SphinxSite, app: Sphinx, pagename: str, *args: object, **kwargs: object) -> None:
        raise ValueError(f"boom at {app.srcdir}/{pagename}.md")

    monkeypatch.setattr(SphinxSite, "add_chrome", fail)
    yield


@pytest.mark.usefixtures("failing_sphinx")
# The command prints the internal error warning before it reports the failure; as an error the warning would stop it
# before it prints.
@pytest.mark.filterwarnings("default::docspecsite.errors.InternalErrorWarning")
@pytest.mark.parametrize("strict_option", [pytest.param([], id="default"), pytest.param(["--strict"], id="strict")])
def test_failure_inside_sphinx_stops_build_and_keeps_earlier_site(
    git_repo: Path,
    site_dir: Path,
    system_temp_dir: Path,
    capsys: pytest.CaptureFixture[str],
    strict_option: list[str],
):
    site_dir.mkdir()
    (site_dir / "earlier.html").write_text("earlier", encoding="utf-8")
    assert main(["--repo", str(git_repo), "build", "--renderer", "sphinx", *strict_option, "--out", str(site_dir)]) == 1
    stderr_lines = capsys.readouterr().err.splitlines()
    error_lines = [line for line in stderr_lines if line.startswith("error: ")]
    assert len(error_lines) == 1
    assert error_lines[0].startswith("error: sphinx: ExtensionError: ")
    assert "boom" in error_lines[0]
    # The failure is reported once: no second line for the same failure, such as the strict warning's.
    assert [line for line in stderr_lines if line.startswith("docspecsite build: ")] == []
    assert [path.name for path in site_dir.iterdir()] == ["earlier.html"]
    # The failed build's directory is removed too.
    assert list(system_temp_dir.iterdir()) == []


@pytest.mark.usefixtures("failing_sphinx")
def test_failure_inside_sphinx_is_internal_error_of_build_module(git_repo: Path, site_dir: Path) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("default")
        # What PYTHONWARNINGS=error::RuntimeWarning:docspecsite.build sets.
        warnings.filterwarnings("error", category=RuntimeWarning, module=r"docspecsite\.build")
        with pytest.raises(InternalErrorWarning, match=r"^sphinx: internal error: ExtensionError: ") as raised:
            run_build(git_repo, "main", site_dir, renderer=SiteRendererName.SPHINX)
    assert "boom" in str(raised.value.__context__)


@pytest.mark.usefixtures("failing_sphinx")
def test_failure_inside_sphinx_names_no_build_directory(git_repo: Path, site_dir: Path) -> None:
    with pytest.warns(InternalErrorWarning) as recorded, pytest.raises(RendererError) as raised:
        run_build(git_repo, "main", site_dir, renderer=SiteRendererName.SPHINX)
    texts = [str(w.message) for w in recorded] + [str(raised.value)]
    assert [text for text in texts if ".docspecsite-cache" in text] == []
    assert "boom at docs/" in str(raised.value)
    assert "boom at docs/" in str(recorded[0].message)


def test_warnings_before_failure_inside_sphinx_are_issued(
    git_repo: Path, site_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_chrome = SphinxSite.add_chrome

    def fail_on_the_last_page(self: SphinxSite, app: Sphinx, pagename: str, *args: Any) -> None:
        # Sphinx writes the pages in docname order, so meta/x's page and its warning come before roadmap's.
        if pagename == "roadmap":
            raise ValueError("boom")
        add_chrome(self, app, pagename, *args)

    monkeypatch.setattr(SphinxSite, "add_chrome", fail_on_the_last_page)
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [vocabulary](vocabulary.md#no-such-heading).\n")
    with (
        pytest.warns(DocspecsiteWarning, match="no-such-heading"),
        pytest.warns(InternalErrorWarning),
        pytest.raises(RendererError),
    ):
        run_build(git_repo, "main", site_dir, renderer=SiteRendererName.SPHINX)


def test_strict_reports_failure_inside_sphinx_after_warning_by_its_error_line_alone(
    git_repo: Path, site_dir: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    add_chrome = SphinxSite.add_chrome

    def fail_on_the_last_page(self: SphinxSite, app: Sphinx, pagename: str, *args: Any) -> None:
        # Sphinx writes the pages in docname order, so meta/x's page and its warning come before roadmap's.
        if pagename == "roadmap":
            raise ValueError("boom")
        add_chrome(self, app, pagename, *args)

    monkeypatch.setattr(SphinxSite, "add_chrome", fail_on_the_last_page)
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [vocabulary](vocabulary.md#no-such-heading).\n")
    assert main(["--repo", str(git_repo), "build", "--renderer", "sphinx", "--strict", "--out", str(site_dir)]) == 1
    stderr_lines = capsys.readouterr().err.splitlines()
    assert len(stderr_lines) == 1
    assert stderr_lines[0].startswith("error: sphinx: ExtensionError: ")
    assert "boom" in stderr_lines[0]
    assert not site_dir.exists()


def test_warning_through_symlinked_repo_path_names_doc(git_repo: Path, tmp_path: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n\nSee [vocabulary](vocabulary.md#no-such-heading).\n")
    repo_link = tmp_path / "repo-link"
    repo_link.symlink_to(git_repo)
    _, messages = _build(repo_link, site_dir)
    line_number = _find_line_number(git_repo, "meta/x.md", "See [vocabulary]")
    message = "local id not found in doc 'meta/vocabulary': 'no-such-heading' [myst.xref_missing]"
    assert [m for m in messages if "no-such-heading" in m] == [f"docs/meta/x.md:{line_number}: {message}"]


def test_repo_without_home_doc_is_built_without_root_page(git_repo: Path, site_dir: Path) -> None:
    (git_repo / "docs/index.md").unlink()
    make_commit(git_repo, "remove the home doc", "2026-11-03T12:00:00+00:00")
    result, messages = _build(git_repo, site_dir)
    assert (result.errors, result.failed_count) == ((), 0)
    assert (site_dir / "roadmap.html").is_file()
    assert (site_dir / "meta/vocabulary.html").is_file()
    assert not (site_dir / "index.html").exists()
    # The site's name in the side bar and in the top bar of small screens, as text: there is no home page to link.
    for page_path in ("roadmap.html", "status.html"):
        page = read_site_file(site_dir, page_path)
        assert 'href="index.html"' not in page, page_path
        assert '<span class="sidebar-brand-text">Docs</span>' in page, page_path
        assert '<div class="brand">Docs</div>' in page, page_path
    assert messages == []


def test_page_that_fails_gets_no_page_and_no_navigation_entry(
    git_repo: Path, site_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _commit_doc(git_repo, "meta/a.md", "# A\n")
    make_chrome = SphinxPageMaker.make_chrome

    def fail_for_a(self: SphinxPageMaker) -> PageChrome:
        if self.version.path == "meta/a.md":
            raise CodeError("broken")
        return make_chrome(self)

    monkeypatch.setattr(SphinxPageMaker, "make_chrome", fail_for_a)
    result, messages = _build(git_repo, site_dir)
    assert [error.partition("@")[0] for error in result.errors] == ["docs/meta/a.md"]
    assert not (site_dir / "meta/a.html").exists()
    assert "a.html" not in read_site_file(site_dir, "meta/index.html")
    assert messages == []


def test_doc_at_reserved_path_of_sphinx_renderer_fails(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "search.md", "# Search\n")
    result, _ = _build(git_repo, site_dir)
    assert result.errors == (
        "docs/search.md: ReservedPathError: reserved path: the doc's page would take the URL of the search page",
    )
    assert result.failed_count == 1
    assert "<h1>Search" not in read_site_file(site_dir, "search.html")


def test_copied_file_at_generated_path_is_left_out(git_repo: Path, site_dir: Path) -> None:
    (git_repo / "docs/searchindex.js").write_text("mine", encoding="utf-8")
    (git_repo / "docs/_static").mkdir()
    (git_repo / "docs/_static/extra.css").write_text("mine", encoding="utf-8")
    make_commit(git_repo, "add files at generated paths", "2026-11-03T12:00:00+00:00")
    _, messages = _build(git_repo, site_dir)
    assert "docs/searchindex.js: path of a generated file; left out" in messages
    assert "docs/_static/extra.css: path of a generated file; left out" in messages
    assert read_site_file(site_dir, "searchindex.js") != "mine"
    assert not (site_dir / "_static/extra.css").exists()


def test_page_shows_every_status_and_its_chrome(git_repo: Path, site_dir: Path):
    _commit_doc(
        git_repo,
        "meta/x.md",
        "# X\n",
        status=["specified", "implemented"],
        components=["docs-system"],
        tags=["rendering"],
        related=["meta/vocabulary.md"],
    )
    write_doc(git_repo, "meta/y.md", "# Y\n\nSee [x](x.md).\n", status=None, layer="guides")
    make_commit(git_repo, "link x", "2026-11-04T12:00:00+00:00")
    _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert '<span class="status status-specified">specified</span>\n<span class="status status-implemented">' in page
    assert '<a class="component" href="../components/docs-system.html">docs-system</a>' in page
    assert '<a class="tag" href="../tags/rendering.html">#rendering</a>' in page
    # The breadcrumb ends with the page's own title, as the page's heading shows it.
    assert (
        '<nav class="breadcrumb">\n<a href="../index.html">index</a><span class="sep">›</span>\n'
        '<a href="index.html">index</a><span class="sep">›</span>\n<span class="current">X</span>\n</nav>'
    ) in page
    assert '<aside class="related">\n<h2>Related</h2>\n<ul>\n<li><a href="vocabulary.html">' in page
    assert '<aside class="backlinks">\n<h2>Linked from</h2>\n<ul>\n<li><a href="y.html">y</a></li>' in page
    assert '<a href="../status.html">Status</a>' in page
    assert (
        'class="status '
        not in read_site_file(site_dir, "meta/y.html").split('<div class="doc-info">')[1].split("</div>")[0]
    )


def test_navigation_follows_directory_indexes(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/a.md", "# A\n")
    _, messages = _build(git_repo, site_dir)
    sidebar = read_site_file(site_dir, "meta/index.html").split('class="sidebar-tree"')[1].split("</div>")[0]
    hrefs = re.findall(r'<a class="(?:current )?reference internal" href="([^"]+)">', sidebar)
    # The root's children and each index's own, in path order: the docs' tree, not the index's link list.
    assert hrefs == [
        "../architecture/index.html",
        "../architecture/components.html",
        "#",
        "a.html",
        "vocabulary.html",
        "../roadmap.html",
    ]
    assert not [m for m in messages if "toctree" in m]


def test_mermaid_diagrams_load_vendored_bundle(git_repo: Path, site_dir: Path, tmp_path: Path) -> None:
    vendor_dir = tmp_path / "vendor"
    (vendor_dir / "mermaid").mkdir(parents=True)
    (vendor_dir / "mermaid/mermaid.min.js").write_text("// mermaid", encoding="utf-8")
    _commit_doc(git_repo, "meta/x.md", "# X\n\n```mermaid\nflowchart LR\n  a --> b\n```\n")
    _, messages = _build(git_repo, site_dir, vendor_dir=vendor_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert '<pre class="mermaid">flowchart LR\n  a --&gt; b\n</pre>' in page
    assert '<script src="../_static/mermaid.min.js"></script>' in page
    assert "mermaid.min.js" not in read_site_file(site_dir, "meta/vocabulary.html")
    assert read_site_file(site_dir, "_static/mermaid.min.js") == "// mermaid"
    assert messages == []


def test_without_bundle_diagrams_are_shown_as_source(
    git_repo: Path, site_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DOCSPECSITE_VENDOR_DIR", raising=False)
    _commit_doc(git_repo, "meta/x.md", "# X\n\n```mermaid\nflowchart LR\n```\n")
    _, messages = _build(git_repo, site_dir)
    assert "mermaid bundle not found (DOCSPECSITE_VENDOR_DIR is not set); diagrams are shown as source" in messages
    assert "mermaid.min.js" not in read_site_file(site_dir, "meta/x.html")


def test_older_version_is_shown_on_archive_page(git_repo: Path, site_dir: Path):
    old_id, latest_id = _commit_two_usage_versions(
        git_repo,
        "# Usage\n\nThe old text.\n",
        status=["implemented"],
        components=["docs-system"],
        tags=["rendering"],
        related=["meta/vocabulary.md"],
    )
    _, messages = _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    assert f"<title>[OLD] {_USAGE_TITLE} — index</title>" in page
    # The site's name leads to the home page, the link of the top bar to the doc's latest page.
    assert (
        '<header class="archive-top">\n<a class="site-name" href="../../../index.html">index</a>\n'
        '<a class="latest-link" href="../../usage.html">Latest version of this doc</a>\n</header>'
    ) in page
    assert (
        f'<div class="old-banner">⚠ OLD VERSION — {_USAGE_OLD_DATE}, {old_id} — this is NOT the current spec. '
        '<a href="../../usage.html">→ Latest version</a></div>'
    ) in page
    assert (
        '<nav class="breadcrumb">\n<a href="../../../index.html">index</a><span class="sep">›</span>\n'
        '<a href="../../index.html">index</a><span class="sep">›</span>\n'
        f'<span class="current">{_USAGE_TITLE}</span>\n</nav>'
    ) in page
    assert '<span class="status status-implemented">implemented</span>' in page
    assert '<a class="component" href="../../../components/docs-system.html">docs-system</a>' in page
    assert '<a class="tag" href="../../../tags/rendering.html">#rendering</a>' in page
    assert (
        f'<details class="version-picker">\n<summary>{_USAGE_OLD_DATE} · {old_id} · {_USAGE_OLD_SUBJECT}</summary>\n'
        f'<ul>\n<li><a href="../../usage.html">{_USAGE_LATEST_DATE} · {latest_id} · {_USAGE_LATEST_SUBJECT}</a></li>\n'
        f'<li class="current"><a href="{old_id}.html" aria-current="page">{_USAGE_OLD_DATE} · {old_id} · '
        f"{_USAGE_OLD_SUBJECT}"
        "</a></li>\n</ul>\n</details>"
    ) in page
    # The first version has no diff page to link to.
    assert "diff-link" not in page
    assert '<aside class="related">\n<h2>Related</h2>\n<ul>\n<li><a href="../../vocabulary/v/' in page
    assert "The old text." in page
    assert messages == []


def test_older_version_that_redirects_shows_redirect_notice(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(
        git_repo,
        "# Usage\n\nGone to the vocabulary.\n",
        status="redirect",
        redirect_kind="renamed",
        redirect_to=["meta/vocabulary.md"],
        reason="A better name.",
    )
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    # The target as it was when the version was written: the vocabulary's version page.
    assert re.search(
        r'<div class="redirect-notice">\n<strong>Renamed</strong>\n<ul>\n'
        r'<li><a href="\.\./\.\./vocabulary/v/\w{12}\.html">vocabulary</a></li>\n</ul>\n'
        r'<p class="reason">A better name\.</p>\n</div>',
        page,
    )


def test_archive_page_has_no_ways_through_whole_site(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    for furo_part in ("sidebar-drawer", "sidebar-search", "theme-toggle", "related-pages", "mobile-header"):
        assert furo_part not in page, furo_part
    # The stylesheets of a full page, in its order and from the site's root, so the archive page looks like the full
    # pages: the root page's list, three directories up.
    stylesheet_pattern = r'<link rel="stylesheet" type="text/css" href="([^"?]+)\?v=\w+"'
    full_page_stylesheet_hrefs = re.findall(stylesheet_pattern, read_site_file(site_dir, "index.html"))
    archive_page_stylesheet_hrefs = re.findall(stylesheet_pattern, page)
    assert "_static/docspecsite.css" in full_page_stylesheet_hrefs
    assert archive_page_stylesheet_hrefs == [f"../../../{href}" for href in full_page_stylesheet_hrefs]
    assert "<script" not in page


def test_archive_page_lists_headings_of_its_version_above_text(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n\n## Install\n\n## Run\n")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    # The list inside the entry of the title in Sphinx's table of contents; this pins its markup (toc).
    contents = (
        '<nav class="contents">\n<p class="contents-title">Contents</p>\n<ul>\n'
        '<li><a class="reference internal" href="#install">Install</a></li>\n'
        '<li><a class="reference internal" href="#run">Run</a></li>\n</ul>\n</nav>'
    )
    # The title is lifted out of the body above the badges, once; this pins the markup of Sphinx's body.
    title = '<h1>Usage<a class="headerlink" href="#usage" title="Link to this heading">¶</a></h1>'
    assert page.count(title) == 1
    positions = [page.index(part) for part in (title, '<div class="doc-info">', "version-picker", contents)]
    assert positions == sorted(positions)
    assert page.index(contents) < page.index("The old text.")


def test_contents_of_version_with_several_top_level_headings_leave_out_title(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(git_repo, "## A\n\n### A1\n\n## B\n")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    # The first heading is the title, lifted out of the body; the headings below it and the other top-level ones
    # are listed.
    assert page.count("<h1>A<a") == 1
    assert (
        '<nav class="contents">\n<p class="contents-title">Contents</p>\n<ul>\n'
        '<li><a class="reference internal" href="#a1">A1</a></li>\n'
        '<li><a class="reference internal" href="#b">B</a></li>\n</ul>\n</nav>'
    ) in page


def test_version_without_headings_below_its_title_has_no_contents(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(git_repo, "The old text, without a heading.\n")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    assert 'class="contents"' not in page
    # Without a heading the title comes from the front matter.
    assert f"<h1>{_USAGE_TITLE}</h1>" in page


def test_text_of_older_version_shows_its_diagram(git_repo: Path, site_dir: Path, tmp_path: Path):
    vendor_dir = tmp_path / "vendor"
    (vendor_dir / "mermaid").mkdir(parents=True)
    (vendor_dir / "mermaid/mermaid.min.js").write_text("// mermaid", encoding="utf-8")
    old_id, _ = _commit_two_usage_versions(git_repo, f"# Usage\n\n{_MERMAID_FENCE}")
    _, messages = _build(git_repo, site_dir, vendor_dir=vendor_dir)
    page = _read_version_page(site_dir, old_id)
    assert _MERMAID_DIAGRAM_HTML in page
    assert '<script src="../../../_static/mermaid.min.js"></script>' in page
    assert read_site_file(site_dir, "_static/mermaid.min.js") == "// mermaid"
    assert "mermaid.min.js" not in read_site_file(site_dir, "meta/usage.html")
    assert messages == []
    # With the version's body from the cache, the page still loads the bundle, and the site still has it.
    rebuilt_dir = tmp_path / "rebuilt"
    _build(git_repo, rebuilt_dir, vendor_dir=vendor_dir)
    assert _read_version_page(rebuilt_dir, old_id) == page
    assert read_site_file(rebuilt_dir, "_static/mermaid.min.js") == "// mermaid"


def test_latest_version_keeps_full_page_with_version_picker(git_repo: Path, site_dir: Path):
    old_id, latest_id = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _build(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/usage.html")
    assert "sidebar-drawer" in page
    assert "sidebar-search" in page
    assert "old-banner" not in page
    assert (
        f'<details class="version-picker">\n<summary>{_USAGE_LATEST_DATE} · {latest_id} · {_USAGE_LATEST_SUBJECT}'
        "</summary>\n<ul>\n"
        f'<li class="current"><a href="usage.html" aria-current="page">{_USAGE_LATEST_DATE} · {latest_id} · '
        f"{_USAGE_LATEST_SUBJECT}</a></li>\n"
        f'<li><a href="usage/v/{old_id}.html">{_USAGE_OLD_DATE} · {old_id} · {_USAGE_OLD_SUBJECT}</a></li>\n</ul>\n'
        "</details>\n"
        f'<a class="diff-link" href="usage/v/{latest_id}.diff.html">diff vs previous</a>'
    ) in page
    assert page.index('<div class="doc-info">') < page.index("version-picker") < page.index(_USAGE_LATEST_TEXT)


def test_latest_versions_page_at_its_own_address_is_archive_page_without_warning(git_repo: Path, site_dir: Path):
    _, latest_id = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, latest_id)
    assert f"<title>{_USAGE_TITLE} — index</title>" in page
    assert '<a class="latest-link" href="../../usage.html">Latest version of this doc</a>' in page
    assert "old-banner" not in page
    assert f'<li class="current"><a href="../../usage.html" aria-current="page">{_USAGE_LATEST_DATE} · {latest_id}' in (
        page
    )
    assert f'<a class="diff-link" href="{latest_id}.diff.html">diff vs previous</a>' in page
    assert _USAGE_LATEST_TEXT in page


def test_page_of_older_version_lists_version_added_since(git_repo: Path, site_dir: Path):
    old_id, _ = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _build(git_repo, site_dir)
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nThe newest text.\n", title="Usage")
    newest_id = shorten_sha(make_commit(git_repo, "spec: change usage again", "2026-11-05T12:00:00+00:00"))
    _build(git_repo, site_dir)
    assert f'<li><a href="../../usage.html">2026-11-05 · {newest_id} · change usage again</a></li>' in (
        _read_version_page(site_dir, old_id)
    )


def test_links_in_version_lead_from_its_page_with_slug(git_repo: Path, site_dir: Path):
    (git_repo / "docs/meta/img").mkdir()
    (git_repo / "docs/meta/img/flow.png").write_bytes(b"png")
    old_id, _ = _commit_two_usage_versions(
        git_repo,
        "# Usage\n\n## Don't\n\nSee [it](#dont) and [vocabulary](vocabulary.md#vocabulary).\n\n"
        "![The flow](img/flow.png)\n",
    )
    _, messages = _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    assert '<a class="reference external" href="#dont">it</a>' in page
    assert re.search(r'<a class="reference external" href="\.\./\.\./vocabulary/v/\w{12}\.html#vocabulary">', page)
    assert 'id="dont"' in page
    assert 'id="don-t"' in page
    assert '<img src="../../img/flow.png" alt="The flow">' in page
    assert messages == []


def test_old_versions_link_to_file_that_no_longer_exists_is_not_found_without_warning(git_repo: Path, site_dir: Path):
    add_files(git_repo, {"src/pkg/old.py": b"x = 1\n"})
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nSee [the old module](../../src/pkg/old.py).\n")
    old_id = shorten_sha(make_commit(git_repo, "spec: write usage", "2026-11-03T12:00:00+00:00"))
    (git_repo / "src/pkg/old.py").rename(git_repo / "src/pkg/new.py")
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nNo link.\n")
    make_commit(git_repo, "spec: rename the module", "2026-11-04T12:00:00+00:00")
    _, messages = _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    assert 'the old module<span class="marker not-found">not found</span>' in page
    assert "old.py" not in page
    assert messages == []


def test_older_versions_give_no_warning_of_documentation_tool(git_repo: Path, site_dir: Path):
    # Each line of the older version makes MyST or Sphinx warn: a skipped heading level, an unknown lexer, and a
    # heading the linked doc does not have.
    _commit_two_usage_versions(
        git_repo,
        "# Usage\n\n### Skipped level\n\n```nosuchlexer\nx\n```\n\n"
        "See [the vocabulary](vocabulary.md#no-such-heading) and [here](#no-such-heading).\n",
    )
    result, messages = _build(git_repo, site_dir)
    assert result.errors == ()
    assert messages == []


def test_version_that_is_not_valid_utf8_fails_only_its_page(git_repo: Path, site_dir: Path):
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nThe first text.\n")
    first_id = shorten_sha(make_commit(git_repo, "spec: write usage", "2026-11-03T12:00:00+00:00"))
    (git_repo / "docs" / _USAGE_DOC_PATH).write_bytes(b"---\ntitle: \xff\n---\n")
    bad_id = shorten_sha(make_commit(git_repo, "spec: break usage", "2026-11-04T12:00:00+00:00"))
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nFixed.\n")
    fixed_id = shorten_sha(make_commit(git_repo, "spec: fix usage", "2026-11-05T12:00:00+00:00"))
    result, _ = _build(git_repo, site_dir)
    message = "NotUtf8Error: docs/meta/usage.md: not valid UTF-8 (invalid start byte at byte 11)"
    assert result.errors == (f"docs/meta/usage.md@{bad_id}: {message}",)
    assert result.failed_count == 1
    assert not (site_dir / f"meta/usage/v/{bad_id}.html").exists()
    assert "The first text." in _read_version_page(site_dir, first_id)
    assert "Fixed." in _read_version_page(site_dir, fixed_id)
    latest = read_site_file(site_dir, "meta/usage.html")
    assert first_id in latest
    assert bad_id not in latest


def test_failed_latest_version_keeps_older_versions_pages_without_root_page(tmp_path: Path, site_dir: Path):
    # The repo's only doc, without a home doc: its latest version fails, so no doc page is a source for Sphinx.
    write_doc(tmp_path, "usage.md", "# Usage\n\nThe first text.\n", title="Usage")
    init_git_repo(tmp_path)
    first_id = shorten_sha(make_commit(tmp_path, "spec: write usage", "2026-11-03T12:00:00+00:00"))
    (tmp_path / "docs/usage.md").write_bytes(b"---\ntitle: \xff\n---\n")
    bad_id = shorten_sha(make_commit(tmp_path, "spec: break usage", "2026-11-04T12:00:00+00:00"))
    result, _ = _build(tmp_path, site_dir)
    assert [error.partition(":")[0] for error in result.errors] == [f"docs/usage.md@{bad_id}"]
    page = read_site_file(site_dir, f"usage/v/{first_id}.html")
    assert "The first text." in page
    assert '<header class="archive-top">\n<span class="site-name">Docs</span>\n' in page
    assert '<link rel="stylesheet" type="text/css" href="../../_static/docspecsite.css' in page
    assert not (site_dir / "index.html").exists()


def test_build_without_doc_page_still_writes_status_board(tmp_path: Path, site_dir: Path):
    # The repo's only doc is at the status board's address: no doc page and no version is a source for Sphinx.
    write_doc(tmp_path, "status.md", "# Mine\n", title="Mine")
    init_git_repo(tmp_path)
    make_commit(tmp_path, "spec: write a doc at the board's address", "2026-11-03T12:00:00+00:00")
    result, messages = _build(tmp_path, site_dir)
    assert [error.partition(":")[0] for error in result.errors] == ["docs/status.md"]
    board = read_site_file(site_dir, "status.html")
    assert "<h1>Status</h1>" in board
    assert "Mine" not in board
    assert (site_dir / "llms.txt").is_file()
    assert result.page_count == 1
    assert messages == []


def test_versions_are_not_in_search_index(git_repo: Path, site_dir: Path):
    _commit_two_usage_versions(git_repo, "# Zebra\n\nQuokka.\n")
    _build(git_repo, site_dir)
    search_index = read_site_file(site_dir, "searchindex.js")
    assert '"meta/usage"' in search_index
    assert "meta/usage/v/" not in search_index
    assert "zebra" not in search_index.lower()
    assert "quokka" not in search_index.lower()


def test_diff_is_shown_on_archive_page(git_repo: Path, site_dir: Path):
    old_id, latest_id = _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _, messages = _build(git_repo, site_dir)
    page = read_site_file(site_dir, f"meta/usage/v/{latest_id}.diff.html")
    assert f"<title>Diff: {_USAGE_TITLE} — index</title>" in page
    assert (
        '<header class="archive-top">\n<a class="site-name" href="../../../index.html">index</a>\n'
        '<a class="latest-link" href="../../usage.html">Latest version of this doc</a>\n</header>'
    ) in page
    assert (
        '<nav class="breadcrumb">\n<a href="../../../index.html">index</a><span class="sep">›</span>\n'
        '<a href="../../index.html">index</a><span class="sep">›</span>\n'
        f'<span class="current">Diff: {_USAGE_TITLE}</span>\n</nav>'
    ) in page
    assert f"<h1>Diff: {_USAGE_TITLE}</h1>" in page
    assert (
        f'<p class="diff-versions">Changes from <a href="{old_id}.html">{_USAGE_OLD_DATE} · {old_id} · '
        f'{_USAGE_OLD_SUBJECT}</a> to <a href="../../usage.html">{_USAGE_LATEST_DATE} · {latest_id} · '
        f"{_USAGE_LATEST_SUBJECT}</a></p>"
    ) in page
    # The diff as the highlighted block of a Sphinx code block, so the full pages' highlighting styles apply.
    assert '<div class="highlight-diff notranslate"><div class="highlight"><pre><span></span>' in page
    assert '<span class="gd">-The old text.</span>' in page
    assert f'<span class="gi">+{_USAGE_LATEST_TEXT}</span>' in page
    assert "old-banner" not in page
    for furo_part in ("sidebar-drawer", "sidebar-search"):
        assert furo_part not in page, furo_part
    assert 'class="contents"' not in page
    assert messages == []
    # Once a newer version is committed, the diff page is that of an older version.
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nThe newest text.\n", title=_USAGE_TITLE)
    make_commit(git_repo, "spec: change usage again", "2026-11-05T12:00:00+00:00")
    _build(git_repo, site_dir)
    page = read_site_file(site_dir, f"meta/usage/v/{latest_id}.diff.html")
    assert f"<title>[OLD] Diff: {_USAGE_TITLE} — index</title>" in page
    assert (
        f'<div class="old-banner">⚠ OLD VERSION — {_USAGE_LATEST_DATE}, {latest_id} — this is NOT the current spec. '
        '<a href="../../usage.html">→ Latest version</a></div>'
    ) in page
    assert f'to <a href="{latest_id}.html">{_USAGE_LATEST_DATE} · {latest_id} · {_USAGE_LATEST_SUBJECT}</a>' in page


def test_archive_page_is_titled_by_first_heading_else_by_front_matter(git_repo: Path, site_dir: Path):
    write_doc(git_repo, "meta/usage.md", "The old text, without a heading.\n", title="Usage")
    old_id = shorten_sha(make_commit(git_repo, "spec: write usage", "2026-11-03T12:00:00+00:00"))
    # The heading's markup is left out of the title's text.
    write_doc(git_repo, "meta/usage.md", "# Using the `tool`\n\nThe new text.\n", title="Usage")
    latest_id = shorten_sha(make_commit(git_repo, "spec: add a heading", "2026-11-04T12:00:00+00:00"))
    _build(git_repo, site_dir)
    assert "<title>[OLD] Usage — index</title>" in _read_version_page(site_dir, old_id)
    assert "<title>Using the tool — index</title>" in _read_version_page(site_dir, latest_id)
    diff_page = read_site_file(site_dir, f"meta/usage/v/{latest_id}.diff.html")
    assert "<title>Diff: Using the tool — index</title>" in diff_page
    assert "<h1>Diff: Using the tool</h1>" in diff_page
    assert "<title>Using the tool - index</title>" in read_site_file(site_dir, "meta/usage.html")


def test_warm_rebuild_parses_no_older_version_with_markdown_it(
    git_repo: Path, site_dir: Path, monkeypatch: pytest.MonkeyPatch
):
    _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n")
    _build(git_repo, site_dir)
    parsed_texts: list[str] = []
    # MarkdownText.tokens is a cached_property: its function, which runs markdown-it, is put back as a plain property
    # that records each text it parses.
    parse = cast(Any, MarkdownText.tokens).func

    def record_parse(self: MarkdownText) -> object:
        parsed_texts.append(self.text)
        return parse(self)

    monkeypatch.setattr(MarkdownText, "tokens", property(record_parse))
    result, _ = _build(git_repo, site_dir)
    assert find_page_count(result, PageCountLabel.FROM_CACHE) > 0
    assert [text for text in parsed_texts if "The old text." in text] == []


def test_new_version_of_linked_doc_reaches_versions_that_link_to_it(git_repo: Path, site_dir: Path):
    write_doc(git_repo, "meta/setup.md", "# Setup\n\nSee [usage](usage.md).\n")
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nThe first text.\n")
    first_id = shorten_sha(make_commit(git_repo, "spec: write setup and usage", "2026-11-03T12:00:00+00:00"))
    write_doc(git_repo, "meta/setup.md", "# Setup\n")
    make_commit(git_repo, "spec: change setup", "2026-11-04T12:00:00+00:00")
    link_html = f'<a class="reference external" href="../../usage/v/{first_id}.html">usage</a>'
    _build(git_repo, site_dir)
    assert f"{link_html}." in read_site_file(site_dir, f"meta/setup/v/{first_id}.html")
    write_doc(git_repo, _USAGE_DOC_PATH, "# Usage\n\nThe second text.\n")
    make_commit(git_repo, "spec: change usage", "2026-11-05T12:00:00+00:00")
    _build(git_repo, site_dir)
    # The link still leads to the version from before the commit, not to the latest page.
    assert f"{link_html}." in read_site_file(site_dir, f"meta/setup/v/{first_id}.html")


def test_changed_setting_reaches_older_versions(git_repo: Path, site_dir: Path):
    config_path = git_repo / "docspecsite.toml"
    config_path.write_text('source_url = "https://github.com/o/r"\n', encoding="utf-8")
    (git_repo / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    old_id, _ = _commit_two_usage_versions(git_repo, "# Usage\n\nSee [compose](../../compose.yaml).\n")
    _build(git_repo, site_dir)
    assert 'href="https://github.com/o/r/blob/' in _read_version_page(site_dir, old_id)
    config_path.write_text('source_url = "https://example.org/o/r"\n', encoding="utf-8")
    _build(git_repo, site_dir)
    page = _read_version_page(site_dir, old_id)
    assert re.search(r'href="https://example\.org/o/r/blob/\w+/compose\.yaml"', page)
    assert "https://github.com/o/r" not in page


def test_unreadable_or_malformed_cache_entry_is_made_again(git_repo: Path, tmp_path: Path):
    _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n\n## Install\n")
    _build(git_repo, tmp_path / "first")
    version_entries = _list_archive_cache_entries(git_repo, "versions")
    diff_entries = _list_archive_cache_entries(git_repo, "diffs")
    href_entries = _list_archive_cache_entries(git_repo, "hrefs")
    assert version_entries
    assert diff_entries
    assert href_entries
    for entry in version_entries:
        entry.write_text('["a body without its Contents"]', encoding="utf-8")
    for entry in [*diff_entries, *href_entries]:
        entry.write_bytes(b"\xff not UTF-8")
    result, _ = _build(git_repo, tmp_path / "second")
    assert find_page_count(result, PageCountLabel.FROM_CACHE) == 0
    assert _read_site_bytes(tmp_path / "second") == _read_site_bytes(tmp_path / "first")


def test_cache_holds_only_utf8_text(git_repo: Path, site_dir: Path):
    _commit_two_usage_versions(git_repo, "# Usage\n\nThe old text.\n\n## Install\n")
    _build(git_repo, site_dir)
    cache_file_paths = [path for path in (git_repo / ".docspecsite-cache").rglob("*") if path.is_file()]
    assert _list_archive_cache_entries(git_repo, "versions")
    assert _list_archive_cache_entries(git_repo, "diffs")
    non_utf8_file_names: list[str] = []
    for path in cache_file_paths:
        try:
            path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            non_utf8_file_names.append(path.name)
    # A pickle of protocol 2 or later starts with the byte 0x80, which no UTF-8 text does.
    assert non_utf8_file_names == []


@dataclass(frozen=True)
class _Sources:
    source_dir: Path
    made_page_paths: frozenset[str]


def test_warning_sphinx_writes_on_several_lines_is_one_warning(tmp_path: Path) -> None:
    sphinx_warnings = SphinxWarnings(_Sources(tmp_path / "source", frozenset()), tmp_path)
    sphinx_warnings.add_init_text("WARNING: first line\n  second line\nWARNING: other\n")
    assert sphinx_warnings.warning_list == [(None, "first line second line"), (None, "other")]


def _read_index_body(site_dir: Path, page: str) -> str:
    """Return the listing of an index page: its HTML after the start of its ``body`` element."""
    return read_site_file(site_dir, page).split('<div class="body">')[1]


def _list_board_entries(page: str) -> list[str]:
    """Return the status board's group headings and entries in order: ``h2 <status>`` … and ``li <href>``."""
    return [
        f"h{level} {text}" if level else f"li {href}"
        for level, text, href in re.findall(r'<h([234])>([^<]*)</h[234]>|<li><a href="([^"]*)"', page)
    ]


def test_status_board_lists_doc_under_each_status(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(
        git_repo, "meta/x.md", "# X\n", status=["implemented", "changed"], milestone="first-release", priority="should"
    )
    result, messages = _build(git_repo, site_dir)
    board = read_site_file(site_dir, "status.html")
    entries = _list_board_entries(_read_index_body(site_dir, "status.html"))
    assert entries[entries.index("h2 changed") :] == [
        "h2 changed",
        "h3 first-release",
        "h4 should",
        "li meta/x.html",
        "h2 implemented",
        "h3 first-release",
        "h4 should",
        "li meta/x.html",
    ]
    assert (
        '<li><a href="meta/x.html">x</a> <span class="status status-implemented">implemented</span> '
        '<span class="status status-changed">changed</span>: Test doc meta/x.md.</li>'
    ) in board
    assert "<h1>Status</h1>" in board
    assert (
        '<nav class="breadcrumb">\n<a href="index.html">index</a><span class="sep">›</span>\n'
        '<span class="current">Status</span>\n</nav>'
    ) in board
    assert 'class="sidebar-tree"' in board
    # The doc's page and the page of its version.
    assert result.page_count == len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT + 2
    assert messages == []


def test_doc_without_status_is_not_on_status_board(git_repo: Path, site_dir: Path) -> None:
    write_scenario_docs(git_repo, components=["core"])
    write_doc(git_repo, "scenarios/drafted.md", "# Drafted\n", status="draft", related=["behavior/import.md"])
    make_commit(git_repo, "add scenario docs", "2026-11-03T12:00:00+00:00")
    _build(git_repo, site_dir)
    board = _read_index_body(site_dir, "status.html")
    assert "scenarios/import.html" not in board
    entries = _list_board_entries(board)
    assert entries[entries.index("h2 draft") :][:4] == [
        "h2 draft",
        "h3 no milestone",
        "h4 none",
        "li scenarios/drafted.html",
    ]
    assert '<li><a href="../scenarios/import.html">import</a>: Test doc scenarios/import.md.</li>' in read_site_file(
        site_dir, "components/core.html"
    )


def test_tag_and_component_pages_list_their_docs(git_repo: Path, site_dir: Path) -> None:
    write_doc(git_repo, "meta/b.md", "# B\n", tags=["rendering"], components=["docs-system", "storage/files"])
    write_doc(git_repo, "meta/a.md", "# A\n", status=None, layer="guides", tags=["rendering"])
    make_commit(git_repo, "tag docs", "2026-11-03T12:00:00+00:00")
    result, messages = _build(git_repo, site_dir)
    tag_page = read_site_file(site_dir, "tags/rendering.html")
    assert "<h1>Tag: rendering</h1>" in tag_page
    assert (
        '<ul>\n<li><a href="../meta/a.html">a</a>: Test doc meta/a.md.</li>\n'
        '<li><a href="../meta/b.html">b</a> <span class="status status-specified">specified</span>: Test doc meta/b.md.'
        "</li>\n</ul>"
    ) in tag_page
    assert (
        '<a href="../index.html">index</a><span class="sep">›</span>\n'
        '<span class="current">Tag: rendering</span>\n</nav>'
    ) in tag_page
    assert '<a href="../status.html">Status</a>' in tag_page
    component_page = read_site_file(site_dir, "components/storage/files.html")
    assert "<h1>Component: storage/files</h1>" in component_page
    assert '<li><a href="../../meta/b.html">b</a>' in component_page
    # The doc pages and the pages of their versions, the tag page, the two component pages.
    assert result.page_count == len(_GIT_REPO_PAGES) + _GIT_REPO_VERSION_PAGE_COUNT + 2 + 2 + 1 + 2
    page = read_site_file(site_dir, "meta/b.html")
    for href in re.findall(r'<a class="(?:component|tag)" href="([^"]+)"', page):
        assert (site_dir / "meta" / href).resolve().is_file(), href
    assert messages == []


def test_index_page_links_are_percent_encoded(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/a b#c.md", "# A\n", tags=["rendering"])
    _build(git_repo, site_dir)
    assert '<li><a href="../meta/a%20b%23c.html">' in read_site_file(site_dir, "tags/rendering.html")
    assert '<li><a href="meta/a%20b%23c.html">' in read_site_file(site_dir, "status.html")
    assert (site_dir / "meta/a b#c.html").is_file()


def test_index_page_title_shows_its_text_as_written(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n", components=["a<b>"])
    _build(git_repo, site_dir)
    page = read_site_file(site_dir, "components/a<b>.html")
    assert "<h1>Component: a&lt;b&gt;</h1>" in page
    assert re.search(r"<title>Component: a&lt;b&gt; - ", page)


def test_llms_txt_is_internal_renderers(git_repo: Path, tmp_path: Path) -> None:
    write_scenario_docs(git_repo)
    write_doc(git_repo, "meta/[x] é.md", "# X\n", title="A [b]", status=["implemented", "changed"])
    make_commit(git_repo, "add docs", "2026-11-03T12:00:00+00:00")
    _build(git_repo, tmp_path / "sphinx")
    build_and_record(git_repo, tmp_path / "internal", renderer=SiteRendererName.INTERNAL)
    llms = read_site_file(tmp_path / "sphinx", "llms.txt")
    assert llms == read_site_file(tmp_path / "internal", "llms.txt")
    assert "(components: none; source: docs/scenarios/import.md)" in llms


def test_index_pages_are_not_in_search_index(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "meta/x.md", "# X\n", tags=["rendering"], components=["core"])
    _build(git_repo, site_dir)
    search_index = read_site_file(site_dir, "searchindex.js")
    assert '"meta/x"' in search_index
    for pagename in ("status", "tags/rendering", "components/core"):
        assert f'"{pagename}"' not in search_index, pagename


def test_doc_at_status_board_url_fails_and_board_is_kept(git_repo: Path, site_dir: Path) -> None:
    _commit_doc(git_repo, "status.md", "# Mine\n")
    result, _ = _build(git_repo, site_dir)
    assert [error.partition(":")[0] for error in result.errors] == ["docs/status.md"]
    board = read_site_file(site_dir, "status.html")
    assert "<h1>Status</h1>" in board
    assert "Mine" not in board


# --- the code reference ---


def _commit_example(root: Path, role_line: str = "", widgets: str | None = None) -> str:
    """Write the example package's ``ui`` module with a line of roles, commit the tree, and return the commit."""
    write_example_ui(root, role_line, widgets)
    write_doc(root, "reference/code/index.md", "# Code\n", components=["core"])
    if not (root / ".git").exists():
        init_git_repo(root)
    return make_commit(root, "write the example", "2026-11-05T12:00:00+00:00")


def _extract_role_links(page: str) -> list[tuple[str, str]]:
    """Return the address and the text of each link a role or a name became on a code page, in order."""
    return [(match["href"], re.sub(r"<[^>]+>", "", match["text"])) for match in _ROLE_LINK.finditer(page)]


def _read_ui_docstring(site_dir: Path) -> str:
    """Return the HTML of the ``example.ui`` page's module docstring: what comes before its first member."""
    page = read_site_file(site_dir, _UI_PAGE_PATH)
    return page.split("<h1>example.ui", 1)[1].split("</article>", 1)[0]


def test_code_pages_show_code_reference(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree)
    result, messages = _build(example_tree, site_dir)
    assert result.failed_count == 0
    assert messages == []
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    for element in ("SiteBuilder", "SiteBuilder.__init__", "SiteBuilder.attempt", "SiteBuilder.size", "Report", "run"):
        assert f'id="example.build.{element}"' in page, element
    for element in ("SiteBuilder._flush", "Report.__init__", "_Options", "_Base", "BuildError.add_note"):
        assert f'id="example.build.{element}"' not in page, element
    assert (site_dir / "reference/code/example/index.html").is_file()
    assert (site_dir / "genindex.html").is_file()
    assert not (site_dir / "py-modindex.html").exists()
    assert not (site_dir / "objects.inv").exists()
    entry = read_site_file(site_dir, "reference/code/index.html")
    assert "<h1>Code" in entry
    assert 'href="example/index.html"' in entry


def test_code_pages_without_entry_page_are_drawn_without_warning(example_tree: Path, site_dir: Path):
    write_example_ui(example_tree, "", None)
    init_git_repo(example_tree)
    make_commit(example_tree, "write the example without an entry page", "2026-11-05T12:00:00+00:00")
    result, messages = _build(example_tree, site_dir)
    assert result.failed_count == 0
    assert (site_dir / _BUILD_PAGE_PATH).is_file()
    assert not (site_dir / "reference/code/index.html").exists()
    assert messages == []


def _extract_entry(page: str, dotted_path: str) -> str:
    """Return the HTML of an entry of a code page: from its anchor to the end of its description."""
    return page.split(f'id="{dotted_path}"', 1)[1].split("</dd></dl>", 1)[0]


def test_inherited_members_are_entries_of_inheriting_class(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert messages == []
    fast_builder = page.split('id="example.build.FastBuilder"', 1)[1].split('id="example.build.Report"', 1)[0]
    assert ("#example.build.SiteBuilder", "SiteBuilder") in _extract_role_links(fast_builder.split("</p>", 1)[0])
    assert re.findall(r'id="(example\.build\.FastBuilder\.\w+)"', fast_builder) == [
        "example.build.FastBuilder.__init__",
        "example.build.FastBuilder.theme",
        "example.build.FastBuilder.attempt",
        "example.build.FastBuilder.size",
    ]
    for member in ("__init__", "attempt"):
        entry = _extract_entry(page, f"example.build.FastBuilder.{member}")
        assert "Inherited from " in entry
        assert _extract_role_links(entry.split("Inherited from ", 1)[1]) == [
            (f"#example.build.SiteBuilder.{member}", f"example.build.SiteBuilder.{member}")
        ]
    for member in ("__init__", "flush"):
        entry = _extract_entry(page, f"example.build.QuietBuilder.{member}")
        note = entry.split("Inherited from ", 1)[1]
        assert note.startswith(
            f'<code class="xref py py-class docutils literal notranslate"><span class="pre">'
            f"example.build._Base.{member}</span></code>"
        )
        assert _CODE_GONE_MARKER_HTML not in note
    build_error = page.split('id="example.build.BuildError"', 1)[1]
    assert "add_note" not in build_error
    site_builder = page.split('id="example.build.SiteBuilder"', 1)[1].split('id="example.build.FastBuilder"', 1)[0]
    assert site_builder.index('id="example.build.SiteBuilder.__init__"') < site_builder.index(
        'id="example.build.SiteBuilder.theme"'
    )
    assert "Inherited from" not in site_builder


def test_without_inherited_members_none_is_listed(example_tree: Path, site_dir: Path) -> None:
    set_inherited_members(example_tree, "none")
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert messages == []
    assert 'id="example.build.FastBuilder.' not in page
    assert 'id="example.build.QuietBuilder.' not in page
    assert "Inherited from" not in page


def test_member_inherited_over_two_levels_names_class_that_defines_it(example_tree: Path, site_dir: Path):
    add_turbo_builder(example_tree)
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    entry = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.TurboBuilder.attempt")
    assert _extract_role_links(entry.split("Inherited from ", 1)[1]) == [
        ("#example.build.SiteBuilder.attempt", "example.build.SiteBuilder.attempt")
    ]
    assert messages == []


def test_member_of_project_class_behind_another_packages_class_is_not_listed(
    example_tree: Path, site_dir: Path, tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
):
    plugins_dir = tmp_path_factory.mktemp("plugins")
    add_plugin_builder(example_tree, plugins_dir)
    # Installed, so that autoapi's astroid finds Plugin and, through it, the members of SiteBuilder.
    monkeypatch.syspath_prepend(plugins_dir)
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert 'id="example.build.PluginBuilder"' in page
    assert 'id="example.build.PluginBuilder.' not in page
    assert messages == []


def test_names_in_signatures_link_when_shown(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    attempt = page.split('id="example.build.SiteBuilder.attempt"', 1)[1].split("</dt>", 1)[0]
    assert re.search(r'<a class="reference internal" href="#example.build.Report"[^>]*>(<span[^>]*>)*Report<', attempt)
    run = page.split('id="example.build.run"', 1)[1].split("</dt>", 1)[0]
    assert "_Options" in run
    assert "pathlib.Path" in run
    assert 'class="reference internal' not in run
    assert _CODE_GONE_MARKER_HTML not in run
    assert messages == []


@pytest.mark.parametrize(
    ("role", "text", "href"),
    [
        (":class:`.SiteBuilder`", "SiteBuilder", "../build/index.html#example.build.SiteBuilder"),
        (
            ":class:`example.build.SiteBuilder`",
            "example.build.SiteBuilder",
            "../build/index.html#example.build.SiteBuilder",
        ),
        (
            ":meth:`.SiteBuilder.attempt`",
            "SiteBuilder.attempt()",
            "../build/index.html#example.build.SiteBuilder.attempt",
        ),
        (":func:`example.build.run`", "example.build.run()", "../build/index.html#example.build.run"),
        (":class:`~example.build.SiteBuilder`", "SiteBuilder", "../build/index.html#example.build.SiteBuilder"),
        (
            ":meth:`~example.build.SiteBuilder.attempt`",
            "attempt()",
            "../build/index.html#example.build.SiteBuilder.attempt",
        ),
        (
            ":class:`the builder <example.build.SiteBuilder>`",
            "the builder",
            "../build/index.html#example.build.SiteBuilder",
        ),
        (
            ":meth:`example.build.Report.__init__`",
            "example.build.Report.__init__()",
            "../build/index.html#example.build.Report",
        ),
        (
            ":meth:`example.build.FastBuilder.__init__`",
            "example.build.FastBuilder.__init__()",
            "../build/index.html#example.build.FastBuilder.__init__",
        ),
        (
            ":meth:`example.build.QuietBuilder.__init__`",
            "example.build.QuietBuilder.__init__()",
            "../build/index.html#example.build.QuietBuilder.__init__",
        ),
        (
            ":meth:`example.build.FastBuilder.attempt`",
            "example.build.FastBuilder.attempt()",
            "../build/index.html#example.build.FastBuilder.attempt",
        ),
        (
            ":meth:`example.build.SiteBuilder.attempt()`",
            "example.build.SiteBuilder.attempt()",
            "../build/index.html#example.build.SiteBuilder.attempt",
        ),
        (
            ":meth:`example.build.SiteBuilder.__init__`",
            "example.build.SiteBuilder.__init__()",
            "../build/index.html#example.build.SiteBuilder.__init__",
        ),
        (":mod:`.build`", "build", "../build/index.html#module-example.build"),
    ],
)
def test_role_in_docstring_leads_to_its_element(
    example_tree: Path, site_dir: Path, role: str, text: str, href: str
) -> None:
    _commit_example(example_tree, role)
    _, messages = _build(example_tree, site_dir)
    assert _extract_role_links(_read_ui_docstring(site_dir)) == [(href, text)]
    assert messages == []


@pytest.mark.parametrize(
    ("role", "text"),
    [
        (":class:`pathlib.Path`", "pathlib.Path"),
        (":exc:`ValueError`", "ValueError"),
        (":meth:`~pathlib.Path.exists`", "exists()"),
    ],
)
def test_another_packages_name_or_builtin_in_role_is_plain_text(
    example_tree: Path, site_dir: Path, role: str, text: str
) -> None:
    _commit_example(example_tree, role)
    _, messages = _build(example_tree, site_dir)
    docstring = _read_ui_docstring(site_dir)
    assert _extract_role_links(docstring) == []
    assert text in docstring
    assert _CODE_GONE_MARKER_HTML not in docstring
    assert messages == []


@pytest.mark.parametrize(
    ("role", "text"),
    [
        (":class:`SiteBuilder`", "SiteBuilder"),
        (":func:`.SiteBuilder`", "SiteBuilder()"),
        (":meth:`example.build.SiteBuilder._flush`", "example.build.SiteBuilder._flush()"),
        (":meth:`example.build.BuildError.add_note`", "example.build.BuildError.add_note()"),
        (":class:`~example.build.Gone`", "Gone"),
        (":class:`the old builder <example.build.Gone>`", "the old builder"),
        (":meth:`.gone`", "gone()"),
        (":mod:`build`", "build"),
    ],
)
def test_role_that_is_not_found_shows_marker_and_warns_at_its_line(
    example_tree: Path, site_dir: Path, role: str, text: str
):
    _commit_example(example_tree, role)
    _, messages = _build(example_tree, site_dir)
    docstring = _read_ui_docstring(site_dir)
    assert _extract_role_links(docstring) == []
    # Sphinx writes each word of a literal in an element of its own.
    words_html = " ".join(f'<span class="pre">{word}</span>' for word in text.split(" "))
    assert f'<code class="docutils literal notranslate">{words_html}</code>{_CODE_GONE_MARKER_HTML}' in docstring
    content = role.split("`")[1]
    assert messages == [
        f"src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: unknown code element in the docstring of example.ui: {content}"
    ]


@pytest.mark.parametrize(
    ("role", "text", "href"),
    [
        (":meth:`.attempt`", "attempt()", "../build/index.html#example.build.SiteBuilder.attempt"),
        (
            ":meth:`example.build.FastBuilder.__init__`",
            "example.build.FastBuilder.__init__()",
            "../build/index.html#example.build.FastBuilder",
        ),
    ],
)
def test_without_inherited_members_role_finds_member_where_it_is_defined(
    example_tree: Path, site_dir: Path, role: str, text: str, href: str
) -> None:
    set_inherited_members(example_tree, "none")
    _commit_example(example_tree, role)
    _, messages = _build(example_tree, site_dir)
    assert _extract_role_links(_read_ui_docstring(site_dir)) == [(href, text)]
    assert messages == []


def test_without_inherited_members_one_at_inheriting_class_is_not_found(example_tree: Path, site_dir: Path) -> None:
    set_inherited_members(example_tree, "none")
    _commit_example(example_tree, ":meth:`example.build.FastBuilder.attempt`")
    _, messages = _build(example_tree, site_dir)
    assert _CODE_GONE_MARKER_HTML in _read_ui_docstring(site_dir)
    assert messages == [
        (
            f"src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: unknown code element in the docstring of example.ui: "
            "example.build.FastBuilder.attempt"
        )
    ]


def test_inherited_member_is_among_several_matches(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree, ":meth:`.attempt`")
    _, messages = _build(example_tree, site_dir)
    links = _extract_role_links(_read_ui_docstring(site_dir))
    assert [text for _, text in links] == ["attempt()"]
    assert links[0][0] in {
        "../build/index.html#example.build.SiteBuilder.attempt",
        "../build/index.html#example.build.FastBuilder.attempt",
    }
    assert messages == [
        (
            f'src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: more than one code element for ".attempt": '
            '"example.build.FastBuilder.attempt", "example.build.SiteBuilder.attempt"'
        )
    ]


@pytest.mark.parametrize(
    "link", ["[the builder](code:example.build.SiteBuilder)", "[gone](code:example.build.Gone)", "[see](code:)"]
)
def test_code_link_in_docstring_is_shown_as_written(example_tree: Path, site_dir: Path, link: str) -> None:
    _commit_example(example_tree, link)
    _, messages = _build(example_tree, site_dir)
    docstring = _read_ui_docstring(site_dir)
    assert f"<p>{link}</p>" in docstring
    assert _CODE_GONE_MARKER_HTML not in docstring
    assert messages == []


def test_constructor_role_with_several_matching_classes_leads_to_one(example_tree: Path, site_dir: Path) -> None:
    _commit_example(
        example_tree, ":meth:`.Report.__init__`", '"""Widgets."""\n\n\nclass Report:\n    """Another report."""\n'
    )
    _, messages = _build(example_tree, site_dir)
    links = _extract_role_links(_read_ui_docstring(site_dir))
    assert [href for href, _ in links] in (
        ["../build/index.html#example.build.Report"],
        ["../widgets/index.html#example.widgets.Report"],
    )
    assert messages == [
        (
            f'src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: more than one code element for ".Report.__init__": '
            '"example.build.Report", "example.widgets.Report"'
        )
    ]


def test_several_matching_elements_warn_at_role_line(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree, ":class:`.SiteBuilder`", EXAMPLE_WIDGETS_SITE_BUILDER)
    _, messages = _build(example_tree, site_dir)
    links = _extract_role_links(_read_ui_docstring(site_dir))
    assert len(links) == 1
    assert links[0][0] in {
        "../build/index.html#example.build.SiteBuilder",
        "../widgets/index.html#example.widgets.SiteBuilder",
    }
    assert messages == [
        (
            f'src/example/ui.py:{EXAMPLE_ROLE_LINE_NUMBER}: more than one code element for ".SiteBuilder": '
            '"example.build.SiteBuilder", "example.widgets.SiteBuilder"'
        )
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("See [gone](gone.md).", "'myst' cross-reference target not found: 'gone.md' [myst.xref_missing]"),
        (
            "See [a][a].\n\n    [a]: https://example.org/a\n    [a]: https://example.org/b",
            "Duplicate reference definition: A [myst.duplicate_def]",
        ),
    ],
)
def test_warning_about_docstring_names_code_file_and_line(
    example_tree: Path, site_dir: Path, text: str, message: str
) -> None:
    edit_text(
        example_tree / "src/example/build.py",
        lambda source: source.replace('"""A report."""', f'"""A report.\n\n    {text}\n    """'),
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    line_number = next(
        number
        for number, source_line in enumerate((example_tree / "src/example/build.py").read_text().split("\n"), 1)
        if '"""A report.' in source_line
    )
    assert [m for m in messages if m.startswith("src/example/build.py:")] == [
        f"src/example/build.py:{line_number}: {message}"
    ]
    assert not [m for m in messages if "index.rst" in m or "/code/" in m]


def test_google_sections_are_read_except_in_attribute_docstrings(example_tree: Path, site_dir: Path) -> None:
    edit_text(
        example_tree / "src/example/build.py",
        lambda text: text.replace(
            '"""Run a build."""', '"""Run a build.\n\n    Args:\n        path: Where to build.\n    """'
        ).replace('"""The theme of the builder."""', '"""Where: the theme of the builder."""'),
    )
    _commit_example(example_tree)
    _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    run = page.split('id="example.build.run"', 1)[1].split("</dl>", 1)[0]
    assert "Parameters" in run
    assert "Where to build." in run
    theme = page.split('id="example.build.SiteBuilder.theme"', 1)[1].split("</dl>", 1)[0]
    assert "Where: the theme of the builder." in theme


def _strip_tags(html: str) -> str:
    """Return the text of some HTML, with its tags removed and its whitespace runs made single spaces."""
    return " ".join(unescape(re.sub(r"<[^>]+>", "", html)).split())


def test_markdown_in_docstring_is_shown_as_on_doc_page(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree,
        '"""Build the site into `out`.\n\n'
        "The steps, as in [the guide](https://example.org/guide):\n"
        "- read the docs\n"
        "- write the pages\n\n"
        "```python\n"
        'run(Path("site"))\n'
        "```",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    assert '<code class="docutils literal notranslate"><span class="pre">out</span></code>' in run_html
    assert "`" not in _strip_tags(run_html)
    assert '<a class="reference external" href="https://example.org/guide">the guide</a>' in run_html
    assert re.search(r"<ul[^>]*>\s*<li><p>read the docs</p></li>\s*<li><p>write the pages</p></li>\s*</ul>", run_html)
    assert re.search(r'<div class="highlight-python[^"]*"><div class="highlight"><pre>.*run', run_html, re.DOTALL)
    assert "```" not in run_html
    assert messages == []


def test_heading_in_docstring_is_rubric_of_entry(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(example_tree, '"""Build the site.\n\n# Usage\n\nCall it once.')
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    run_html = _extract_entry(page, "example.build.run")
    assert re.search(r'<p class="rubric">Usage</p>\s*<p>Call it once.</p>', run_html)
    assert "<section" not in run_html
    assert 'id="usage"' not in page
    assert messages == []


def test_reference_link_is_read_across_docstrings_sections(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree,
        '"""Build the site as [the guide] says.\n\n'
        "Note:\n    Read [the guide] first.\n\n"
        "Args:\n    path: Where to build, see [the guide].\n\n"
        "[the guide]: https://example.org/guide",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    assert run_html.count('<a class="reference external" href="https://example.org/guide">the guide</a>') == 3
    assert "[the guide]" not in run_html
    assert messages == []


def test_args_and_returns_sections_are_lists_for_signatures_parameters(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree,
        '"""Build the site.\n\n'
        "Args:\n"
        "    out: Where the site is written, such as `site/`.\n"
        "    force: Build every page again.\n\n"
        "Returns:\n"
        "    The number of pages written: one per doc.",
        signature="run(out: pathlib.Path, force: bool = False) -> int",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    signature, _, description = run_html.partition("</dt>")
    assert "example.build.run(out: pathlib.Path, force: bool = False) → int" in _strip_tags(signature)
    parameters = description.split("Parameters", 1)[1].split("Returns", 1)[0]
    assert (
        _strip_tags(parameters) == ": out – Where the site is written, such as site/. force – Build every page again."
    )
    assert '<code class="docutils literal notranslate"><span class="pre">site/</span></code>' in parameters
    returns = description.split("Returns", 1)[1]
    assert _strip_tags(returns) == ": The number of pages written: one per doc."
    assert "Args:" not in run_html
    assert "Returns:" not in run_html
    assert messages == []


def test_args_entry_that_names_no_parameter_is_listed_as_written(example_tree: Path, site_dir: Path):
    write_run_docstring(
        example_tree,
        '"""Build the site.\n\nArgs:\n    out: Where the site is written.\n    verbose: Print every page.',
        signature="run(out: pathlib.Path) -> int",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    parameters = run_html.partition("</dt>")[2].split("Parameters", 1)[1]
    assert _strip_tags(parameters) == ": out – Where the site is written. verbose – Print every page."
    assert messages == []


def test_parameter_without_entry_is_only_in_signature(example_tree: Path, site_dir: Path):
    write_run_docstring(
        example_tree,
        '"""Build the site.\n\nArgs:\n    out: Where the site is written.',
        signature="run(out: pathlib.Path, force: bool = False) -> int",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    signature, _, description = run_html.partition("</dt>")
    assert "force: bool = False" in _strip_tags(signature)
    assert _strip_tags(description.split("Parameters", 1)[1]) == ": out – Where the site is written."
    assert messages == []


def test_singular_section_name_is_read_as_section(example_tree: Path, site_dir: Path):
    write_run_docstring(
        example_tree, '"""Build the site.\n\nReturn:\n    The number of pages written.', signature="run() -> int"
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    assert _strip_tags(run_html.partition("</dt>")[2]) == "Build the site. Returns: The number of pages written."
    assert messages == []


def test_every_supported_section_is_field_list_of_entry(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree,
        '"""Build the site.\n\n'
        "Keyword Args:\n    force: Build every page again.\n\n"
        "Receives:\n    path: A page to write.\n\n"
        "Yields:\n    Each page written.\n\n"
        "Raises:\n    ValueError: When `out` is a file.\n\n"
        "Warns:\n    UserWarning: When a page is empty.",
        signature="run(*, force: bool = False)",
    )
    edit_text(
        example_tree / "src/example/build.py",
        lambda text: text.replace(
            '"""A report."""', '"""A report.\n\n    Attributes:\n        pages: The pages.\n    """'
        ).replace(
            '"""Building the site."""',
            '"""Building the site.\n\nAttributes:\n    BuildResult: What a build gives.\n'
            '    Theme: The default theme.\n"""',
        ),
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    report_text = _strip_tags(_extract_entry(page, "example.build.Report"))
    assert "Variables: pages – The pages." in report_text
    module_html = page.split("</h1>", 1)[1].split("<section", 1)[0]
    assert _strip_tags(module_html) == (
        "Building the site. Variables: BuildResult – What a build gives. Theme – The default theme."
    )
    assert "ivar" not in module_html
    run_text = _strip_tags(_extract_entry(page, "example.build.run"))
    assert "Parameters: force – Build every page again. path – A page to write." in run_text
    assert "Yields: Each page written." in run_text
    assert "Raises: ValueError – When out is a file." in run_text
    assert "Warns: UserWarning – When a page is empty." in run_text
    assert messages == []


@pytest.mark.parametrize("section", ["Note", "Example", "See Also", "Warning"])
def test_section_that_is_not_supported_is_definition_list_item(
    example_tree: Path, site_dir: Path, section: str
) -> None:
    write_run_docstring(example_tree, f'"""Build the site.\n\n{section}:\n    Slow on a repo with a `long` history.')
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    definition_lists = re.findall(r'<dl class="simple">(.*?)</dl>', run_html, re.DOTALL)
    assert len(definition_lists) == 1
    [(term_html, body_html)] = re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", definition_lists[0], re.DOTALL)
    assert (_strip_tags(term_html), _strip_tags(body_html)) == (section, "Slow on a repo with a long history.")
    assert '<code class="docutils literal notranslate"><span class="pre">long</span></code>' in body_html
    assert "admonition" not in run_html
    assert "rubric" not in run_html
    assert messages == []


def test_section_that_is_not_supported_keeps_its_place(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree,
        '"""Build the site.\n\nNote:\n    Slow.\n\nThe pages go to `out`.\n\nArgs:\n    path: Where to build.\n\n'
        "Example:\n    Once.",
    )
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    run_html = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.run")
    run_text = _strip_tags(run_html.partition("</dt>")[2])
    assert run_text.index("Build the site.") < run_text.index("NoteSlow.") < run_text.index("The pages go to out.")
    assert run_text.index("The pages go to out.") < run_text.index("Parameters: path – Where to build.")
    assert run_text.index("Parameters: path – Where to build.") < run_text.index("ExampleOnce.")
    assert "docspecsite" not in run_text
    assert messages == []


@pytest.mark.parametrize(
    "parts", [pytest.param(None, id="whole site"), pytest.param(frozenset({Part.CODE}), id="code only")]
)
def test_docs_line_that_does_not_lead_to_doc_is_its_path_as_text(
    example_tree: Path, site_dir: Path, parts: frozenset[Part] | None
):
    write_doc(example_tree, "architecture/build.md", "# Build\n\n## Steps\n\nText.\n")
    edit_text(
        example_tree / "src/example/build.py",
        lambda text: text.replace(
            '"""The builder."""',
            '"""The builder.\n\n    Docs: architecture/gone.md\n    Docs: architecture/build.md#stages\n    """',
        ),
    )
    _commit_example(example_tree)
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always", DocspecsiteWarning)
        run_build(example_tree, "main", site_dir, renderer=SiteRendererName.SPHINX, parts=parts)
    entry = _extract_entry(read_site_file(site_dir, _BUILD_PAGE_PATH), "example.build.SiteBuilder")
    found_docs_links = re.search(r'<div class="docs-links[^"]*">(.*?)</div>', entry, re.DOTALL)
    assert found_docs_links
    docs_links = found_docs_links.group(1)
    assert _strip_tags(docs_links) == "Docs architecture/gone.md architecture/build.md"
    assert "<a" not in docs_links
    assert [str(w.message) for w in recorded] == []


def test_napoleon_knows_sections_code_reference_sorts() -> None:
    # Every section napoleon reads is supported, taken out of its conversion, or a singular form it reads as the
    # plural; a section a napoleon update adds would reach a page as a directive.
    known_sections = set(GoogleDocstring([], NapoleonConfig())._sections)
    supported_sections = {
        "args",
        "arguments",
        "parameters",
        "keyword args",
        "keyword arguments",
        "other parameters",
        "receives",
        "returns",
        "yields",
        "raises",
        "warns",
        "attributes",
    }
    singular_sections = {"return", "raise", "yield", "warn", "receive"}
    unsupported_sections = {name.lower() for name in MarkdownDocstring.UNSUPPORTED_SECTIONS}
    assert known_sections == supported_sections | singular_sections | unsupported_sections
    assert not supported_sections & unsupported_sections


def test_module_summary_shows_first_docstring_line_as_markdown(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(
        example_tree, '"""Docs: behavior/build.md\nBuild the site into `out`.\n\nArgs:\n    path: Where to build.'
    )
    write_doc(example_tree, "behavior/build.md", "# Building\n", title="Building", code=["example.build"])
    edit_text(example_tree / "src/example/build.py", lambda text: text.replace('"""A report."""', '"""- A report."""'))
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    summary_rows = page.split('<table class="autosummary', 1)[1].split("</tr>")
    run_row = next(row for row in summary_rows if "example.build.run" in row)
    assert _strip_tags(run_row).endswith("Build the site into out.")
    assert '<code class="docutils literal notranslate"><span class="pre">out</span></code>' in run_row
    assert "docspecsite" not in _strip_tags(run_row)
    report_row = next(row for row in summary_rows if "example.build.Report" in row)
    assert _strip_tags(report_row).endswith("Report A report.")
    assert messages == []


def test_summary_line_warns_only_at_its_docstring(example_tree: Path, site_dir: Path) -> None:
    write_run_docstring(example_tree, '"""Build the :class:`Nothing` and [the guide](gone.md).')
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    source_lines = (example_tree / "src/example/build.py").read_text(encoding="utf-8").split("\n")
    line_number = next(number for number, line in enumerate(source_lines, 1) if '"""Build the :class:' in line)
    assert sorted(messages) == [
        f"src/example/build.py:{line_number}: 'myst' cross-reference target not found: 'gone.md' [myst.xref_missing]",
        f"src/example/build.py:{line_number}: unknown code element in the docstring of example.build.run: Nothing",
    ]
    summary = read_site_file(site_dir, _BUILD_PAGE_PATH).split('<table class="autosummary', 1)[1]
    run_row = next(row for row in summary.split("</tr>") if "example.build.run" in row)
    assert _CODE_GONE_MARKER_HTML in run_row
    assert _strip_tags(run_row).endswith("Build the Nothingno longer exists and the guide.")


def _write_example_docs(root: Path) -> None:
    edit_text(
        root / "src/example/build.py",
        lambda text: text.replace(
            '"""Building the site."""', '"""Building the site.\n\nDocs: behavior/build.md\n"""'
        ).replace('"""The builder."""', '"""The builder.\n\n    Docs: architecture/build.md#steps\n    """'),
    )
    write_doc(
        root,
        "architecture/build.md",
        "# Build\n\n## Steps\n\nSee [the builder](code:example.build.SiteBuilder), "
        "[attempt](code:example.build.FastBuilder.attempt) and [paths](code:pathlib.Path).\n",
        title="Build",
        code=["example.build.SiteBuilder"],
    )
    write_doc(root, "behavior/build.md", "# Building\n", title="Building", code=["example.build"])
    write_doc(root, "architecture/ui.md", "# UI\n", code=["example.ui"])


def test_docs_lines_described_in_and_code_links(example_tree: Path, site_dir: Path) -> None:
    _write_example_docs(example_tree)
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert '<a class="reference external" href="../../../../behavior/build.html">Building</a>' in page
    assert '<a class="reference external" href="../../../../architecture/build.html#steps">Build</a>' in page
    described_in = extract_aside(page, "described-in")
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', described_in) == [
        ("../../../../architecture/build.html", "Build"),
        ("../../../../behavior/build.html", "Building"),
    ]
    doc = read_site_file(site_dir, "architecture/build.html")
    assert re.search(
        r'<a class="reference internal" href="../reference/code/example/build/index.html'
        r'#example.build.SiteBuilder"[^>]*>(?:<span[^>]*>)?the builder',
        doc,
    )
    assert re.search(
        r'<a class="reference internal" href="../reference/code/example/build/index.html'
        r'#example.build.FastBuilder.attempt"[^>]*>(?:<span[^>]*>)?attempt',
        doc,
    )
    assert f"paths{_CODE_GONE_MARKER_HTML}" in doc
    assert sorted(m.partition("@")[2].partition(": ")[2] for m in messages if "code:" in m) == [
        "unknown code element: code:pathlib.Path",
    ]
    assert all(m.startswith("docs/architecture/build.md@") for m in messages if "code:" in m)


def test_without_inherited_members_code_link_to_one_at_inheriting_class_is_not_found(
    example_tree: Path, site_dir: Path
) -> None:
    set_inherited_members(example_tree, "none")
    _write_example_docs(example_tree)
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    assert f"attempt{_CODE_GONE_MARKER_HTML}" in read_site_file(site_dir, "architecture/build.html")
    assert any(m.endswith("unknown code element: code:example.build.FastBuilder.attempt") for m in messages)


def test_unchecked_code_links_give_no_warning_and_keep_marker(example_tree: Path, site_dir: Path):
    set_inherited_members(example_tree, "none")
    edit_text(
        example_tree / ProjectConfig.CONFIG_FILE,
        lambda text: text + '\n[layers.architecture]\ncode_links = "unchecked"\n',
    )
    _write_example_docs(example_tree)
    _commit_example(example_tree)
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, "architecture/build.html")
    # One link names code autoapi leaves out, the other code the project does not have: neither warns.
    assert f"attempt{_CODE_GONE_MARKER_HTML}" in page
    assert f"paths{_CODE_GONE_MARKER_HTML}" in page
    assert [message for message in messages if "unknown code element" in message] == []


def test_code_link_in_old_version_leads_to_latest_code(example_tree: Path, site_dir: Path):
    old_id = _commit_two_build_versions(example_tree, "# Build\n\nSee [the builder](code:example.build.SiteBuilder).\n")
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, f"architecture/build/v/{old_id}.html")
    assert re.search(
        r'<a class="reference internal" href="../../../reference/code/example/build/index.html'
        r'#example.build.SiteBuilder"[^>]*>(?:<span[^>]*>)?the builder',
        page,
    )
    assert '<span class="marker code-current">current code — may differ from this version</span>' in page
    assert messages == []


def test_old_versions_code_link_to_element_that_no_longer_exists_gives_no_warning(example_tree: Path, site_dir: Path):
    old_id = _commit_two_build_versions(example_tree, "# Build\n\nSee [gone](code:example.build.Gone).\n")
    _, messages = _build(example_tree, site_dir)
    page = read_site_file(site_dir, f"architecture/build/v/{old_id}.html")
    assert f"gone{_CODE_GONE_MARKER_HTML}" in page
    assert messages == []


def test_changed_code_reaches_older_versions(example_tree: Path, site_dir: Path):
    old_id = _commit_two_build_versions(example_tree, "# Build\n\nSee [the builder](code:example.build.SiteBuilder).\n")
    _build(example_tree, site_dir)
    assert f"the builder{_CODE_GONE_MARKER_HTML}" not in read_site_file(site_dir, f"architecture/build/v/{old_id}.html")
    edit_text(example_tree / "src/example/build.py", lambda text: text.replace("class SiteBuilder:", "class Builder:"))
    make_commit(example_tree, "remove SiteBuilder", "2026-11-08T12:00:00+00:00")
    _build(example_tree, site_dir)
    assert f"the builder{_CODE_GONE_MARKER_HTML}" in read_site_file(site_dir, f"architecture/build/v/{old_id}.html")


def test_cache_changes_no_page(example_tree: Path, tmp_path: Path):
    _commit_example(example_tree)
    # One text with a code link at two folder depths: Sphinx draws the link relative to each page. Its raw Mermaid
    # element is no diagram for the renderer, which looks for a fenced block: from the cache too, the build neither
    # loads the bundle nor warns that it is missing.
    code_link_bytes = write_doc(
        example_tree,
        "architecture/build.md",
        f"# Build\n\nSee [the builder](code:example.build.SiteBuilder).\n\n{_MERMAID_DIAGRAM_HTML}\n",
    ).read_bytes()
    (example_tree / "docs/architecture/deep").mkdir()
    (example_tree / "docs/architecture/deep/build.md").write_bytes(code_link_bytes)
    make_commit(example_tree, "spec: write build twice", "2026-11-06T12:00:00+00:00")
    # One text without a link at two folder depths gets an entry for each.
    later_bytes = write_doc(example_tree, "architecture/build.md", "# Build\n\n## Steps\n").read_bytes()
    (example_tree / "docs/architecture/deep/build.md").write_bytes(later_bytes)
    make_commit(example_tree, "spec: change build twice", "2026-11-07T12:00:00+00:00")
    cold_result, cold_messages = _build(example_tree, tmp_path / "cold")
    warm_result, warm_messages = _build(example_tree, tmp_path / "warm")
    cold_site = _read_site_bytes(tmp_path / "cold")
    assert "searchindex.js" in cold_site
    assert _read_site_bytes(tmp_path / "warm") == cold_site
    assert warm_messages == cold_messages
    # The archive pages: two versions and a diff of each build doc, and the latest version of the six other docs.
    archive_page_count = 2 * 3 + 6
    assert find_page_count(cold_result, PageCountLabel.FROM_CACHE) == 0
    assert find_page_count(warm_result, PageCountLabel.FROM_CACHE) == archive_page_count
    assert warm_result.page_count == cold_result.page_count
    # An entry per version page: two of each build doc, one of each other doc.
    assert len(_list_archive_cache_entries(example_tree, "versions")) == 2 * 2 + 6


def test_code_pages_show_their_chrome_and_source_links(example_tree: Path, site_dir: Path):
    edit_text(example_tree / "docspecsite.toml", lambda text: text + '\n[code_components]\nexample = ["core"]\n')
    head_sha = _commit_example(example_tree)
    _build(example_tree, site_dir)
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    breadcrumb = page.split('<nav class="breadcrumb">', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', breadcrumb) == [
        ("../../../../index.html", "index"),
        ("../../index.html", "index"),
        ("../index.html", "example"),
    ]
    assert breadcrumb.endswith('<span class="current">example.build</span>\n')
    assert '<span class="status status-implemented">implemented</span>' in page
    assert '<a class="component" href="../../../../components/core.html">core</a>' in page
    source_url = f"{_EXAMPLE_BLOB_URL}/{head_sha}/src/example/build.py"
    assert f'href="{source_url}"' in page
    assert re.search(rf'href="{source_url}#L{EXAMPLE_SITE_BUILDER_LINE_NUMBER}-L\d+"', page)
    component_page = read_site_file(site_dir, "components/core.html")
    assert 'href="../reference/code/example/build/index.html"' in component_page
    assert 'href="../reference/code/index.html"' in component_page


def test_changed_code_file_has_no_source_links_in_preview(example_tree: Path, site_dir: Path) -> None:
    head_sha = _commit_example(example_tree)
    edit_text(example_tree / "src/example/build.py", lambda text: text + "\nCHANGED = 1\n")
    build_and_record(example_tree, site_dir, include_worktree=True, renderer=SiteRendererName.SPHINX)
    assert "/blob/" not in read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert f"{_EXAMPLE_BLOB_URL}/{head_sha}/src/example/ui.py" in read_site_file(site_dir, _UI_PAGE_PATH)


def test_source_links_of_symlinked_code_dir_use_path_it_leads_to(example_tree: Path, site_dir: Path) -> None:
    _commit_example(example_tree)
    add_files(
        example_tree,
        {
            "lib/python/other/__init__.py": b'"""Other package."""\n',
            "lib/python/other/mod.py": b'"""Other module."""\n\n\ndef f() -> None:\n    """Go."""\n',
            "tools/linked/src": "../../lib/python",
        },
    )
    edit_text(example_tree / "docspecsite.toml", lambda text: text.replace('["src"]', '["src", "tools/*/src"]'))
    head_sha = make_commit(example_tree, "add a symlinked code directory", "2026-11-07T12:00:00+00:00")
    _build(example_tree, site_dir)
    other_page = read_site_file(site_dir, "reference/code/other/mod/index.html")
    assert f"{_EXAMPLE_BLOB_URL}/{head_sha}/lib/python/other/mod.py#L" in other_page
    assert "tools/linked/src/other" not in other_page


def test_code_file_that_cannot_be_parsed_is_warning(example_tree: Path, site_dir: Path) -> None:
    (example_tree / "src/example/broken.py").write_text("def f(:\n", encoding="utf-8")
    _commit_example(example_tree)
    result, messages = _build(example_tree, site_dir)
    assert result.failed_count == 0
    assert "src/example/broken.py: cannot parse the code file; left out" in messages
    assert not (site_dir / "reference/code/example/broken").exists()
    assert (site_dir / _BUILD_PAGE_PATH).is_file()


def test_docs_only_build_draws_no_code_pages(example_tree: Path, site_dir: Path) -> None:
    _write_example_docs(example_tree)
    _commit_example(example_tree)
    run_build(example_tree, "main", site_dir, renderer=SiteRendererName.SPHINX, parts=frozenset({Part.DOCS}))
    assert not (site_dir / "reference/code").exists()
    doc = read_site_file(site_dir, "architecture/build.html")
    assert (
        '<code class="docutils literal notranslate"><span class="pre">the</span> '
        '<span class="pre">builder</span></code>' in doc
    )
    assert "components/core.html" not in read_site_file(site_dir, "status.html")


def test_code_only_build_writes_entry_page_as_root_page(example_tree: Path, site_dir: Path) -> None:
    _write_example_docs(example_tree)
    head_sha = _commit_example(example_tree)
    run_build(example_tree, "main", site_dir, renderer=SiteRendererName.SPHINX, parts=frozenset({Part.CODE}))
    root_page = read_site_file(site_dir, "index.html")
    assert "<h1>Code" in root_page
    assert 'href="reference/code/example/index.html"' in root_page
    page = read_site_file(site_dir, _BUILD_PAGE_PATH)
    assert f'href="{_EXAMPLE_BLOB_URL}/{head_sha}/docs/behavior/build.md">Building</a>' in page
    assert "status.html" not in page
    assert "components/" not in page
    assert not (site_dir / "status.html").exists()


def test_code_only_build_warns_once_about_code_link_of_entry_page(example_tree: Path, site_dir: Path) -> None:
    write_example_ui(example_tree, "")
    write_doc(example_tree, "reference/code/index.md", "# Code\n\nSee [gone](code:example.build.Gone).\n")
    init_git_repo(example_tree)
    make_commit(example_tree, "write the example", "2026-11-05T12:00:00+00:00")
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always", DocspecsiteWarning)
        run_build(example_tree, "main", site_dir, renderer=SiteRendererName.SPHINX, parts=frozenset({Part.CODE}))
    messages = [str(w.message) for w in recorded if "code:" in str(w.message)]
    assert len(messages) == 1
    assert messages[0].startswith("docs/reference/code/index.md@")
    assert messages[0].endswith(": unknown code element: code:example.build.Gone")


def test_code_that_cannot_be_loaded_gives_entry_page_only(
    example_tree: Path, site_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_example_docs(example_tree)
    _commit_example(example_tree)

    def fail_load(*args: Any, **kwargs: Any) -> Any:
        raise CodeError("broken")

    monkeypatch.setattr("docspecsite.build.Codebase.load", fail_load)
    result, _messages = _build(example_tree, site_dir)
    assert result.failed_count == 0
    assert (site_dir / "reference/code/index.html").is_file()
    assert not (site_dir / "reference/code/example").exists()
    assert f"the builder{_CODE_GONE_MARKER_HTML}" in read_site_file(site_dir, "architecture/build.html")
