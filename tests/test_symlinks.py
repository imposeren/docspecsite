from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from conftest import add_files, build_and_record, init_git_repo, make_commit, write_doc

from docspecsite.check import Checker
from docspecsite.cli import main
from docspecsite.git import Git
from docspecsite.symlinks import (
    DiskFiles,
    RepoFiles,
    SymlinkFollower,
    SymlinkKind,
    SymlinkTarget,
    TreeFiles,
)

type LoadFiles = Callable[[Mapping[str, str], Mapping[str, str]], SymlinkFollower]
"""Make a repo from files (path to text) and symlinks (path to link text); return a follower over it."""


@pytest.fixture(params=["disk", "tree"])
def load_files(request: pytest.FixtureRequest, tmp_path: Path) -> LoadFiles:
    root = tmp_path / "repo"
    root.mkdir()
    # Files outside the repo exist, so a follower that looked there would find them.
    (tmp_path / "srv").mkdir()
    (tmp_path / "srv/setup.md").write_text("outside", encoding="utf-8")

    def load(files: Mapping[str, str], links: Mapping[str, str]) -> SymlinkFollower:
        file_contents = {path: text.encode() for path, text in {"README.md": "root", **files}.items()}
        add_files(root, {**file_contents, **links})
        repo_files: RepoFiles
        if request.param == "disk":
            repo_files = DiskFiles(root)
        else:
            init_git_repo(root)
            git = Git(root)
            repo_files = TreeFiles(git.read_tree(make_commit(root, "init")), git.read_blobs)
        return SymlinkFollower(repo_files)

    return load


def test_out_of_repo(load_files: LoadFiles) -> None:
    follower = load_files({}, {"docs/guides/notes.md": "/srv/notes/setup.md", "docs/up.md": "../../srv/setup.md"})
    assert follower.follow("docs/guides/notes.md") == SymlinkTarget(SymlinkKind.NOTHING, None)
    assert follower.follow("docs/up.md") == SymlinkTarget(SymlinkKind.NOTHING, None)


def test_nothing(load_files: LoadFiles) -> None:
    follower = load_files({"docs/guides/setup.md": ""}, {"docs/guides/old.md": "gone.md", "docs/deep": "setup.md/x"})
    assert follower.follow("docs/guides/old.md") == SymlinkTarget(SymlinkKind.NOTHING, None)
    assert follower.follow("docs/deep") == SymlinkTarget(SymlinkKind.NOTHING, None)


def test_doc_inside_docs(load_files: LoadFiles) -> None:
    follower = load_files({"docs/guides/setup.md": ""}, {"docs/guides/alias.md": "setup.md"})
    assert follower.follow("docs/guides/alias.md") == SymlinkTarget(SymlinkKind.DOC, "docs/guides/setup.md")


def test_follow_finds_doc_outside_docs(load_files: LoadFiles):
    follower = load_files({"vendor/shared.md": ""}, {"docs/reference/shared.md": "../../vendor/shared.md"})
    assert follower.follow("docs/reference/shared.md") == SymlinkTarget(SymlinkKind.DOC, "vendor/shared.md")


def test_follow_finds_directory(load_files: LoadFiles):
    follower = load_files({"assets/img/logo.png": "png"}, {"docs/img": "../assets/img", "docs/root": ".."})
    assert follower.follow("docs/img") == SymlinkTarget(SymlinkKind.DIRECTORY, "assets/img")
    root_target = follower.follow("docs/root")
    assert root_target == SymlinkTarget(SymlinkKind.DIRECTORY, ".")


def test_other_file(load_files: LoadFiles) -> None:
    follower = load_files({"assets/logo.png": "png"}, {"docs/logo.png": "../assets/logo.png"})
    assert follower.follow("docs/logo.png") == SymlinkTarget(SymlinkKind.OTHER_FILE, "assets/logo.png")


def test_kind_comes_from_target_not_name(load_files: LoadFiles) -> None:
    follower = load_files(
        {"assets/notes.txt": "", "vendor/notes.md": ""},
        {"docs/a.md": "../assets/notes.txt", "docs/b.txt": "../vendor/notes.md"},
    )
    assert follower.follow("docs/a.md").kind is SymlinkKind.OTHER_FILE
    assert follower.follow("docs/b.txt").kind is SymlinkKind.DOC


def test_chain_inside_repo(load_files: LoadFiles) -> None:
    follower = load_files(
        {"vendor/real/shared.md": ""},
        {"docs/alias.md": "../vendor/link.md", "vendor/link.md": "dir/shared.md", "vendor/dir": "real"},
    )
    assert follower.follow("docs/alias.md") == SymlinkTarget(SymlinkKind.DOC, "vendor/real/shared.md")


def test_chain_that_leaves_repo(load_files: LoadFiles) -> None:
    follower = load_files({}, {"docs/alias.md": "../vendor/link.md", "vendor/link.md": "../../srv/setup.md"})
    assert follower.follow("docs/alias.md") == SymlinkTarget(SymlinkKind.NOTHING, None)


