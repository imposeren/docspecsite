import os
import re
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, assert_never
from urllib.parse import unquote

import griffe
import pytest
from conftest import (
    HistoryRepo,
    add_files,
    build_and_record,
    count_site_pages,
    edit_text,
    extract_aside,
    find_page_count,
    make_commit,
    move_sample_package_to_root,
    read_site_file,
    run_git,
    shorten_sha,
    write_config,
    write_doc,
)

from docspecsite.build import BuildError, BuildResult, SiteBuilder, SiteWriter, run_build
from docspecsite.code_pages import CodeReference
from docspecsite.coderef import Codebase, CodeError
from docspecsite.config import ProjectConfig, SiteRendererName
from docspecsite.errors import DocspecsiteError, DocspecsiteWarning, InternalErrorWarning
from docspecsite.git import Git, UnknownRefError
from docspecsite.history import Version
from docspecsite.indexes import SiteIndex
from docspecsite.internal_renderer import InternalSite
from docspecsite.markdown import FrontMatterSplit, MarkdownText
from docspecsite.pages import Page, PageLink, Templates
from docspecsite.parts import Part
from docspecsite.site_renderers import PageCountLabel
from docspecsite.statuses import Status
from docspecsite.urls import make_version_url

_LINK = re.compile(r'(?:href|src)="([^"]*)"')
_EXTERNAL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_LEFT_OUT_SYMLINK = "{}: symlink to an absolute path, outside the repo or to a missing file; left out"
_INVALID_PACKAGE_NAME_WARNING = (
    'tools/sample/src/a.b: directory name "a.b" is not a valid Python package name; left out'
)
_NOT_FOUND_MARKER = '<span class="marker not-found">not found</span>'
_UNKNOWN_COMPONENT_WARNING = (
    'docspecsite.toml: "code_components" of "sample" has an unknown component: "backned"; ignored'
)
_FIVE_SECTIONS = "Summary.\n\n" + "".join(f"## S{i}\n\n### Sub{i}\n\n" for i in range(1, 6))


@pytest.fixture
def repo(history_repo: HistoryRepo, code_tree: Path) -> HistoryRepo:
    """``history_repo`` with ``code_tree``'s package committed on top.

    Args:
        history_repo: Repository with the named commits; the commit of the code is added as ``code``.
        code_tree: The same tree with the sample package written, not yet committed.
    """
    root, shas = history_repo
    assert code_tree == root
    shas["code"] = make_commit(root, "add code", "2026-11-06T12:00:00+00:00")
    return HistoryRepo(root, shas)


def _get_messages(recorded: Iterable[warnings.WarningMessage]) -> list[str]:
    return [str(w.message) for w in recorded if w.category is DocspecsiteWarning]


def _make_code_page_path(renderer_name: SiteRendererName, module_path: str) -> str:
    """Return the site path of a module's code page: flat with the `internal` renderer, nested with `sphinx`."""
    match renderer_name:
        case SiteRendererName.INTERNAL:
            return f"reference/code/{module_path}.html"
        case SiteRendererName.SPHINX:
            return f"reference/code/{module_path.replace('.', '/')}/index.html"
        case _:
            assert_never(renderer_name)


def _make_style_sheet_path(renderer_name: SiteRendererName) -> str:
    """Return the site path of docspecsite's style sheet: in ``assets`` with `internal`, ``_static`` with `sphinx`."""
    match renderer_name:
        case SiteRendererName.INTERNAL:
            return "assets/docspecsite.css"
        case SiteRendererName.SPHINX:
            return "_static/docspecsite.css"
        case _:
            assert_never(renderer_name)


def test_build_layout(repo: HistoryRepo, tmp_path: Path) -> None:
    root, shas = repo
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    for path in (
        "index.html",
        "meta/a.html",
        f"meta/a/v/{shorten_sha(shas['c3'])}.diff.html",
        "status.html",
        "llms.txt",
        "assets/docspecsite.css",
        "assets/docspecsite.js",
        "reference/code/sample.mod.html",
        "components/core.html",
        ".docspecsite-manifest",
    ):
        assert (site_dir / path).is_file(), path
    for key in ("c1", "c3", "c5"):
        assert (site_dir / f"meta/a/v/{shorten_sha(shas[key])}.html").is_file(), key
    assert not (site_dir / f"meta/a/v/{shorten_sha(shas['c2'])}.html").exists()
    assert not (site_dir / f"meta/a/v/{shorten_sha(shas['c1'])}.diff.html").exists()
    c_page = read_site_file(site_dir, "meta/c.html")
    assert c_page.count("<option") == 1
    assert "diff-link" not in c_page
    assert not list((site_dir / "meta/c/v").glob("*.diff.html"))
    assert build_result.page_count == len(list(site_dir.rglob("*.html")))
    manifest = set(read_site_file(site_dir, ".docspecsite-manifest").splitlines())
    assert "meta/a.html" in manifest
    assert "llms.txt" in manifest


def test_build_old_and_latest(repo: HistoryRepo, tmp_path: Path) -> None:
    root, shas = repo
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    old = read_site_file(site_dir, f"meta/a/v/{shorten_sha(shas['c1'])}.html")
    assert '<div class="old-banner">⚠ OLD VERSION — 2026-11-01, ' in old
    assert '<body class="old">' in old
    assert "<title>[OLD] a — " in old
    assert 'href="../../b.html"' in old
    assert '<span class="marker newer">newer doc</span>' in old
    middle = read_site_file(site_dir, f"meta/a/v/{shorten_sha(shas['c3'])}.html")
    assert f'href="../../b/v/{shorten_sha(shas["c2"])}.html"' in middle
    latest = read_site_file(site_dir, "meta/a.html")
    assert "old-banner" not in latest
    assert "marker" not in latest
    assert 'href="b.html"' in latest
    options = re.findall(r"<option[^>]*>([^<]*)</option>", latest)
    assert len(options) == 3
    newest_option, oldest_option = options[0], options[-1]  # the picker lists the newest version first
    assert oldest_option == f"2026-11-01 · {shorten_sha(shas['c1'])} · add a"
    assert newest_option == f"2026-11-05 · {shorten_sha(shas['c5'])} · change a again"
    assert 'class="diff-link" href="a/v/' in latest
    permalink = read_site_file(site_dir, f"meta/a/v/{shorten_sha(shas['c5'])}.html")
    assert "old-banner" not in permalink
    assert 'href="../../b.html"' in permalink


