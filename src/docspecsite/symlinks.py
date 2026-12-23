"""What a symlink in the repo leads to: one rule for the check and the build.

Docs: behavior/doc-symlinks.md#how-a-symlink-is-followed
Docs: architecture/history.md
"""

import os
import posixpath
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from typing import ClassVar, Protocol, assert_never

from .docs import DOC_SUFFIX
from .git import TreeEntry
from .urls import list_ancestor_directories

CODE_DIR_TO_FILE_REASON = "symlink to a file, not a directory"

DOCS_SYMLINK_RULE = "a symlink under docs/ may only lead to a file in the repo that is not a .md file"

LEFT_OUT_SYMLINK_REASON = "symlink to an absolute path, outside the repo or to a missing file"


class SymlinkKind(StrEnum):
    """What a symlink leads to at the end of its chain, which alone decides how it is treated."""

    NOTHING = "nothing"
    DOC = "a doc"
    DIRECTORY = "a directory"
    OTHER_FILE = "another file"


class RepoFiles(Protocol):
    """The files of the repo where symlinks are looked up, by repo-relative POSIX path (empty for the root).

    No method follows a symlink: each looks at the entry at the path itself.
    """

    def is_symlink(self, path: str) -> bool:
        """Return whether the entry at a path is a symlink.

        Args:
            path: Path of an existing entry.
        """
        ...

    def read_link(self, path: str) -> str:
        """Return the target a symlink stores, as written.

        Args:
            path: Path of a symlink.
        """
        ...

    def is_dir(self, path: str) -> bool:
        """Return whether the entry at a path is a directory (not a symlink to one).

        Args:
            path: Path of any entry; a missing one is no directory.
        """
        ...

    def exists(self, path: str) -> bool:
        """Return whether a file, directory or symlink stands at a path.

        Args:
            path: Path to look up; the directories it lies in are real directories, not symlinks.
        """
        ...


@dataclass(frozen=True)
class DiskFiles:
    """The files of a working tree on disk; only paths inside the repo are read, and no symlink is followed."""

    root: Path
    """Root directory of the repo."""

    def is_symlink(self, path: str) -> bool:
        """Return whether the entry at a path is a symlink."""
        return (self.root / path).is_symlink()

    def read_link(self, path: str) -> str:
        """Return the target a symlink stores."""
        return str((self.root / path).readlink())

    def is_dir(self, path: str) -> bool:
        """Return whether the entry at a path is a directory."""
        return (self.root / path).is_dir(follow_symlinks=False)

    def exists(self, path: str) -> bool:
        """Return whether anything stands at a path."""
        return (self.root / path).exists(follow_symlinks=False)


@dataclass(frozen=True)
class TreeFiles:
    """The files of a revision's tree; the target a symlink stores is the contents of its blob."""

    tree: Mapping[str, TreeEntry]
    """Every file of the revision (symlinks included), by repo path; directories are the paths' parents."""

    read_blobs: Callable[[Iterable[str]], Mapping[str, bytes]]
    """The reader of blob contents by blob SHA hash, such as ``Git.read_blobs``."""

    @cached_property
    def _dir_paths(self) -> set[str]:
        """The repo paths of the directories that hold a file of the tree. The root is always there."""
        return {"", *(directory for path in self.tree for directory in list_ancestor_directories(path))}

    def is_symlink(self, path: str) -> bool:
        """Return whether the entry at a path is a symlink."""
        return path in self.tree and self.tree[path].is_symlink

    def read_link(self, path: str) -> str:
        """Return the target a symlink stores."""
        blob_sha = self.tree[path].blob_sha
        return os.fsdecode(self.read_blobs([blob_sha])[blob_sha])

    def is_dir(self, path: str) -> bool:
        """Return whether the entry at a path is a directory that holds a file of the tree."""
        return path in self._dir_paths

    def exists(self, path: str) -> bool:
        """Return whether a file of the tree, or a directory holding one, stands at a path."""
        return path in self.tree or self.is_dir(path)


@dataclass(frozen=True)
class SymlinkTarget:
    """What a path leads to after its symlinks are followed."""

    kind: SymlinkKind
    """What stands at the end of the chain."""

    path: str | None
    """Repo path at the end of the chain (``.`` for the root), or None when the chain leads to nothing."""

    @property
    def is_allowed_in_docs(self) -> bool:
        """Whether a symlink under ``docs/`` may lead here.

        Docs: behavior/doc-symlinks.md#requirements
        """
        return self.kind is SymlinkKind.OTHER_FILE

    @property
    def found_path(self) -> str:
        """The repo path at the end of a chain that leads to a doc, directory or other file.

        Raises:
            ValueError: The chain leads to nothing.
        """
        if self.path is None:
            raise ValueError("a symlink chain that leads to nothing has no path")
        return self.path

    def get_code_dir_left_out_reason(self) -> str | None:
        """Return why a code directory that is a symlink leading here is left out, or None when it leads to a directory.

        Docs: behavior/commands/index.md#input-that-cannot-be-used
        """
        match self.kind:
            case SymlinkKind.NOTHING:
                return LEFT_OUT_SYMLINK_REASON
            case SymlinkKind.DIRECTORY:
                return None
            case SymlinkKind.DOC | SymlinkKind.OTHER_FILE:
                return CODE_DIR_TO_FILE_REASON
            case _:
                assert_never(self.kind)


@dataclass(frozen=True)
class SymlinkFollower:
    """The rule for what a symlink leads to: its chain is followed while every step is a relative path inside the repo.

    Docs: behavior/doc-symlinks.md#how-a-symlink-is-followed
    Docs: architecture/history.md#following-a-symlink
    """

    MAX_FOLLOWED_SYMLINKS: ClassVar[int] = 40
    """Symlinks followed for one path, as many as Linux follows, so that symlinks that point to each other end."""

    files: RepoFiles
    """Where the targets are looked up: the working tree or a revision's tree."""

    def follow(self, path: str) -> SymlinkTarget:
        """Return what a path leads to, following every symlink on the way, also in the directories it lies in.

        A chain that leaves the repo, has an absolute target or does not end leads to nothing, as a missing target
        does.

        Args:
            path: Repo path, usually of a symlink.
        """
        missing_target = SymlinkTarget(SymlinkKind.NOTHING, None)
        real_path = ""
        followed_count = 0
        remaining_parts = path.split("/")[::-1]  # the next part is the last one
        while remaining_parts:
            part = remaining_parts.pop()
            if part in ("", "."):
                continue
            if not self.files.is_dir(real_path):
                return missing_target
            if part == "..":
                if not real_path:
                    return missing_target
                real_path = posixpath.dirname(real_path)
                continue
            candidate = posixpath.join(real_path, part)
            if not self.files.exists(candidate):
                return missing_target
            if not self.files.is_symlink(candidate):
                real_path = candidate
                continue
            link_text = self.files.read_link(candidate)
            followed_count += 1
            if posixpath.isabs(link_text) or followed_count > self.MAX_FOLLOWED_SYMLINKS:
                return missing_target
            # A relative target starts in the symlink's directory, where real_path still is, and its parts come before
            # the rest of the path.
            remaining_parts.extend(link_text.split("/")[::-1])
        if self.files.is_dir(real_path):
            return SymlinkTarget(SymlinkKind.DIRECTORY, real_path or ".")
        return SymlinkTarget(SymlinkKind.DOC if real_path.endswith(DOC_SUFFIX) else SymlinkKind.OTHER_FILE, real_path)