def test_chain_to_absolute_target(load_files: LoadFiles) -> None:
    follower = load_files({}, {"docs/alias.md": "../vendor/link.md", "vendor/link.md": "/srv/setup.md"})
    assert follower.follow("docs/alias.md") == SymlinkTarget(SymlinkKind.NOTHING, None)


@pytest.mark.parametrize(
    ("links", "path"),
    [
        pytest.param({"docs/self.md": "self.md"}, "docs/self.md", id="one symlink"),
        pytest.param({"docs/a.md": "b.md", "docs/b.md": "a.md"}, "docs/a.md", id="two symlinks"),
    ],
)
def test_loop_leads_to_nothing(load_files: LoadFiles, links: Mapping[str, str], path: str):
    follower = load_files({}, links)
    assert follower.follow(path) == SymlinkTarget(SymlinkKind.NOTHING, None)


def test_symlink_passed_twice_is_no_loop(load_files: LoadFiles):
    follower = load_files(
        {"static/v2/flow.png": ""},
        {
            "docs/logo.png": "../static/current/logo.png",
            "static/current": "v2",
            "static/v2/logo.png": "../current/flow.png",
        },
    )
    target = follower.follow("docs/logo.png")
    assert target == SymlinkTarget(SymlinkKind.OTHER_FILE, "static/v2/flow.png")


def test_follow_reads_below_symlinked_directory(load_files: LoadFiles) -> None:
    follower = load_files({"assets/img/logo.png": ""}, {"docs/img": "../assets/img", "assets/img/old.png": "gone.png"})
    assert follower.follow("docs/img/logo.png") == SymlinkTarget(SymlinkKind.OTHER_FILE, "assets/img/logo.png")
    assert follower.follow("docs/img/old.png") == SymlinkTarget(SymlinkKind.NOTHING, None)


@pytest.mark.parametrize(
    ("symlink_doc_path", "target"),
    [
        pytest.param("guides/alias.md", "setup.md", id="a doc"),
        pytest.param("img", "../static/img", id="a directory"),
        pytest.param("guides/flow.png", "/srv/img/flow.png", id="an absolute path"),
        pytest.param("guides/old.png", "gone.png", id="a missing path"),
        pytest.param("guides/a.png", "b.png", id="a symlink that points back"),
    ],
)
def test_disallowed_symlink_is_one_problem_and_left_out_of_site(
    git_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], symlink_doc_path: str, target: str
):
    write_doc(git_repo, "guides/setup.md", "# Setup\n")
    add_files(
        git_repo, {"static/img/logo.png": b"logo", "docs/guides/b.png": "a.png", f"docs/{symlink_doc_path}": target}
    )
    make_commit(git_repo, "add a symlink")

    [problem] = [
        p for p in Checker(git_repo).run() if p.path == symlink_doc_path or p.path.startswith(f"{symlink_doc_path}/")
    ]
    assert str(problem) == (
        f'docs/{symlink_doc_path}: symlink to "{target}": a symlink under docs/ may only lead to a file in the repo '
        "that is not a .md file\n"
        "  hint: link to the doc in the text instead, move the file to the symlink's place and put a symlink "
        "at the file's old place, or remove the symlink"
    )

    list_exit_code = main(["--repo", str(git_repo), "list"])
    assert list_exit_code == 0
    listing = capsys.readouterr().out
    assert "guides/setup.md" in listing
    assert symlink_doc_path not in listing
    backlinks_exit_code = main(["--repo", str(git_repo), "backlinks", f"docs/{symlink_doc_path}"])
    assert backlinks_exit_code == 2
    assert capsys.readouterr().err == f"not a doc: docs/{symlink_doc_path}\n"

    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    # Without the suffix, the pattern also finds the pages a doc at the path would have.
    assert list(site_dir.glob(f"{symlink_doc_path.removesuffix('.md')}*")) == []
    assert [message for message in messages if f"docs/{symlink_doc_path}" in message] == [
        (
            f"docs/{symlink_doc_path}: a symlink under docs/ may only lead to a file in the repo "
            "that is not a .md file; left out"
        )
    ]


@pytest.mark.parametrize(
    ("symlink_doc_path", "target", "file_repo_path"),
    [
        ("guides/alias.md", "flow.png", "docs/guides/flow.png"),
        ("guides/logo.png", "../../static/current.png", "static/logo.png"),
    ],
)
def test_symlink_to_another_file_is_allowed_and_site_gets_file(
    git_repo: Path, tmp_path: Path, symlink_doc_path: str, target: str, file_repo_path: str
):
    add_files(
        git_repo, {file_repo_path: b"image", "static/current.png": "logo.png", f"docs/{symlink_doc_path}": target}
    )
    make_commit(git_repo, "add a symlink")

    problems = [p for p in Checker(git_repo).run() if p.path == symlink_doc_path]
    assert problems == []

    site_dir = tmp_path / "site"
    _, messages = build_and_record(git_repo, site_dir)
    assert (site_dir / symlink_doc_path).read_bytes() == b"image"
    assert [message for message in messages if f"docs/{symlink_doc_path}" in message] == []