def test_build_is_incremental(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, _ = repo
    site_dir = tmp_path / "site"
    first_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(first_build, PageCountLabel.RENDERED) > 0
    assert [page_count.label for page_count in first_build.counts] == [
        PageCountLabel.RENDERED,
        PageCountLabel.FROM_CACHE,
    ]
    diff_calls: list[int] = []
    render_diff_html = InternalSite.render_diff_html

    def count_diff(old: str, new: str) -> str:
        diff_calls.append(1)
        return render_diff_html(old, new)

    monkeypatch.setattr(InternalSite, "render_diff_html", staticmethod(count_diff))
    second_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert not diff_calls
    assert find_page_count(second_build, PageCountLabel.RENDERED) == 0
    assert find_page_count(second_build, PageCountLabel.FROM_CACHE) == find_page_count(
        first_build, PageCountLabel.RENDERED
    ) + find_page_count(first_build, PageCountLabel.FROM_CACHE)
    write_doc(root, "meta/b.md", "No links. Changed once more.\n")
    make_commit(root, "spec: change b again", "2026-11-07T12:00:00+00:00")
    third_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(third_build, PageCountLabel.RENDERED) == 2  # the new version's body and its diff
    assert (
        find_page_count(third_build, PageCountLabel.RENDERED) + find_page_count(third_build, PageCountLabel.FROM_CACHE)
        == find_page_count(second_build, PageCountLabel.FROM_CACHE) + 2
    )
    assert diff_calls == [1]  # pruning kept the other diffs, so only the new one is diffed


def test_build_relative_links_only(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(
        root,
        "meta/d.md",
        "See [a](a.md#x), [dir](../architecture/), [home](../), [img](pic.png) and [code](code:sample.mod).\n",
    )
    (root / "docs/meta/pic.png").write_bytes(b"\x89PNG")
    make_commit(root, "spec: add d", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "meta/pic.png").read_bytes() == b"\x89PNG"
    assert '<a href="../index.html">home</a>' in read_site_file(
        site_dir, "meta/d.html"
    )  # the docs root is its index doc
    pages = list(site_dir.rglob("*.html"))
    assert pages
    for page in pages:
        for url in _LINK.findall(page.read_text(encoding="utf-8")):
            assert not url.startswith("/"), (page, url)
            if _EXTERNAL.match(url) or url.startswith("#"):
                continue
            path = unquote(url.split("#", 1)[0].split("?", 1)[0])
            assert (page.parent / path).resolve().is_file(), (page.relative_to(site_dir), url)


def test_build_keeps_foreign_files(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, shas = repo
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "keep.txt").write_text("mine", encoding="utf-8")
    run_build(root, "main", site_dir, renderer=renderer_name)
    run_build(root, "main", site_dir, renderer=renderer_name)
    assert (site_dir / "keep.txt").read_text(encoding="utf-8") == "mine"
    c_version = site_dir / f"meta/c/v/{shorten_sha(shas['c1'])}.html"
    assert c_version.is_file()
    (root / "docs/meta/c.md").unlink()
    make_commit(root, "spec: drop c", "2026-11-07T12:00:00+00:00")
    with pytest.warns(DocspecsiteWarning, match="unresolvable link"):
        run_build(root, "main", site_dir, renderer=renderer_name)
    assert not (site_dir / "meta/c.html").exists()
    assert not c_version.exists()
    assert (site_dir / "meta/a.html").is_file()
    assert (site_dir / "keep.txt").read_text(encoding="utf-8") == "mine"
    assert "meta/c.html" not in read_site_file(site_dir, ".docspecsite-manifest").splitlines()


def test_diff_html() -> None:
    html = InternalSite.render_diff_html("a\nb <i>\n", "a\nc\n")
    assert html.startswith('<pre class="diff">')
    assert '<span class="del">-b &lt;i&gt;</span>' in html
    assert '<span class="add">+c</span>' in html
    assert '<span class="hunk">@@' in html


def test_write_site_writes_only_changed_files(tmp_path: Path) -> None:
    site_dir = tmp_path / "out"
    SiteWriter(site_dir).write({"a.html": b"a", "d/b.html": b"b"})
    stamp = (site_dir / "a.html").stat().st_mtime_ns
    (site_dir / "a.html").touch()
    touched = (site_dir / "a.html").stat().st_mtime_ns
    SiteWriter(site_dir).write({"a.html": b"a", "d/c.html": b"c"})
    assert (site_dir / "a.html").stat().st_mtime_ns == touched >= stamp
    assert not (site_dir / "d/b.html").exists()
    assert (site_dir / "d/c.html").read_bytes() == b"c"


def test_write_site_switches_files_and_directories(tmp_path: Path) -> None:
    site_dir = tmp_path / "out"
    SiteWriter(site_dir).write({"notes": b"n", "d/v/x.html": b"x", "e/f/g.html": b"g", "k/a.html": b"a"})
    (site_dir / "k/mine.txt").write_text("mine", encoding="utf-8")
    SiteWriter(site_dir).write({"notes/v/a.html": b"a", "d": b"d"})
    assert (site_dir / "notes/v/a.html").read_bytes() == b"a"
    assert (site_dir / "d").read_bytes() == b"d"
    assert not (site_dir / "e").exists()
    assert (site_dir / "k/mine.txt").is_file()
    SiteWriter(site_dir).write({})
    assert sorted(p.name for p in site_dir.iterdir()) == [SiteWriter.MANIFEST_FILENAME, "k"]


def test_write_site_refuses_paths_outside_out(tmp_path: Path) -> None:
    site_dir = tmp_path / "out"
    (tmp_path / "elsewhere").mkdir()
    site_dir.mkdir()
    (site_dir / "link").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    refused = SiteWriter(site_dir).write(
        {"a.html": b"a", "../x.html": b"x", "/abs.html": b"x", "": b"x", "link/y.html": b"y"}
    )
    assert sorted(refused) == ["", "../x.html", "/abs.html", "link/y.html"]
    assert not (tmp_path / "x.html").exists()
    assert not (tmp_path / "elsewhere/y.html").exists()
    assert (site_dir / "a.html").is_file()


def test_write_site_does_not_delete_through_symlinks(tmp_path: Path) -> None:
    site_dir = tmp_path / "out"
    (tmp_path / "elsewhere").mkdir()
    victim = tmp_path / "elsewhere/v.html"
    victim.write_text("v", encoding="utf-8")
    site_dir.mkdir()
    (site_dir / "link").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    (site_dir / ".docspecsite-manifest").write_text("link/v.html\n", encoding="utf-8")
    SiteWriter(site_dir).write({"a.html": b"a"})
    assert victim.is_file()


def test_build_odd_tags(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/odd.md", "Odd.\n", tags=["../../x", "a b"], components=["../../y"])
    make_commit(root, "add odd", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site" / "out"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    messages = _get_messages(recorded)
    assert not list((tmp_path / "site").glob("[xy]*"))
    assert not (site_dir / "x.html").exists()
    assert not (site_dir / "y.html").exists()
    assert (site_dir / "tags/a b.html").is_file()
    odd = read_site_file(site_dir, "meta/odd.html")
    assert 'href="../tags/a%20b.html"' in odd
    assert 'tag "../../x" cannot be a file name, no index page' in messages
    assert '<span class="tag">#../../x</span>' in odd
    assert "refusing to write outside --out: components/../../y.html" in messages
    assert "../../y.html" not in odd
    _assert_local_links_resolve(site_dir)


def test_build_one_h1_and_status_reachable(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/h.md", "# Heading T\n\nText.\n", tags=["x"])
    make_commit(root, "add h", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    page_html = read_site_file(site_dir, "meta/h.html")
    assert page_html.count("<h1") == 1
    assert page_html.index('<h1 id="heading-t">Heading T</h1>') < page_html.index('class="status')
    assert read_site_file(site_dir, "meta/a.html").count("<h1") == 1
    assert read_site_file(site_dir, "reference/code/sample.mod.html").count("<h1") == 1
    assert 'href="status.html"' in read_site_file(site_dir, "index.html")
    assert re.search(r'<nav class="breadcrumb">\s*<a href="\.\./index\.html">', read_site_file(site_dir, "tags/x.html"))
    _assert_local_links_resolve(site_dir)


def test_build_partly_built_doc(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(
        root,
        "meta/p.md",
        "# P\n\n## Export\n\n> **Changed, not built yet.** Old name.\n",
        status=["implemented", "changed"],
    )
    make_commit(root, "add p", "2026-11-07T12:00:00+00:00")
    run_build(root, "main", tmp_path / "site", renderer=SiteRendererName.INTERNAL)
    html = read_site_file(tmp_path / "site", "meta/p.html")
    assert html.index("status-implemented") < html.index("status-changed")
    assert "<blockquote>\n<p><strong>Changed, not built yet.</strong> Old name.</p>" in html


def test_build_page_without_usable_status(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    write_doc(root, "meta/n.md", "# N\n", status=5)
    make_commit(root, "add n", "2026-11-07T12:00:00+00:00")
    run_build(root, "main", tmp_path / "site", renderer=renderer_name)
    assert 'class="status status-' not in read_site_file(tmp_path / "site", "meta/n.html")


def test_older_version_is_read_same_way(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    write_doc(root, "scenarios/import.md", "# Import\n", status=["implemented", "specified"])
    old_sha = make_commit(root, "add import", "2026-11-07T12:00:00+00:00")
    write_doc(root, "scenarios/import.md", "# Import\n\nMore.\n", status=None)
    make_commit(root, "agree import", "2026-11-08T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    for page in ("scenarios/import.html", make_version_url("scenarios/import.md", shorten_sha(old_sha))):
        assert 'class="status status-' not in read_site_file(site_dir, page), page
    # The board's listing only: the `sphinx` renderer's side bar lists every doc.
    board_listing = read_site_file(site_dir, "status.html").split('class="body">', 1)[1]
    assert "scenarios/import.html" not in board_listing


def test_write_site_ignores_manifest_entries_outside_out(tmp_path: Path) -> None:
    site_dir = tmp_path / "out"
    outside = tmp_path / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    site_dir.mkdir()
    (site_dir / ".docspecsite-manifest").write_text("../outside.txt\n/etc/hostname\n", encoding="utf-8")
    SiteWriter(site_dir).write({"a.html": b"a"})
    assert outside.is_file()


def test_build_worktree(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    write_doc(root, "meta/a.md", "# a\n\nEdited in the working tree.\n")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    assert not (site_dir / "meta/a/v/worktree.html").exists()
    assert "Edited in the working tree." not in read_site_file(site_dir, "meta/a.html")
    run_build(root, "main", site_dir, include_worktree=True, renderer=renderer_name)
    assert (site_dir / "meta/a/v/worktree.html").is_file()
    assert (site_dir / "meta/a/v/worktree.diff.html").is_file()
    latest = read_site_file(site_dir, "meta/a.html")
    assert "Edited in the working tree." in latest
    assert "working copy (uncommitted)" in latest


def test_build_mermaid_assets(repo: HistoryRepo, tmp_path: Path, recwarn: pytest.WarningsRecorder) -> None:
    root, _ = repo
    write_doc(root, "meta/m.md", "```mermaid\ngraph TD; A-->B\n```\n")
    make_commit(root, "spec: add m", "2026-11-07T12:00:00+00:00")
    vendor = tmp_path / "vendor"
    (vendor / "mermaid").mkdir(parents=True)
    (vendor / "mermaid/mermaid.min.js").write_bytes(b"// mermaid")
    (vendor / "mermaid/LICENSE").write_bytes(b"MIT")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, vendor_dir=vendor, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "assets/mermaid.min.js").read_bytes() == b"// mermaid"
    assert (site_dir / "assets/mermaid.LICENSE.txt").read_bytes() == b"MIT"
    assert 'src="../assets/mermaid.min.js"' in read_site_file(site_dir, "meta/m.html")
    assert "mermaid.min.js" not in read_site_file(site_dir, "meta/a.html")
    assert not [m for m in _get_messages(recwarn) if "mermaid" in m]

    empty = tmp_path / "empty"
    empty.mkdir()
    site_dir2 = tmp_path / "site2"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir2, vendor_dir=empty, renderer=SiteRendererName.INTERNAL)
    assert [m for m in _get_messages(recorded) if "mermaid bundle not found" in m]
    assert not (site_dir2 / "assets/mermaid.min.js").exists()
    page_html = read_site_file(site_dir2, "meta/m.html")
    assert '<pre class="mermaid">graph TD; A--&gt;B' in page_html
    assert "mermaid.min.js" not in page_html


def test_build_mermaid_default_vendor_dir_from_env(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    write_doc(root, "meta/m.md", "```mermaid\ngraph TD; A-->B\n```\n")
    make_commit(root, "spec: add m", "2026-11-07T12:00:00+00:00")
    vendor = tmp_path / "vendor"
    (vendor / "mermaid").mkdir(parents=True)
    (vendor / "mermaid/mermaid.min.js").write_bytes(b"// mermaid")
    monkeypatch.setenv("DOCSPECSITE_VENDOR_DIR", str(vendor))
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "assets/mermaid.min.js").is_file()


def test_build_code_links_in_docs(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/x.md", "[t](code:sample.mod.Thing)\n", title="X doc", code=["sample.mod"])
    write_doc(root, "meta/y.md", "Other.\n", title="Y doc", code=["sample.mod.Thing"])
    write_doc(root, "meta/z.md", "Unrelated.\n", title="Z doc", code=["sample.base"])
    make_commit(root, "spec: add x", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert 'href="../reference/code/sample.mod.html#sample.mod.Thing"' in read_site_file(site_dir, "meta/x.html")
    mod = read_site_file(site_dir, "reference/code/sample.mod.html")
    described = mod.split('<aside class="described-in">', 1)[1].split("</aside>", 1)[0]
    assert '<a href="../../meta/x.html">X doc</a>' in described
    assert '<a href="../../meta/y.html">Y doc</a>' in described
    assert "Z doc" not in described
    package = read_site_file(site_dir, "reference/code/sample.html")
    assert "X doc" not in package
    assert "Y doc" not in package


def test_build_code_index(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "reference/index.md", "Reference.\n", title="Reference")
    write_doc(root, "reference/code/index.md", "Generated.\n", title="Code reference")
    make_commit(root, "spec: add reference", "2026-11-07T12:00:00+00:00")
    write_doc(root, "reference/code/index.md", "Generated again.\n", title="Code reference")
    make_commit(root, "spec: edit code index", "2026-11-08T12:00:00+00:00")
    write_doc(root, "meta/a.md", "See [code](../reference/code/index.md).\n", title="A")
    old_sha = make_commit(root, "spec: link a to the code index", "2026-11-09T12:00:00+00:00")
    write_doc(root, "meta/a.md", "No link now.\n", title="A")
    make_commit(root, "spec: unlink", "2026-11-10T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    code_index_html = read_site_file(site_dir, "reference/code/index.html")
    assert 'href="sample.html"' in code_index_html
    assert "<h2>Packages</h2>" in code_index_html
    assert "<h2>Submodules</h2>" not in code_index_html
    module_html = read_site_file(site_dir, "reference/code/sample.mod.html")
    assert 'href="index.html">Code reference</a>' in module_html
    # The entry page is versionless: no /v/ or diff pages and no picker, though it has two versions.
    assert not (site_dir / "reference/code/index").exists()
    assert "<option" not in code_index_html
    assert "diff-link" not in code_index_html
    assert "<option" in read_site_file(site_dir, "meta/a.html")  # a doc with versions does have a picker
    old_page_html = read_site_file(site_dir, f"meta/a/v/{shorten_sha(old_sha)}.html")
    assert 'href="../../../reference/code/index.html"' in old_page_html
    assert "current code" in old_page_html


def test_build_warns_about_unresolvable_links(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/a.md", "See [gone](gone.md) and [c](code:sample.nope).\n")
    sha = make_commit(root, "spec: break a", "2026-11-07T12:00:00+00:00")
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", tmp_path / "site")
    messages = _get_messages(recorded)
    assert f"docs/meta/a.md@{sha[:12]}: unresolvable link: gone.md" in messages
    assert f"docs/meta/a.md@{sha[:12]}: unknown code element: code:sample.nope" in messages


def test_unchecked_code_links_give_no_build_warning_and_keep_marker(repo: HistoryRepo, tmp_path: Path):
    root, _ = repo
    edit_text(root / ProjectConfig.CONFIG_FILE, lambda text: text + '\n[layers.lab]\ncode_links = "unchecked"\n')
    write_doc(root, "lab/x.md", "See [c](code:sample.gone).\n")
    write_doc(root, "meta/a.md", "See [c](code:sample.nope).\n")
    sha = make_commit(root, "spec: link to gone code", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert [message for message in _get_messages(recorded) if "unknown code element" in message] == [
        f"docs/meta/a.md@{sha[:12]}: unknown code element: code:sample.nope"
    ]
    assert '<p>See c<span class="marker code-gone">no longer exists</span>' in read_site_file(site_dir, "lab/x.html")


def test_old_version_is_read_with_rules_of_its_old_path(
    git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName
):
    write_config(
        git_repo,
        '[layers.lab]\nstatuses = ["running"]\nbuild_tracked = false\n'
        'required_fields = ["title", "summary", "layer"]\n',
    )
    write_doc(git_repo, "lab/notes.md", "# Notes\n", status=["running", "specified"])
    old_sha = make_commit(git_repo, "spec: add notes", "2026-11-02T12:00:00+00:00")
    write_doc(
        git_repo,
        "lab/notes.md",
        "# Notes\n\nMoved.\n",
        status="redirect",
        redirect_kind="moved",
        redirect_to=["behavior/notes.md"],
        reason="The notes became behavior.",
    )
    write_doc(git_repo, "behavior/notes.md", "# Notes\n", status="specified")
    make_commit(git_repo, "spec: move notes to behavior", "2026-11-03T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, renderer=renderer_name)
    old_page_html = read_site_file(site_dir, f"lab/notes/v/{shorten_sha(old_sha)}.html")
    assert re.findall(r'<span class="status status-([a-z-]+)">', old_page_html) == ["running"]
    moved_page_html = read_site_file(site_dir, "behavior/notes.html")
    assert re.findall(r'<span class="status status-([a-z-]+)">', moved_page_html) == ["specified"]


def test_doc_without_front_matter_gets_page_titled_by_its_first_heading(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    edit_text(
        root / ProjectConfig.CONFIG_FILE,
        lambda text: (
            text + '\n[doc_kinds.thoughts]\nmatch = ["lab/*/thoughts/**"]\nfront_matter = "optional"\n'
            "required_fields = []\nbody_checks = false\n"
        ),
    )
    thoughts_dir = root / "docs/lab/e/thoughts"
    thoughts_dir.mkdir(parents=True)
    (thoughts_dir / "idea.md").write_text("# An idea\n\ntext\n", encoding="utf-8")
    (thoughts_dir / "idea2.md").write_text("No heading here.\n", encoding="utf-8")
    make_commit(root, "add thoughts", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    for page_path, title in (("lab/e/thoughts/idea.html", "An idea"), ("lab/e/thoughts/idea2.html", "idea2")):
        page_html = read_site_file(site_dir, page_path)
        # The renderers join the title and the site's title with different dashes.
        assert re.search(f"<title>{title} [—-] index</title>", page_html), page_path
        assert re.search(f"<h1[^>]*>{title}<", page_html), page_path
        assert (
            '<nav class="breadcrumb">\n<a href="../../../index.html">index</a><span class="sep">›</span>\n'
            f'<span class="current">{title}</span>\n</nav>'
        ) in page_html
    assert "lab/e/thoughts/" not in read_site_file(site_dir, "llms.txt")


def test_custom_status_badge_has_neutral_colour(git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName):
    write_config(git_repo, '[layers.lab]\nstatuses = ["running"]\nbuild_tracked = false\n')
    write_doc(git_repo, "lab/trial.md", "# Trial\n", status="running")
    make_commit(git_repo, "spec: add trial", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, renderer=renderer_name)
    assert '<span class="status status-running">running</span>' in read_site_file(site_dir, "lab/trial.html")
    style_sheet_css = read_site_file(site_dir, _make_style_sheet_path(renderer_name))
    assert ".status-running" not in style_sheet_css
    # The base rule's colour is the badge's: one that no method status has.
    base_rule = style_sheet_css.split(".status {", 1)[1].split("}", 1)[0]
    colours_by_status = dict(re.findall(r"\.status-([a-z-]+) \{ background: (#[0-9a-f]{6}); \}", style_sheet_css))
    assert set(colours_by_status) == set(Status)
    [neutral_colour] = re.findall(r"background: (#[0-9a-f]{6});", base_rule)
    assert neutral_colour not in colours_by_status.values()


def test_build_redirect_notice_and_moved_marker(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(
        root,
        "meta/c.md",
        "Old body.\n",
        status="redirect",
        redirect_kind="renamed",
        redirect_to=["meta/a.md"],
        reason="Now <a>.",
    )
    write_doc(root, "meta/b.md", "See [c](c.md).\n", related=["meta/c.md"])
    make_commit(root, "spec: rename c", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    c_page = read_site_file(site_dir, "meta/c.html")
    assert '<div class="redirect-notice">' in c_page
    assert "<strong>Renamed</strong>" in c_page
    assert '<a href="a.html">a</a>' in c_page
    assert '<p class="reason">Now &lt;a&gt;.</p>' in c_page
    assert "http-equiv" not in c_page
    b_page = read_site_file(site_dir, "meta/b.html")
    assert '<span class="marker moved">→ moved</span>' in b_page
    related = extract_aside(b_page, "related")
    assert '<a href="c.html">c</a>' in related
    backlinks = extract_aside(read_site_file(site_dir, "meta/c.html"), "backlinks")
    assert '<a href="b.html">b</a>' in backlinks


def test_build_escapes_titles_and_subjects(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/e.md", "Body.\n", title='E <b> & "q"', summary="S <i> & more")
    make_commit(root, 'spec: add <e> & "quote"', "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    page_html = read_site_file(site_dir, "meta/e.html")
    assert "<b>" not in page_html
    assert "<h1>E &lt;b&gt; &amp; &#34;q&#34;</h1>" in page_html
    assert "add &lt;e&gt; &amp; &#34;quote&#34;</option>" in page_html
    assert "<i>" not in read_site_file(site_dir, "status.html")
    assert "<e>" not in page_html
    llms = read_site_file(site_dir, "llms.txt")
    assert '[E <b> & "q"](meta/e.html): S <i> & more' in llms


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[code_components\n", "docspecsite.toml: not valid TOML: "),
        ("source_url = 3\n", "docspecsite.toml: source_url: Input should be a valid string"),
    ],
)
def test_build_invalid_config_fails(repo: HistoryRepo, tmp_path: Path, text: str, expected: str):
    root, _ = repo
    (root / ProjectConfig.CONFIG_FILE).write_text(text, encoding="utf-8")
    make_commit(root, "break the config", "2026-11-07T12:00:00+00:00")
    with pytest.raises(BuildError) as raised:
        run_build(root, "main", tmp_path / "site")
    assert str(raised.value).startswith(expected)


def test_build_code_error_is_warning(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, _ = repo

    def raise_in_load(root: object, config: object) -> None:
        raise CodeError("cannot locate Docs: lines of %s", "sample.mod", file="tools/sample/src/sample/mod.py")

    monkeypatch.setattr(Codebase, "load", raise_in_load)
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir)
    assert (site_dir / "meta/a.html").is_file()
    assert not (site_dir / "reference/code/sample.mod.html").exists()
    assert "cannot load code: cannot locate Docs: lines of sample.mod" in _get_messages(recorded)


def _commit_unknown_code_component(root: Path) -> None:
    (root / ProjectConfig.CONFIG_FILE).write_text(
        'source_url = "https://github.com/o/r"\ncode_dirs = ["tools/*/src"]\n\n'
        '[code_components]\nsample = ["core", "backned"]\n',
        encoding="utf-8",
    )
    make_commit(root, "add an unknown component", "2026-11-07T12:00:00+00:00")


def test_build_warns_about_unknown_code_component_and_leaves_it_out(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    _commit_unknown_code_component(root)
    site_dir = tmp_path / "site"
    _, messages = build_and_record(root, site_dir, renderer=renderer_name)
    assert messages.count(_UNKNOWN_COMPONENT_WARNING) == 1
    page = read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.mod"))
    assert "components/core.html" in page
    assert "backned" not in page
    assert not (site_dir / "components/backned.html").exists()


def test_docs_only_build_does_not_warn_about_unknown_code_component(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    _commit_unknown_code_component(root)
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(root, "main", tmp_path / "site", parts=frozenset({Part.DOCS}))
    assert _UNKNOWN_COMPONENT_WARNING not in _get_messages(recorded)


def test_build_package_in_two_code_dirs_is_warning(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    other = root / "tools/other/src/sample"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text('"""Other sample."""\n', encoding="utf-8")
    make_commit(root, "add a second sample package", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir)
    assert (site_dir / "meta/a.html").is_file()
    assert not (site_dir / "reference/code/sample.html").exists()
    expected = "cannot load code: package sample is in more than one code directory: tools/other/src, tools/sample/src"
    assert expected in _get_messages(recorded)


def test_package_dir_with_dot_is_problem_and_left_out(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    package_dir = root / "tools/sample/src/a.b"
    package_dir.mkdir()
    (package_dir / "__init__.py").write_text('"""Not importable."""\n', encoding="utf-8")
    make_commit(root, "add a package Python cannot import", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(root, site_dir, renderer=renderer_name)
    assert _INVALID_PACKAGE_NAME_WARNING in messages
    assert (site_dir / _make_code_page_path(renderer_name, "sample.mod")).is_file()
    assert build_result.failed_count == 0


def test_no_valid_package_builds_without_modules(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    run_git(root, "mv", "tools/sample/src/sample", "tools/sample/src/a.b")
    make_commit(root, "rename the package to a name Python cannot import", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(root, site_dir, renderer=renderer_name)
    assert _INVALID_PACKAGE_NAME_WARNING in messages
    assert not [message for message in messages if message.startswith("cannot load code")]
    assert build_result.failed_count == 0
    assert not list((site_dir / "reference/code").rglob("*.html"))


def test_build_code_page_error_is_local(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, _ = repo
    original = CodeReference.build_page

    def raise_in_build_page(self: CodeReference, module: griffe.Module, described_in: Sequence[PageLink]) -> Page:
        if module.path == "sample.mod":
            raise CodeError("namespace package has no single file: %s", "sample.mod")
        return original(self, module, described_in)

    monkeypatch.setattr(CodeReference, "build_page", raise_in_build_page)
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "meta/a.html").is_file()
    assert (site_dir / "reference/code/sample.html").is_file()
    assert not (site_dir / "reference/code/sample.mod.html").exists()
    assert build_result.errors == (
        "reference/code/sample.mod: CodeError: namespace package has no single file: sample.mod",
    )


def test_build_code_template_error_is_local(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, _ = repo

    def raise_in_create_environment() -> None:
        raise DocspecsiteError("no code template")

    monkeypatch.setattr("docspecsite.code_pages.create_environment", raise_in_create_environment)
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "meta/a.html").is_file()
    assert not (site_dir / "reference/code/sample.html").exists()
    assert build_result.errors == (
        "reference/code/sample: DocspecsiteError: no code template",
        "reference/code/sample.base: DocspecsiteError: no code template",
        "reference/code/sample.mod: DocspecsiteError: no code template",
    )


def test_build_keeps_generated_pages_over_docs_at_reserved_paths(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/tagged.md", tags=["t"])
    write_doc(root, "status.md", "Mine.\n", title="My status")
    write_doc(root, "tags/t.md", "Mine.\n", title="My tag")
    write_doc(root, "reference/code/sample.md", "Mine.\n", title="My module")
    write_doc(root, "search.md", "Mine.\n", title="My search")
    make_commit(root, "add docs at reserved paths", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    message = "ReservedPathError: reserved path: the doc's page would take the URL of"
    assert build_result.errors == (
        f"docs/reference/code/sample.md: {message} the code reference pages",
        f"docs/status.md: {message} the status board",
        f"docs/tags/t.md: {message} the tag pages",
    )
    assert build_result.failed_count == 3
    # only the sphinx renderer reserves search.md, so the internal build draws the doc's page
    assert "My search" in read_site_file(site_dir, "search.html")
    assert "My status" not in read_site_file(site_dir, "status.html")
    assert "My tag" not in read_site_file(site_dir, "tags/t.html")
    assert "My module" not in read_site_file(site_dir, "reference/code/sample.html")
    assert not (site_dir / "status/v").exists()


def test_build_docs_files_colliding_with_generated_files(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    (root / "docs/meta/a.html").write_text("mine", encoding="utf-8")
    (root / "docs/meta/a").write_text("file where a version directory goes", encoding="utf-8")
    (root / "docs/llms.txt").write_text("mine", encoding="utf-8")
    (root / "docs/meta/ok.png").write_bytes(b"png")
    make_commit(root, "add colliding files", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert "<html" in read_site_file(site_dir, "meta/a.html")
    assert (site_dir / "meta/a/v").is_dir()
    assert read_site_file(site_dir, "llms.txt") != "mine"
    assert (site_dir / "meta/ok.png").read_bytes() == b"png"
    for path in ("meta/a.html", "meta/a", "llms.txt"):
        assert f"docs/{path}: collides with a generated file, not copied" in _get_messages(recorded)


def test_build_worktree_copies_docs_files(repo: HistoryRepo, tmp_path: Path, recwarn: pytest.WarningsRecorder) -> None:
    root, _ = repo
    (root / "docs/meta/new.png").write_bytes(b"new")
    write_doc(root, "meta/a.md", "See ![n](new.png).\n")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, include_worktree=True)
    assert (site_dir / "meta/new.png").read_bytes() == b"new"
    assert 'src="new.png"' in read_site_file(site_dir, "meta/a.html")
    assert "not found" not in read_site_file(site_dir, "meta/a.html")
    assert not any("new.png" in m for m in _get_messages(recwarn))


def test_build_doc_with_quoted_name(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    write_doc(root, 'meta/notes "draft".md', "# Draft\n")
    sha = make_commit(root, "add notes", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    assert (site_dir / 'meta/notes "draft".html').is_file()
    assert (site_dir / f'meta/notes "draft"/v/{shorten_sha(sha)}.html').is_file()


def test_build_unknown_ref(git_repo: Path, tmp_path: Path) -> None:
    with pytest.raises(UnknownRefError):
        run_build(git_repo, "nope", tmp_path / "site")


def test_build_reads_ref_not_worktree(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    run_git(root, "checkout", "-q", "-b", "other")
    write_doc(root, "meta/a.md", "Only on other.\n")
    make_commit(root, "spec: other", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    assert "Only on other." not in read_site_file(site_dir, "meta/a.html")


@pytest.mark.parametrize(
    ("config_text", "body", "expected_messages", "expected_html"),
    [
        ("", "No repository links.\n", [], "No repository links."),
        (
            'source_url = "https://github.com/o/r"\n',
            "See [compose](../compose.yaml).\n",
            [],
            'href="https://github.com/o/r/blob/{sha}/compose.yaml"',
        ),
        (
            'code_dirs = ["src"]\n',
            "No repository links.\n",
            ["links to repository files cannot be made"],
            "No repository",
        ),
        (
            'code_dirs = ["src"]\n',
            "See [compose](../compose.yaml).\n",
            ["links to repository files cannot be made"],
            "See compose.",
        ),
    ],
)
def test_build_warns_once_without_source_url(
    git_repo: Path,
    tmp_path: Path,
    config_text: str,
    body: str,
    expected_messages: list[str],
    expected_html: str,
    renderer_name: SiteRendererName,
):
    (git_repo / ProjectConfig.CONFIG_FILE).write_text(config_text, encoding="utf-8")
    (git_repo / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    write_doc(git_repo, "a.md", f"# A\n\n{body}")
    sha = make_commit(git_repo, "set the config")
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(git_repo, "main", tmp_path / "site", renderer=renderer_name)
    messages = [m for m in _get_messages(recorded) if "source_url" in m]
    assert [m.rpartition("source_url: ")[2] for m in messages] == expected_messages
    assert expected_html.format(sha=sha) in read_site_file(tmp_path / "site", "a.html")


def test_build_does_not_warn_about_repo_links_of_old_versions(git_repo: Path, tmp_path: Path) -> None:
    (git_repo / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    write_doc(git_repo, "a.md", "See [compose](../compose.yaml).\n")
    sha = make_commit(git_repo, "spec: add a", "2026-11-07T12:00:00+00:00")
    write_doc(git_repo, "a.md", "No repository links.\n")
    make_commit(git_repo, "spec: drop the link", "2026-11-08T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(git_repo, "main", site_dir)
    assert not [m for m in _get_messages(recorded) if "source_url" in m]
    assert "See compose." in read_site_file(site_dir, f"a/v/{shorten_sha(sha)}.html")


def _assert_local_links_resolve(site_dir: Path) -> None:
    """Assert that every local link in the built pages points at a file of the site.

    Args:
        site_dir: Output directory of the built site; it must hold at least one page.
    """
    pages = list(site_dir.rglob("*.html"))
    assert pages
    for page in pages:
        for url in _LINK.findall(page.read_text(encoding="utf-8")):
            assert not url.startswith("/"), (page.relative_to(site_dir), url)
            if _EXTERNAL.match(url) or url.startswith("#"):
                continue
            path = unquote(url.split("#", 1)[0].split("?", 1)[0])
            assert (page.parent / path).resolve().is_file(), (page.relative_to(site_dir), url)


def test_build_without_source_url_has_no_root_links(history_repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = history_repo
    (root / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    write_doc(root, "meta/templates/t.md", "Template.\n")
    write_doc(root, "meta/d.md", "See [compose](../../compose.yaml) and [tpl](templates/t.md).\n")
    write_doc(root, "meta/e.md", "Also [compose](../../compose.yaml).\n")
    sha = make_commit(root, "spec: add d and e", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(root, "main", site_dir)
    _assert_local_links_resolve(site_dir)
    assert "See compose and tpl." in read_site_file(site_dir, "meta/d.html")
    assert "Also compose." in read_site_file(site_dir, "meta/e.html")
    assert [m for m in _get_messages(recorded) if "source_url" in m] == [
        (
            f"docs/meta/d.md@{shorten_sha(sha)}: docspecsite.toml has no source_url: "
            "links to repository files, such as ../../compose.yaml, are plain text"
        )
    ]


def test_build_old_version_tag_without_index_is_plain_text(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/b.md", "Tagged.\n", tags=["gone"], components=["core"])
    old = make_commit(root, "spec: tag b", "2026-11-07T12:00:00+00:00")
    write_doc(root, "meta/b.md", "Untagged.\n")
    make_commit(root, "spec: untag b", "2026-11-08T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    page_html = read_site_file(site_dir, f"meta/b/v/{shorten_sha(old)}.html")
    assert "tags/gone.html" not in page_html
    assert '<span class="tag">#gone</span>' in page_html
    assert 'href="../../../components/core.html"' in page_html
    _assert_local_links_resolve(site_dir)


def _break_doc(monkeypatch: pytest.MonkeyPatch, path: str, error: BaseException) -> None:
    """Make every page of a doc raise while it is built.

    Args:
        monkeypatch: Fixture that installs the failing patch.
        path: Doc path relative to ``docs/`` whose pages fail.
        error: Exception raised for each of its pages.
    """
    original = InternalSite.build_doc_page

    def raise_in_doc_page(self: InternalSite, v: Version, *args: Any, **kwargs: Any) -> Page:
        if v.path == path:
            raise error
        return original(self, v, *args, **kwargs)

    monkeypatch.setattr(InternalSite, "build_doc_page", raise_in_doc_page)


def test_build_page_error_is_local(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, shas = repo
    _break_doc(monkeypatch, "meta/b.md", DocspecsiteError("boom in %s", f"{root}/docs/meta/b.md\nsecond line"))
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "meta/a.html").is_file()
    assert (site_dir / "status.html").is_file()
    assert not (site_dir / "meta/b.html").exists()
    assert not (site_dir / f"meta/b/v/{shorten_sha(shas['c2'])}.html").exists()
    assert (site_dir / f"meta/b/v/{shorten_sha(shas['c4'])}.diff.html").is_file()
    assert build_result.errors == tuple(
        f"docs/meta/b.md@{shorten_sha(shas[key])}: DocspecsiteError: boom in docs/meta/b.md second line"
        for key in ("c4", "c2")
    )
    assert build_result.page_count == len(list(site_dir.rglob("*.html")))


def test_build_keyboard_interrupt_is_not_page_error(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    _break_doc(monkeypatch, "meta/b.md", KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        run_build(root, "main", tmp_path / "site", renderer=SiteRendererName.INTERNAL)


def test_build_internal_error_is_warned_and_page_left_out(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, shas = repo
    _break_doc(monkeypatch, "meta/b.md", RuntimeError(f"bug in {root}/docs/meta/b.md"))
    site_dir = tmp_path / "site"
    with pytest.warns(InternalErrorWarning) as recorded:
        build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert [str(w.message) for w in recorded if w.category is InternalErrorWarning] == [
        f"docs/meta/b.md@{shorten_sha(shas[key])}: internal error: RuntimeError: bug in docs/meta/b.md"
        for key in ("c4", "c4", "c2")
    ]
    assert (site_dir / "meta/a.html").is_file()
    assert not (site_dir / "meta/b.html").exists()
    assert build_result.errors == ()
    assert build_result.failed_count == 2


def test_build_internal_error_filter_raises_with_original_exception(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    bug = RuntimeError("bug")
    _break_doc(monkeypatch, "meta/b.md", bug)
    with warnings.catch_warnings():
        warnings.filterwarnings("error", category=InternalErrorWarning)
        with pytest.raises(InternalErrorWarning) as raised:
            run_build(root, "main", tmp_path / "site", renderer=SiteRendererName.INTERNAL)
    assert raised.value.__context__ is bug
    assert not (tmp_path / "site").exists()


def test_build_strict_stops_at_internal_error(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, shas = repo
    _break_doc(monkeypatch, "meta/b.md", RuntimeError("bug"))
    site_dir = tmp_path / "site"
    filters = list(warnings.filters)
    with pytest.raises(BuildError) as raised:
        run_build(root, "main", site_dir, is_strict=True, renderer=SiteRendererName.INTERNAL)
    assert str(raised.value) == f"strict: docs/meta/b.md@{shorten_sha(shas['c4'])}: internal error: RuntimeError: bug"
    assert isinstance(raised.value.__cause__, InternalErrorWarning)
    assert not site_dir.exists()
    assert warnings.filters == filters


def test_build_render_and_index_errors_are_local(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    original = Templates.render

    def render(self: Templates, page: Page, *args: Any, **kwargs: Any) -> str:
        if page.url == "status.html":
            raise DocspecsiteError("bad template")
        return original(self, page, *args, **kwargs)

    def render_no_llms(*args: object) -> str:
        raise DocspecsiteError("no llms")

    monkeypatch.setattr(Templates, "render", render)
    monkeypatch.setattr(SiteIndex, "make_llms_txt", render_no_llms)
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert (site_dir / "meta/a.html").is_file()
    assert not (site_dir / "status.html").exists()
    assert not (site_dir / "llms.txt").exists()
    assert build_result.errors == ("status.html: DocspecsiteError: bad template", "llms.txt: DocspecsiteError: no llms")


def test_build_old_version_not_utf8(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, shas = repo
    (root / "docs/meta/b.md").write_bytes(b"---\ntitle: \xff\n---\n")
    bad = make_commit(root, "spec: break b", "2026-11-07T12:00:00+00:00")
    write_doc(root, "meta/b.md", "# b\n\nFixed.\n")
    fixed = make_commit(root, "spec: fix b", "2026-11-08T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result = run_build(root, "main", site_dir, renderer=renderer_name)
    latest = read_site_file(site_dir, "meta/b.html")
    assert "Fixed." in latest
    assert (site_dir / f"meta/b/v/{shorten_sha(shas['c4'])}.html").is_file()
    assert (site_dir / f"meta/b/v/{shorten_sha(fixed)}.html").is_file()
    assert not (site_dir / f"meta/b/v/{shorten_sha(bad)}.html").exists()
    assert not (site_dir / f"meta/b/v/{shorten_sha(bad)}.diff.html").exists()
    assert not (site_dir / f"meta/b/v/{shorten_sha(fixed)}.diff.html").exists()
    assert "diff-link" not in latest
    assert shorten_sha(bad) not in latest
    assert shorten_sha(shas["c4"]) in latest
    message = "NotUtf8Error: docs/meta/b.md: not valid UTF-8 (invalid start byte at byte 11)"
    assert build_result.errors == (f"docs/meta/b.md@{shorten_sha(bad)}: {message}",)
    assert build_result.failed_count == 1


def test_build_failed_counts_pages_not_lines(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, shas = repo
    original_diff = InternalSite.build_diff_page

    def raise_in_diff_page(self: InternalSite, v: Version, previous: Version) -> Page:
        if v.path == "meta/b.md":
            raise DocspecsiteError("diff")
        return original_diff(self, v, previous)

    _break_doc(monkeypatch, "meta/b.md", DocspecsiteError("page"))
    monkeypatch.setattr(InternalSite, "build_diff_page", raise_in_diff_page)
    build_result = run_build(root, "main", tmp_path / "site", renderer=SiteRendererName.INTERNAL)
    c4 = shorten_sha(shas["c4"])
    assert f"docs/meta/b.md@{c4}: DocspecsiteError: page" in build_result.errors
    assert f"docs/meta/b.md@{c4}: DocspecsiteError: diff" in build_result.errors
    assert len(build_result.errors) == 3
    assert build_result.failed_count == 2


def test_build_pages_exclude_refused(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renderer_name: SiteRendererName
):
    root, _ = repo
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (tmp_path / "elsewhere").mkdir()
    (site_dir / "meta").symlink_to(tmp_path / "elsewhere")
    with pytest.warns(DocspecsiteWarning) as recorded:
        build_result = run_build(root, "main", site_dir, renderer=renderer_name)
    assert any(m.startswith("refusing to write outside --out: meta/") for m in _get_messages(recorded))
    assert build_result.page_count == count_site_pages(site_dir) - len(list((site_dir / "meta").rglob("*.html")))


def test_build_worktree_copies_only_files_git_sees(
    repo: HistoryRepo, tmp_path: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    root, _ = repo
    (root / ".gitignore").write_text("docs/meta/ignored.png\n", encoding="utf-8")
    (root / "docs/meta/ignored.png").write_bytes(b"x")
    (root / "docs/meta/new.png").write_bytes(b"new")
    secret = tmp_path_factory.mktemp("outside") / "secret.txt"
    secret.write_text("secret", encoding="utf-8")
    (root / "docs/meta/link.txt").symlink_to(secret)
    site_dir = tmp_path / "site"
    _, messages = build_and_record(root, site_dir, include_worktree=True)
    assert (site_dir / "meta/new.png").read_bytes() == b"new"
    assert not (site_dir / "meta/ignored.png").exists()
    assert not (site_dir / "meta/link.txt").exists()
    assert _LEFT_OUT_SYMLINK.format("docs/meta/link.txt") in messages


def test_build_latest_version_not_utf8(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    (root / "docs/meta/b.md").write_bytes(b"---\ntitle: \xff\n---\n")
    bad = make_commit(root, "spec: break b", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(root, site_dir, renderer=renderer_name)
    assert not (site_dir / "meta/b.html").exists()
    assert (site_dir / "meta/a.html").is_file()
    assert "meta/b.html" not in read_site_file(site_dir, "status.html")
    assert [error.partition(":")[0] for error in build_result.errors] == [f"docs/meta/b.md@{shorten_sha(bad)}"]
    # The history repo's a.md and meta/index.md link to b.md, whose latest page failed: MyST on the sphinx renderer
    # warns about each link, the internal renderer about none.
    expected_messages: dict[SiteRendererName, list[str]] = {
        SiteRendererName.INTERNAL: [],
        SiteRendererName.SPHINX: [
            "docs/meta/a.md:13: 'myst' cross-reference target not found: 'b.md' [myst.xref_missing]",
            "docs/meta/index.md:17: 'myst' cross-reference target not found: 'b.md' [myst.xref_missing]",
        ],
    }
    assert messages == expected_messages[renderer_name]


def test_build_strict_stops_at_first_error(repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, shas = repo
    _break_doc(monkeypatch, "meta/b.md", DocspecsiteError("boom"))
    site_dir = tmp_path / "site"
    with pytest.raises(BuildError) as raised:
        run_build(root, "main", site_dir, is_strict=True, renderer=SiteRendererName.INTERNAL)
    assert str(raised.value) == f"docs/meta/b.md@{shorten_sha(shas['c4'])}: DocspecsiteError: boom"
    assert raised.value.message == "%s: %s"
    assert not site_dir.exists()


def test_build_strict_fails_on_warnings(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    site_dir = tmp_path / "site"
    assert isinstance(run_build(root, "main", site_dir, is_strict=True, renderer=renderer_name), BuildResult)
    write_doc(root, "meta/a.md", "# a\n\nSee [gone](gone.md).\n")
    sha = make_commit(root, "spec: break a", "2026-11-07T12:00:00+00:00")
    other = tmp_path / "other"
    with pytest.raises(BuildError) as raised:
        run_build(root, "main", other, is_strict=True, renderer=renderer_name)
    assert str(raised.value) == f"strict: docs/meta/a.md@{sha[:12]}: unresolvable link: gone.md"
    assert raised.value.message == "strict: %s"
    assert isinstance(raised.value.__cause__, DocspecsiteWarning)
    assert not other.exists()


def test_build_error_messages_keep_relative_paths(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, shas = repo
    monkeypatch.chdir(root)
    _break_doc(
        monkeypatch, "meta/b.md", DocspecsiteError("cannot read %s", f"../../x.md (see ./notes) in {root}/docs/b.md")
    )
    build_result = run_build(Path("."), "main", tmp_path / "site", renderer=SiteRendererName.INTERNAL)
    assert build_result.errors[0] == (
        f"docs/meta/b.md@{shorten_sha(shas['c4'])}: DocspecsiteError: cannot read ../../x.md (see ./notes) in docs/b.md"
    )


def _set_toc_min(root: Path, value: int) -> None:
    edit_text(
        root / ProjectConfig.CONFIG_FILE,
        lambda text: f"toc_min_headings = {value}\n{text}",
    )


def test_build_contents_list_and_cache_follows_threshold(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/long.md", _FIVE_SECTIONS, title="Long")
    make_commit(root, "spec: add long", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    page_html = read_site_file(site_dir, "meta/long.html")
    assert '<nav class="toc"><h2 class="toc-title">Contents</h2>' in page_html
    assert page_html.index('class="toc"') < page_html.index('<h2 id="s1">')
    assert '<a href="#sub3">Sub3</a>' in page_html
    assert "<h2>Contents</h2>" not in page_html
    assert 'class="toc"' not in read_site_file(site_dir, "meta/a.html")
    assert (
        find_page_count(run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL), PageCountLabel.RENDERED)
        == 0
    )

    _set_toc_min(root, 6)
    make_commit(root, "config: raise toc threshold", "2026-11-08T12:00:00+00:00")
    build_result = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(build_result, PageCountLabel.RENDERED) > 0
    assert 'class="toc"' not in read_site_file(site_dir, "meta/long.html")


def test_build_children_panel_only_on_code_pages(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/index.md", "Meta.\n\n## Docs in this folder\n\n- [a](a.md)\n", title="Meta")
    make_commit(root, "spec: index with children", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert 'aside class="children"' not in read_site_file(site_dir, "meta/index.html")
    package = read_site_file(site_dir, "reference/code/sample.html")
    assert '<aside class="children">' in package
    assert "<h2>Submodules</h2>" in package
    assert "<h2>Contents</h2>" not in package


def test_build_warns_about_config_problems(repo: HistoryRepo, tmp_path: Path):
    root, _ = repo
    edit_text(root / ProjectConfig.CONFIG_FILE, lambda text: f'adr-prefix = "DSS"\n{text}')
    make_commit(root, "misspell a setting", "2026-11-07T12:00:00+00:00")
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", tmp_path / "site")
    assert "docspecsite.toml: adr-prefix: unknown setting" in _get_messages(recorded)


@pytest.mark.parametrize("include_worktree", [False, True])
def test_build_reads_worktree_config(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName, *, include_worktree: bool
):
    root, _ = repo
    committed = (root / ProjectConfig.CONFIG_FILE).read_text(encoding="utf-8")
    (root / ProjectConfig.CONFIG_FILE).write_text(f"toc_min_headings = -1\n{committed}", encoding="utf-8")
    with pytest.raises(
        BuildError, match=r"^docspecsite\.toml: toc_min_headings: Input should be greater than or equal to 0$"
    ):
        run_build(root, "main", tmp_path / "site", include_worktree=include_worktree, renderer=renderer_name)
    (root / ProjectConfig.CONFIG_FILE).write_text(f'adr-prefix = "DSS"\n{committed}', encoding="utf-8")
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", tmp_path / "site", include_worktree=include_worktree, renderer=renderer_name)
    assert "docspecsite.toml: adr-prefix: unknown setting" in _get_messages(recorded)
    (root / ProjectConfig.CONFIG_FILE).write_text(committed.replace("o/r", "o/worktree"), encoding="utf-8")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, include_worktree=include_worktree, renderer=renderer_name)
    page = read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.mod"))
    assert 'href="https://github.com/o/worktree/blob/' in page


def test_build_orders_adrs_by_configured_prefixes(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    edit_text(root / ProjectConfig.CONFIG_FILE, lambda text: f'external_adr_prefixes = ["PYRF"]\n{text}')
    for name in ("APP-0001-a.md", "PYRF-0001-b.md"):
        write_doc(root, f"architecture/decisions/{name}", "# ADR\n", decision="accepted", date="2026-11-18")
    make_commit(root, "add external ADR", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    llms = read_site_file(site_dir, "llms.txt")
    assert llms.index("PYRF-0001-b") < llms.index("APP-0001-a")


def test_build_from_ref_finds_code_in_repo_root(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    move_sample_package_to_root(root)
    sha = make_commit(root, "move code to the root", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    page = read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.mod"))
    assert f'href="https://github.com/o/r/blob/{sha}/sample/mod.py#L' in page


def test_build_default_parts(repo: HistoryRepo) -> None:
    root, _ = repo
    code_and_docs_builder = SiteBuilder(
        root, "main", include_worktree=False, vendor_dir=None, is_strict=False, parts=None, renderer=None
    )
    assert code_and_docs_builder.parts == {Part.DOCS, Part.CODE}
    assert code_and_docs_builder.docs.parts_label == "code+docs"
    (root / ProjectConfig.CONFIG_FILE).write_text("", encoding="utf-8")
    make_commit(root, "drop code_dirs", "2026-11-07T12:00:00+00:00")
    docs_only_builder = SiteBuilder(
        root, "main", include_worktree=False, vendor_dir=None, is_strict=False, parts=None, renderer=None
    )
    assert docs_only_builder.parts == {Part.DOCS}
    assert docs_only_builder.docs.parts_label == "docs"


def test_build_code_part_needs_code_dirs(history_repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = history_repo
    with pytest.raises(BuildError, match="code_dirs"):
        run_build(root, "main", tmp_path / "site", parts=frozenset({Part.CODE}))


def test_build_docs_only(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    write_doc(
        root,
        "meta/x.md",
        "# X doc\n\n[x](code:sample.mod.Thing)\n",
        title="X doc",
        code=["sample.mod"],
        components=["core"],
    )
    make_commit(root, "spec: add x", "2026-11-07T12:00:00+00:00")
    write_doc(root, "meta/x.md", "# X doc\n\n[x](code:sample.mod.Thing) again\n", title="X doc", code=["sample.mod"])
    old_sha = make_commit(root, "spec: edit x", "2026-11-08T12:00:00+00:00")
    write_doc(
        root,
        "meta/x.md",
        "# X doc\n\n[x](code:sample.mod.Thing) latest\n",
        title="X doc",
        code=["sample.mod"],
        components=["core"],
    )
    write_doc(
        root,
        "reference/index.md",
        "# Reference\n\n## Docs in this folder\n\n- [code/index.md](code/index.md) — Code.\n",
    )
    write_doc(
        root,
        "reference/code/index.md",
        "# Code reference\n\nSee [X](../../meta/x.md).\n",
        title="Code reference",
        tags=["x"],
        components=["core"],
    )
    write_doc(
        root,
        "meta/y.md",
        "# Y doc\n\nSee [the code](../reference/code/index.md).\n",
        related=["reference/code/index.md"],
    )
    make_commit(root, "spec: edit x again", "2026-11-09T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, parts=frozenset({Part.DOCS}), renderer=renderer_name)
    assert not (site_dir / "reference/code").exists()
    # A code: link without the code part is its text in code style.
    code_text_html = {
        SiteRendererName.INTERNAL: "<code>x</code>",
        SiteRendererName.SPHINX: '<code class="docutils literal notranslate"><span class="pre">x</span></code>',
    }[renderer_name]
    assert f"{code_text_html} latest" in read_site_file(site_dir, "meta/x.html")
    assert f"{code_text_html} again" in read_site_file(site_dir, f"meta/x/v/{shorten_sha(old_sha)}.html")
    assert "sample." not in read_site_file(site_dir, "components/core.html")
    assert "reference/code/" not in read_site_file(site_dir, "llms.txt")
    pages = list(site_dir.rglob("*.html"))
    y_page = read_site_file(site_dir, "meta/y.html")
    assert "the code" in y_page
    assert "Code reference" not in y_page  # neither the related list nor a link names the entry page
    assert "Code reference" not in read_site_file(site_dir, "meta/x.html")  # no backlink from the entry page
    for page in pages:
        for url in _LINK.findall(page.read_text(encoding="utf-8")):
            assert "reference/code/" not in url, (page, url)


def test_build_alternating_parts_reuses_cache(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    write_doc(root, "meta/x.md", "[t](code:sample.mod.Thing)\n", title="X doc", code=["sample.mod"])
    make_commit(root, "spec: add x", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    run_build(root, "main", site_dir, parts=frozenset({Part.DOCS}), renderer=SiteRendererName.INTERNAL)
    assert not [path for path in (site_dir / "reference/code").rglob("*") if path.is_file()]
    third_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(third_build, PageCountLabel.RENDERED) == 0


def test_build_alternating_parts_keeps_front_matter_cache(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the code-only site of this repo has no root page
        run_build(root, "main", site_dir, parts=frozenset({Part.CODE}), renderer=SiteRendererName.INTERNAL)

    def refuse(self: MarkdownText) -> FrontMatterSplit:
        raise AssertionError("front matter was split by markdown-it on a warm cache")

    monkeypatch.setattr(MarkdownText, "split_front_matter", refuse)
    third_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(third_build, PageCountLabel.RENDERED) == 0


def test_build_docs_only_ignores_broken_code(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renderer_name: SiteRendererName
):
    root, _ = repo

    def raise_in_load(root: object, config: object) -> None:
        raise CodeError("cannot locate Docs: lines of %s", "sample.mod")

    monkeypatch.setattr(Codebase, "load", raise_in_load)
    result = run_build(
        root,
        "main",
        tmp_path / "site",
        is_strict=True,
        parts=frozenset({Part.DOCS}),
        renderer=renderer_name,
    )
    assert not result.errors


def test_build_docs_only_no_source_url_start_warning(git_repo: Path, tmp_path: Path) -> None:
    (git_repo / ProjectConfig.CONFIG_FILE).write_text('code_dirs = ["src"]\n', encoding="utf-8")
    (git_repo / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    write_doc(git_repo, "a.md", "See [compose](../compose.yaml).\n")
    make_commit(git_repo, "set the config")
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        run_build(git_repo, "main", tmp_path / "site", parts=frozenset({Part.DOCS}))
    messages = [m.rpartition("source_url: ")[2] for m in _get_messages(recorded) if "source_url" in m]
    assert messages == ["links to repository files, such as ../compose.yaml, are plain text"]


def _add_code_only_docs(root: Path) -> str:
    """Commit the code reference entry page and a doc describing ``sample.mod``; return the commit's SHA hash."""
    write_doc(root, "reference/index.md", "# Reference\n\nReference.\n", title="Reference")
    write_doc(
        root,
        "reference/code/index.md",
        "# Code reference\n\n"
        "See [the module](code:sample.mod) and [X](../../meta/x.md#s).\n\n![Diagram](diagram.png)\n",
        title="Code reference",
        related=["meta/x.md"],
    )
    (root / "docs/reference/code/diagram.png").write_bytes(b"\x89PNG")
    write_doc(root, "meta/x.md", "# X doc\n\nX.\n", title="X doc", code=["sample.mod"])
    write_doc(root, "meta/y.md", "# Y doc\n\nSee [the code](../reference/code/index.md).\n", title="Y doc")
    return make_commit(root, "spec: add the code reference", "2026-11-07T12:00:00+00:00")


def _extract_docs_links(html: str) -> str:
    found = re.search(r'<div class="docs-links[^"]*">(.*?)</div>', html, re.DOTALL)
    assert found
    return found.group(1)


def test_build_code_only(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    head_sha = _add_code_only_docs(root)
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, parts=frozenset({Part.CODE}), renderer=renderer_name)
    files = {p.relative_to(site_dir).as_posix() for p in site_dir.rglob("*") if p.is_file()}
    # Each renderer's static files, and the search and general index pages of the sphinx renderer, are its own.
    renderer_files = {
        SiteRendererName.INTERNAL: {f for f in files if f.startswith("assets/")},
        SiteRendererName.SPHINX: {f for f in files if f.startswith("_static/")}
        | {"genindex.html", "search.html", "searchindex.js"},
    }[renderer_name]
    mod_page_path = _make_code_page_path(renderer_name, "sample.mod")
    assert files - renderer_files - {SiteWriter.MANIFEST_FILENAME} == {
        "reference/code/diagram.png",
        "index.html",
        "reference/code/index.html",
        _make_code_page_path(renderer_name, "sample"),
        _make_code_page_path(renderer_name, "sample.base"),
        mod_page_path,
    }
    root_page = read_site_file(site_dir, "index.html")
    assert re.search(r"<h1[^>]*>Code reference", root_page)
    assert f'href="{_make_code_page_path(renderer_name, "sample")}"' in root_page
    assert f'href="{mod_page_path}' in root_page
    assert 'href="reference/index.html"' not in root_page
    docs_blob_url = f"https://github.com/o/r/blob/{head_sha}/docs"
    assert f'href="{docs_blob_url}/meta/x.md#s"' in root_page
    assert 'src="reference/code/diagram.png"' in root_page
    entry = read_site_file(site_dir, "reference/code/index.html")
    assert 'src="diagram.png"' in entry
    related = extract_aside(entry, "related")
    assert f'<a href="{docs_blob_url}/meta/x.md">X doc</a>' in related
    backlinks = extract_aside(entry, "backlinks")
    assert f'<a href="{docs_blob_url}/meta/y.md">Y doc</a>' in backlinks
    mod = read_site_file(site_dir, mod_page_path)
    breadcrumb = mod.split('<nav class="breadcrumb">', 1)[1].split("</nav>", 1)[0]
    # The home doc, titled by its file name, and the reference index have no page in the code part: plain text.
    expected_breadcrumb_parts = {
        SiteRendererName.INTERNAL: (
            '\nindex<span class="sep">',
            '\nReference<span class="sep">',
            'href="index.html">Code reference</a>',
        ),
        SiteRendererName.SPHINX: (
            '<span>index</span><span class="sep">',
            '<span>Reference</span><span class="sep">',
            'href="../../index.html">Code reference</a>',
        ),
    }[renderer_name]
    for part in expected_breadcrumb_parts:
        assert part in breadcrumb, part
    assert '<span class="component">core</span>' in mod
    assert '<span class="status status-implemented">implemented</span>' in mod
    for page in ("index.html", "reference/code/index.html", mod_page_path):
        hrefs = _LINK.findall(read_site_file(site_dir, page))
        assert not [h for h in hrefs if "components/" in h or h.endswith("status.html")], page
    assert f'href="{docs_blob_url}/meta/vocabulary.md"' in _extract_docs_links(mod)
    assert f'<a href="{docs_blob_url}/meta/x.md">X doc</a>' in extract_aside(mod, "described-in")


def _add_docs_part_image_file(root: Path) -> None:
    (root / "docs/img").mkdir()
    (root / "docs/img/x.png").write_bytes(b"\x89PNG")


def _add_docs_part_image_symlink(root: Path) -> None:
    (root / "assets").mkdir()
    (root / "assets/x.png").write_bytes(b"\x89PNG")
    (root / "docs/img").mkdir()
    (root / "docs/img/x.png").symlink_to("../../assets/x.png")


def _add_docs_part_image_below_symlinked_dir(root: Path) -> None:
    (root / "assets").mkdir()
    (root / "assets/x.png").write_bytes(b"\x89PNG")
    (root / "docs/img").symlink_to("../assets", target_is_directory=True)


@pytest.mark.parametrize(
    "add_image",
    [_add_docs_part_image_file, _add_docs_part_image_symlink, _add_docs_part_image_below_symlinked_dir],
)
def test_build_code_only_links_to_docs_part_file_go_to_repo_host(
    repo: HistoryRepo, tmp_path: Path, add_image: Callable[[Path], None]
) -> None:
    root, _ = repo
    _add_code_only_docs(root)
    add_image(root)
    write_doc(root, "reference/code/index.md", "See [X](../../img/x.png).\n", title="Code reference")
    sha = make_commit(root, "spec: show an image of the docs part")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings():
        warnings.simplefilter("error", DocspecsiteWarning)
        run_build(root, "main", site_dir, parts=frozenset({Part.CODE}), is_strict=True)
    assert not (site_dir / "img/x.png").exists()
    page = read_site_file(site_dir, "reference/code/index.html")
    assert f'href="https://github.com/o/r/blob/{sha}/docs/img/x.png"' in page
    assert _NOT_FOUND_MARKER not in page


def test_build_code_only_links_to_worktree_new_docs_part_file_go_to_repo_host(
    repo: HistoryRepo, tmp_path: Path
) -> None:
    root, _ = repo
    head_sha = _add_code_only_docs(root)
    _add_docs_part_image_file(root)
    write_doc(root, "reference/code/index.md", "See [X](../../img/x.png).\n", title="Code reference")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings():
        warnings.simplefilter("error", DocspecsiteWarning)
        run_build(root, "main", site_dir, include_worktree=True, parts=frozenset({Part.CODE}), is_strict=True)
    assert not (site_dir / "img/x.png").exists()
    page = read_site_file(site_dir, "reference/code/index.html")
    assert f'href="https://github.com/o/r/blob/{head_sha}/docs/img/x.png"' in page
    assert _NOT_FOUND_MARKER not in page


def test_build_docs_only_links_to_code_part_file_go_to_repo_host(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    _add_code_only_docs(root)
    write_doc(root, "meta/z.md", "# Z doc\n\nSee [the diagram](../reference/code/diagram.png).\n", title="Z doc")
    sha = make_commit(root, "spec: link a file of the code part")
    site_dir = tmp_path / "site"
    with warnings.catch_warnings():
        warnings.simplefilter("error", DocspecsiteWarning)
        run_build(root, "main", site_dir, parts=frozenset({Part.DOCS}), is_strict=True, renderer=renderer_name)
    assert not (site_dir / "reference/code/diagram.png").exists()
    page = read_site_file(site_dir, "meta/z.html")
    assert f'href="https://github.com/o/r/blob/{sha}/docs/reference/code/diagram.png"' in page
    assert _NOT_FOUND_MARKER not in page


def test_build_code_only_without_entry_page(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning, match="no code reference entry page docs/reference/code/index.md"):
        run_build(root, "main", site_dir, parts=frozenset({Part.CODE}), renderer=renderer_name)
    assert (site_dir / _make_code_page_path(renderer_name, "sample.mod")).is_file()
    assert not (site_dir / "index.html").exists()


def test_build_code_only_without_source_url(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    edit_text(
        root / ProjectConfig.CONFIG_FILE, lambda text: text.replace('source_url = "https://github.com/o/r"\n', "")
    )
    _add_code_only_docs(root)
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning, match="no source_url"):
        run_build(root, "main", site_dir, parts=frozenset({Part.CODE}), renderer=renderer_name)
    mod = read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.mod"))
    docs_links = _extract_docs_links(mod)
    assert "meta/vocabulary.md" in docs_links
    assert "<a" not in docs_links
    described = extract_aside(mod, "described-in")
    assert "meta/x.md" in described
    assert "<a" not in described
    entry = read_site_file(site_dir, "reference/code/index.html")
    assert "and X.</p>" in entry
    assert "meta/x.md" not in entry
    backlinks = extract_aside(entry, "backlinks")
    assert "meta/y.md" in backlinks
    assert "<a" not in backlinks


def test_build_code_only_worktree_new_doc(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    head_sha = _add_code_only_docs(root)
    write_doc(root, "meta/new.md", "See [the code](../reference/code/index.md).\n", title="New doc")
    edit_text(
        root / "tools/sample/src/sample/mod.py",
        lambda text: text.replace("Docs: meta/vocabulary.md\n", "Docs: meta/vocabulary.md\nDocs: meta/new.md\n", 1),
    )
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, include_worktree=True, parts=frozenset({Part.CODE}), renderer=renderer_name)
    docs_links = _extract_docs_links(read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.mod")))
    assert f'href="https://github.com/o/r/blob/{head_sha}/docs/meta/vocabulary.md"' in docs_links
    new_item = docs_links.split("meta/new.md", 1)[0].rsplit("<li>", 1)[1]
    assert "<a" not in new_item
    backlinks = extract_aside(read_site_file(site_dir, "reference/code/index.html"), "backlinks")
    assert f'<a href="https://github.com/o/r/blob/{head_sha}/docs/meta/y.md">Y doc</a>' in backlinks
    new_backlink = backlinks.split("meta/new.md", 1)[0].rsplit("<li>", 1)[1]
    assert "<a" not in new_backlink


@pytest.mark.parametrize(
    "parts", [pytest.param(None, id="whole site"), pytest.param(frozenset({Part.CODE}), id="code only")]
)
def test_build_docs_line_that_leads_to_no_doc_is_its_path_as_text(
    repo: HistoryRepo, tmp_path: Path, parts: frozenset[Part] | None
):
    root, _ = repo
    edit_text(
        root / "tools/sample/src/sample/mod.py",
        lambda text: text.replace(
            "Docs: meta/vocabulary.md\n", "Docs: meta/missing.md\nDocs: meta/vocabulary.md#stages\n", 1
        ),
    )
    _add_code_only_docs(root)
    site_dir = tmp_path / "site"
    with warnings.catch_warnings():
        warnings.simplefilter("error", DocspecsiteWarning)
        run_build(root, "main", site_dir, parts=parts, renderer=SiteRendererName.INTERNAL)
    docs_links = _extract_docs_links(read_site_file(site_dir, "reference/code/sample.mod.html"))
    assert "<li>meta/missing.md</li>" in docs_links
    assert "<li>meta/vocabulary.md</li>" in docs_links
    assert "<a" not in docs_links
    assert "marker" not in docs_links


def test_build_doc_with_byte_order_mark(repo: HistoryRepo, tmp_path: Path) -> None:
    root, _ = repo
    file = write_doc(root, "meta/a.md", "Saved with a BOM.\n", title="Doc with a BOM")
    edit_text(file, lambda text: f"\ufeff{text}")
    make_commit(root, "spec: a with a BOM", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    page = read_site_file(site_dir, "meta/a.html")
    assert "<h1>Doc with a BOM</h1>" in page
    assert "title: Doc with a BOM" not in page


def test_build_leaves_out_unsafe_symlinks_in_code_dirs(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    pkg = root / "tools/sample/src/sample"
    (pkg / "absolute").symlink_to("/usr/share")
    (pkg / "outside").symlink_to("../../../../docs")
    make_commit(root, "add symlinks", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    with pytest.warns(DocspecsiteWarning) as recorded:
        run_build(root, "main", site_dir, renderer=renderer_name)
    messages = _get_messages(recorded)
    for name in ("absolute", "outside"):
        assert (
            f"tools/sample/src/sample/{name}: symlink to an absolute path or out of the code directories, left out"
            in messages
        )
    assert (site_dir / _make_code_page_path(renderer_name, "sample.mod")).is_file()


def test_code_at_ref_ignores_export_attributes(repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName):
    root, _ = repo
    pkg = root / "tools/sample/src/sample"
    (pkg / "stamp.py").write_text('"""Stamp $Format:%H$."""\n', encoding="utf-8")
    (root / ".gitattributes").write_text(
        "tools/sample/src/sample/base.py export-ignore\ntools/sample/src/sample/stamp.py export-subst\n",
        encoding="utf-8",
    )
    make_commit(root, "add attributes", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=renderer_name)
    assert (site_dir / _make_code_page_path(renderer_name, "sample.base")).is_file()
    assert "$Format:%H$" in read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.stamp"))


def test_build_reads_tree_once(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renderer_name: SiteRendererName
):
    root, _ = repo
    calls: list[str] = []
    for name in ("read_tree", "list_worktree_files"):
        original = getattr(Git, name)

        def count_call(self: Git, *args: Any, _name: str = name, _original: Any = original) -> Any:
            calls.append(_name)
            return _original(self, *args)

        monkeypatch.setattr(Git, name, count_call)
    run_build(root, "main", tmp_path / "site", include_worktree=True, renderer=renderer_name)
    assert sorted(calls) == ["list_worktree_files", "read_tree"]


def test_build_worktree_reads_symlinked_image_through_link(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    (root / "static").mkdir()
    (root / "static/flow.png").write_bytes(b"old")
    (root / "docs/guides").mkdir(exist_ok=True)
    (root / "docs/guides/flow.png").symlink_to("../../static/flow.png")
    make_commit(root, "add a symlinked image", "2026-11-07T12:00:00+00:00")
    (root / "static/flow.png").write_bytes(b"changed")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, include_worktree=True, renderer=renderer_name)
    assert (site_dir / "guides/flow.png").read_bytes() == b"changed"


def test_cached_rebuild_does_not_parse_markdown(
    repo: HistoryRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = repo
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)

    def refuse(self: MarkdownText) -> FrontMatterSplit:
        raise AssertionError("front matter was split by markdown-it on a warm cache")

    monkeypatch.setattr(MarkdownText, "split_front_matter", refuse)
    second_build = run_build(root, "main", site_dir, renderer=SiteRendererName.INTERNAL)
    assert find_page_count(second_build, PageCountLabel.RENDERED) == 0


def _find_site_files(site_dir: Path, path: str) -> list[str]:
    """Return the site files at or below a path relative to ``docs/``, the pages of a doc at it included."""
    stem = path.removesuffix(".md")
    return sorted(
        site_path
        for file in site_dir.rglob("*")
        if file.is_file()
        and (
            (site_path := file.relative_to(site_dir).as_posix()) in (path, f"{stem}.html")
            or site_path.startswith((f"{path}/", f"{stem}/"))
        )
    )


def _list_version_ids(site_dir: Path, path: str) -> set[str]:
    return {file.stem for file in (site_dir / path / "v").glob("*.html") if not file.name.endswith(".diff.html")}


@pytest.mark.parametrize(
    ("symlink_path", "files"),
    [
        ("guides/notes.md", {"docs/guides/notes.md": "/srv/notes/setup.md"}),
        ("guides/notes.md", {"docs/guides/notes.md": "../../../notes.md"}),
        (
            "guides/notes.md",
            {"docs/guides/notes.md": "out-notes.md", "docs/guides/out-notes.md": "/srv/notes/setup.md"},
        ),
        ("guides/flow.png", {"docs/guides/flow.png": "/srv/img/flow.png"}),
        ("shared", {"docs/shared": "../../shared"}),
        ("guides/old.md", {"docs/guides/old.md": "gone"}),
        ("guides/old", {"docs/guides/old": "gone"}),
        ("guides/old.png", {"docs/guides/old.png": "gone"}),
        ("guides/old.md", {"docs/guides/old.md": "other-old.md", "docs/guides/other-old.md": "gone.md"}),
        ("guides/old.png", {"docs/guides/old.png": "old.png"}),
    ],
)
@pytest.mark.parametrize("include_worktree", [False, True])
def test_build_leaves_out_symlinks_out_of_repo_or_to_nothing(
    git_repo: Path, tmp_path: Path, symlink_path: str, files: Mapping[str, str], *, include_worktree: bool
) -> None:
    add_files(git_repo, files)
    make_commit(git_repo, "add symlinks", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir, include_worktree=include_worktree)
    assert _find_site_files(site_dir, symlink_path) == []
    assert _LEFT_OUT_SYMLINK.format(f"docs/{symlink_path}") in messages


@pytest.mark.parametrize(
    ("symlink_path", "files", "expected_site_files"),
    [
        ("guides/alias.md", {"docs/guides/alias.md": "setup.md"}, []),
        ("guides/setup-copy", {"docs/guides/setup-copy": "setup.md"}, []),
        ("guides/setup.png", {"docs/guides/setup.png": "setup.md"}, []),
        (
            "reference/shared.md",
            {"docs/reference/shared.md": "../../vendor/shared.md", "vendor/shared.md": b"# Shared\n"},
            [],
        ),
        ("howto", {"docs/howto": "guides"}, []),
        (
            "shared",
            {
                "docs/shared": "../vendor/shared",
                "vendor/shared/img/flow.png": b"png",
                "vendor/shared/img/notes.md": b"# Notes\n",
            },
            ["shared/img/flow.png"],
        ),
    ],
)
def test_build_gives_symlinks_to_docs_no_pages(
    git_repo: Path, tmp_path: Path, symlink_path: str, files: Mapping[str, bytes | str], expected_site_files: list[str]
) -> None:
    write_doc(git_repo, "guides/setup.md", "Setup.\n")
    add_files(git_repo, files)
    make_commit(git_repo, "add symlinks", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, symlink_path) == expected_site_files
    assert build_result.errors == ()
    assert not [m for m in messages if f"docs/{symlink_path}" in m]


@pytest.mark.parametrize(
    ("symlink_path", "files", "site_path", "source_path"),
    [
        (
            "guides/flow.png",
            {"docs/guides/flow.png": "../../static/flow.png", "static/flow.png": b"static"},
            "guides/flow.png",
            "static/flow.png",
        ),
        (
            "guides/alias.md",
            {"docs/guides/alias.md": "flow.png", "docs/guides/flow.png": b"image"},
            "guides/alias.md",
            "docs/guides/flow.png",
        ),
        (
            "guides/flow.png",
            {
                "docs/guides/flow.png": "../../static/current.png",
                "static/current.png": "flow.png",
                "static/flow.png": b"static",
            },
            "guides/flow.png",
            "static/flow.png",
        ),
        ("img", {"docs/img": "../static/img", "static/img/flow.png": b"img"}, "img/flow.png", "static/img/flow.png"),
    ],
)
def test_build_copies_what_allowed_symlink_leads_to(
    git_repo: Path,
    tmp_path: Path,
    symlink_path: str,
    files: Mapping[str, bytes | str],
    site_path: str,
    source_path: str,
) -> None:
    add_files(git_repo, files)
    make_commit(git_repo, "add symlinks", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert (site_dir / site_path).read_bytes() == (git_repo / source_path).read_bytes()
    assert not [path for path in _find_site_files(site_dir, symlink_path) if path.endswith(".html")]
    assert not [m for m in messages if f"docs/{symlink_path}" in m]


def test_build_leaves_out_docs_inside_symlinked_directory(git_repo: Path, tmp_path: Path) -> None:
    add_files(
        git_repo,
        {
            "vendor/shared/index.md": b"# Shared\n",
            "vendor/shared/notes.md": b"# Notes\n",
            "vendor/shared/diagram.png": b"diagram",
            "docs/shared": "../vendor/shared",
        },
    )
    make_commit(git_repo, "add a symlinked directory", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, "shared") == ["shared/diagram.png"]
    assert (site_dir / "shared/diagram.png").read_bytes() == b"diagram"
    assert build_result.errors == ()
    assert not [m for m in messages if "docs/shared" in m]


def test_build_leaves_out_symlink_to_doc_inside_symlinked_directory(git_repo: Path, tmp_path: Path) -> None:
    add_files(
        git_repo,
        {
            "vendor/notes.md": b"# Notes\n",
            "static/img/flow.png": b"flow",
            "static/img/notes": "../../vendor/notes.md",
            "docs/img": "../static/img",
        },
    )
    make_commit(git_repo, "add a symlinked directory", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, "img") == ["img/flow.png"]
    assert build_result.errors == ()
    assert not [m for m in messages if "docs/img" in m]


def test_build_follows_symlink_inside_symlinked_directory(git_repo: Path, tmp_path: Path) -> None:
    add_files(
        git_repo,
        {
            "static/logo.png": b"logo",
            "static/img/flow.png": b"flow",
            "static/img/logo.png": "../logo.png",
            "docs/img": "../static/img",
        },
    )
    make_commit(git_repo, "add a symlinked directory", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert (site_dir / "img/flow.png").read_bytes() == b"flow"
    assert (site_dir / "img/logo.png").read_bytes() == b"logo"
    assert not [m for m in messages if "docs/img" in m]


@pytest.mark.parametrize("target", ["/srv/logo.png", "gone.png"])
def test_build_leaves_out_broken_symlink_inside_symlinked_directory(
    git_repo: Path, tmp_path: Path, target: str
) -> None:
    add_files(git_repo, {"static/img/flow.png": b"flow", "static/img/logo.png": target, "docs/img": "../static/img"})
    make_commit(git_repo, "add a symlinked directory", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert (site_dir / "img/flow.png").read_bytes() == b"flow"
    assert not (site_dir / "img/logo.png").exists()
    assert [m for m in messages if "docs/img" in m] == [_LEFT_OUT_SYMLINK.format("docs/img/logo.png")]


def test_build_keeps_versions_in_which_doc_was_file(git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName):
    write_doc(git_repo, "guides/install.md", "# Install\n")
    add_files(git_repo, {"docs/guides/setup.md": "install.md"})
    symlink_sha = make_commit(git_repo, "add a symlink", "2026-11-02T12:00:00+00:00")
    (git_repo / "docs/guides/setup.md").unlink()
    write_doc(git_repo, "guides/setup.md", "# Setup\n")
    file_sha = make_commit(git_repo, "replace the symlink", "2026-11-03T12:00:00+00:00")
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nChanged.\n")
    changed_sha = make_commit(git_repo, "change setup", "2026-11-04T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, renderer=renderer_name)
    assert _list_version_ids(site_dir, "guides/setup") == {shorten_sha(file_sha), shorten_sha(changed_sha)}
    assert shorten_sha(symlink_sha) not in read_site_file(site_dir, "guides/setup.html")


def test_build_gives_doc_replaced_by_symlink_no_pages(git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName):
    write_doc(git_repo, "guides/install.md", "# Install\n")
    write_doc(git_repo, "guides/setup.md", "# Setup\n")
    make_commit(git_repo, "add setup", "2026-11-02T12:00:00+00:00")
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nChanged.\n")
    make_commit(git_repo, "change setup", "2026-11-03T12:00:00+00:00")
    (git_repo / "docs/guides/setup.md").unlink()
    add_files(git_repo, {"docs/guides/setup.md": "install.md"})
    make_commit(git_repo, "replace setup by a symlink", "2026-11-04T12:00:00+00:00")
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, renderer=renderer_name)
    assert _find_site_files(site_dir, "guides/setup.md") == []


def test_build_worktree_shows_symlink_replaced_by_file_as_new_doc(
    git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName
):
    write_doc(git_repo, "guides/setup.md", "# Setup\n")
    add_files(git_repo, {"docs/guides/alias.md": "setup.md"})
    make_commit(git_repo, "add a symlink", "2026-11-02T12:00:00+00:00")
    (git_repo / "docs/guides/alias.md").unlink()
    write_doc(git_repo, "guides/alias.md", "# Alias\n")
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, include_worktree=True, renderer=renderer_name)
    assert _list_version_ids(site_dir, "guides/alias") == {"worktree"}


def test_build_worktree_has_no_working_copy_of_doc_replaced_by_symlink(
    git_repo: Path, tmp_path: Path, renderer_name: SiteRendererName
):
    write_doc(git_repo, "guides/install.md", "# Install\n")
    write_doc(git_repo, "guides/setup.md", "# Setup\n")
    first_sha = make_commit(git_repo, "add setup", "2026-11-02T12:00:00+00:00")
    write_doc(git_repo, "guides/setup.md", "# Setup\n\nChanged.\n")
    second_sha = make_commit(git_repo, "change setup", "2026-11-03T12:00:00+00:00")
    (git_repo / "docs/guides/setup.md").unlink()
    add_files(git_repo, {"docs/guides/setup.md": "install.md"})
    site_dir = tmp_path / "site"
    run_build(git_repo, "main", site_dir, include_worktree=True, renderer=renderer_name)
    assert _list_version_ids(site_dir, "guides/setup") == {shorten_sha(first_sha), shorten_sha(second_sha)}


@pytest.mark.parametrize(
    ("symlink_path", "target", "missing_path"),
    [
        ("guides/flow.png", "../../static/gone.png", "static/gone.png"),
        ("img", "../static/img", "static/img/flow.png"),
    ],
)
def test_build_leaves_out_symlink_whose_target_revision_lacks(
    git_repo: Path, tmp_path: Path, symlink_path: str, target: str, missing_path: str
) -> None:
    add_files(git_repo, {f"docs/{symlink_path}": target})
    make_commit(git_repo, "add a symlink", "2026-11-02T12:00:00+00:00")
    add_files(git_repo, {missing_path: b"not committed"})
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, symlink_path) == []
    assert _LEFT_OUT_SYMLINK.format(f"docs/{symlink_path}") in messages


def test_build_worktree_leaves_out_symlinked_image_whose_target_git_ignores(git_repo: Path, tmp_path: Path) -> None:
    add_files(git_repo, {".gitignore": b"build/\n", "docs/guides/flow.png": "../../build/flow.png"})
    make_commit(git_repo, "add a symlink", "2026-11-02T12:00:00+00:00")
    add_files(git_repo, {"build/flow.png": b"ignored"})
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir, include_worktree=True)
    assert not (site_dir / "guides/flow.png").exists()
    assert _LEFT_OUT_SYMLINK.format("docs/guides/flow.png") in messages


def test_build_shows_link_to_left_out_symlink_as_not_found(git_repo: Path, tmp_path: Path) -> None:
    add_files(git_repo, {"docs/guides/flow.png": "/srv/img/flow.png"})
    write_doc(git_repo, "guides/setup.md", "See [the flow](flow.png).\n")
    make_commit(git_repo, "add a symlink", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_and_record(git_repo, site_dir)
    page = read_site_file(site_dir, "guides/setup.html")
    assert f"the flow{_NOT_FOUND_MARKER}" in page
    assert 'href="flow.png"' not in page


def test_build_stops_at_symlink_back_to_docs(git_repo: Path, tmp_path: Path) -> None:
    add_files(
        git_repo,
        {"vendor/shared/logo.png": b"logo", "vendor/shared/back": "../../docs", "docs/shared": "../vendor/shared"},
    )
    make_commit(git_repo, "add a loop", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, "shared") == ["shared/logo.png"]
    assert [m for m in messages if "docs/shared" in m] == [_LEFT_OUT_SYMLINK.format("docs/shared/back")]


@pytest.mark.parametrize("target", ["img/flow.png", "missing.md", "../../src/pkg/gone.py"])
def test_build_marks_link_to_missing_target_as_not_found(git_repo: Path, tmp_path: Path, target: str) -> None:
    write_doc(git_repo, "meta/x.md", f"See [the target]({target}).\n")
    sha = make_commit(git_repo, "add x", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    page = read_site_file(site_dir, "meta/x.html")
    assert f"the target{_NOT_FOUND_MARKER}" in page
    assert f'href="{target}"' not in page
    assert f"docs/meta/x.md@{shorten_sha(sha)}: unresolvable link: {target}" in messages


def test_build_marks_old_link_to_renamed_file_as_not_found(git_repo: Path, tmp_path: Path) -> None:
    add_files(git_repo, {"src/pkg/old.py": b"OLD = 1\n"})
    write_doc(git_repo, "meta/x.md", "See [old](../../src/pkg/old.py).\n")
    old_sha = make_commit(git_repo, "add x", "2026-11-02T12:00:00+00:00")
    run_git(git_repo, "mv", "src/pkg/old.py", "src/pkg/new.py")
    write_doc(git_repo, "meta/x.md", "See [new](../../src/pkg/new.py).\n")
    make_commit(git_repo, "rename old", "2026-11-03T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_and_record(git_repo, site_dir)
    assert f"old{_NOT_FOUND_MARKER}" in read_site_file(site_dir, f"meta/x/v/{shorten_sha(old_sha)}.html")


def test_build_marks_link_to_symlinked_doc_as_not_found(git_repo: Path, tmp_path: Path) -> None:
    write_doc(git_repo, "guides/setup.md", "Setup.\n")
    add_files(git_repo, {"docs/guides/alias.md": "setup.md"})
    write_doc(git_repo, "guides/usage.md", "See [the alias](alias.md).\n")
    sha = make_commit(git_repo, "add a symlinked doc", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    page = read_site_file(site_dir, "guides/usage.html")
    assert f"the alias{_NOT_FOUND_MARKER}" in page
    assert f"docs/guides/usage.md@{shorten_sha(sha)}: unresolvable link: alias.md" in messages


def test_build_worktree_does_not_find_uncommitted_doc_template(git_repo: Path, tmp_path: Path) -> None:
    write_doc(git_repo, "meta/templates/note.md", "Template.\n")
    edit_text(git_repo / "docs/meta/index.md", lambda text: text + "\nSee [the note](templates/note.md).\n")
    site_dir = tmp_path / "site"
    build_and_record(git_repo, site_dir, include_worktree=True)
    assert f"the note{_NOT_FOUND_MARKER}" in read_site_file(site_dir, "meta/index/v/worktree.html")


def test_worktree_build_no_source_link_for_changed_code(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    head_sha = run_git(root, "rev-parse", "HEAD")
    package_dir = root / "tools/sample/src/sample"
    (package_dir / "new.py").write_text('"""New module."""\n\nNEW = 1\n', encoding="utf-8")
    edit_text(package_dir / "mod.py", lambda text: text + "\nCHANGED = 1\n")
    site_dir = tmp_path / "site"
    run_build(root, "main", site_dir, include_worktree=True, renderer=renderer_name)
    for module in ("sample.new", "sample.mod"):
        assert "/blob/" not in read_site_file(site_dir, _make_code_page_path(renderer_name, module)), module
    base_page = read_site_file(site_dir, _make_code_page_path(renderer_name, "sample.base"))
    assert f"https://github.com/o/r/blob/{head_sha}/tools/sample/src/sample/base.py#L" in base_page


@pytest.mark.parametrize("include_worktree", [False, True])
def test_symlinked_code_dir_source_links_use_target_path(
    repo: HistoryRepo, tmp_path: Path, *, include_worktree: bool
) -> None:
    root, _ = repo
    add_files(
        root,
        {
            "lib/python/other/__init__.py": b'"""Other package."""\n',
            "lib/python/other/mod.py": b'"""Other module."""\n\n\ndef f() -> None:\n    """Go."""\n',
            "tools/linked/src": "../../lib/python",
        },
    )
    head_sha = make_commit(root, "add a symlinked code directory", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(
        root, site_dir, include_worktree=include_worktree, renderer=SiteRendererName.INTERNAL
    )
    assert build_result.failed_count == 0
    assert not [message for message in messages if "tools/linked" in message], messages
    other_page = read_site_file(site_dir, "reference/code/other.mod.html")
    assert f"https://github.com/o/r/blob/{head_sha}/lib/python/other/mod.py#L" in other_page
    assert "tools/linked/src/other" not in other_page
    sample_page = read_site_file(site_dir, "reference/code/sample.mod.html")
    assert f"https://github.com/o/r/blob/{head_sha}/tools/sample/src/sample/mod.py#L" in sample_page


def test_symlinked_code_dir_inside_another_code_dir_is_followed(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    edit_text(
        root / "docspecsite.toml",
        lambda text: text.replace('code_dirs = ["tools/*/src"]', 'code_dirs = ["tools/*/src", "tools/sample/src/ext"]'),
    )
    add_files(
        root,
        {
            "tools/sample/src/vendor/other/__init__.py": b'"""Other package."""\n',
            "tools/sample/src/ext": "vendor",
        },
    )
    head_sha = make_commit(root, "add a symlinked code directory inside another", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, _ = build_and_record(root, site_dir, renderer=renderer_name)
    assert build_result.failed_count == 0
    other_page = read_site_file(site_dir, _make_code_page_path(renderer_name, "other"))
    assert f"https://github.com/o/r/blob/{head_sha}/tools/sample/src/vendor/other/__init__.py" in other_page


def test_symlinked_code_dir_whose_link_text_passes_another_symlink_is_followed_quietly(
    repo: HistoryRepo, tmp_path: Path, renderer_name: SiteRendererName
):
    root, _ = repo
    edit_text(
        root / "docspecsite.toml",
        lambda text: text.replace('code_dirs = ["tools/*/src"]', 'code_dirs = ["tools/*/src", "tools/sample/src/ext"]'),
    )
    add_files(
        root,
        {
            "lib/python/other/__init__.py": b'"""Other package."""\n',
            "lib/alias": "python",
            "tools/sample/src/ext": "../../../lib/alias",
        },
    )
    make_commit(root, "add a code directory symlink through another symlink", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(root, site_dir, renderer=renderer_name)
    assert build_result.failed_count == 0
    assert [message for message in messages if "ext" in message] == []
    assert (site_dir / _make_code_page_path(renderer_name, "other")).is_file()


@pytest.mark.parametrize("include_worktree", [False, True])
def test_symlinked_code_dir_to_file_left_out_with_warning(
    repo: HistoryRepo, tmp_path: Path, *, include_worktree: bool
) -> None:
    root, _ = repo
    add_files(root, {"tools/linked/src": "../../README.md", "README.md": b"Readme.\n"})
    make_commit(root, "add a code directory symlink to a file", "2026-11-07T12:00:00+00:00")
    build_result, messages = build_and_record(root, tmp_path / "site", include_worktree=include_worktree)
    assert [message for message in messages if "tools/linked" in message] == [
        "tools/linked/src: symlink to a file, not a directory; left out"
    ]
    assert build_result.failed_count == 0


@pytest.mark.parametrize("include_worktree", [False, True])
@pytest.mark.parametrize("target", ["/usr/lib", "../../../outside", "../../nowhere"])
def test_symlinked_code_dir_out_of_repo_left_out_with_warning(
    repo: HistoryRepo, tmp_path: Path, target: str, renderer_name: SiteRendererName, *, include_worktree: bool
):
    root, _ = repo
    add_files(root, {"tools/linked/src": target})
    make_commit(root, "add a code directory symlink that leads nowhere usable", "2026-11-07T12:00:00+00:00")
    site_dir = tmp_path / "site"
    build_result, messages = build_and_record(root, site_dir, include_worktree=include_worktree, renderer=renderer_name)
    linked_messages = [message for message in messages if "tools/linked" in message]
    assert linked_messages == [_LEFT_OUT_SYMLINK.format("tools/linked/src")]
    assert build_result.failed_count == 0
    assert (site_dir / _make_code_page_path(renderer_name, "sample.mod")).is_file()


def test_build_leaves_out_non_utf8_name_inside_symlinked_directory(git_repo: Path, tmp_path: Path) -> None:
    add_files(
        git_repo,
        {"static/img/flow.png": b"flow", os.fsdecode(b"static/img/caf\xe9.png"): b"cafe", "docs/img": "../static/img"},
    )
    make_commit(git_repo, "add a symlinked directory", "2026-11-02T12:00:00+00:00")
    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert _find_site_files(site_dir, "img") == ["img/flow.png"]
    non_utf8_path = os.fsdecode(b"docs/img/caf\xe9.png")
    non_utf8_warning = f"{non_utf8_path}: name is not valid UTF-8, which breaks links to the rendered page; left out"
    assert [m for m in messages if "docs/img" in m] == [non_utf8_warning]
