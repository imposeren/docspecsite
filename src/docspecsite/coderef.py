"""The project's code as the docs see it.

It knows which dotted paths exist and where they are shown.

Docs: architecture/docs-tooling.md
"""

import builtins
import keyword
import posixpath
import re
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar, Self, assert_never

import griffe

from .codeindex import CodeIndex, CodeKind, CodeTarget
from .config import CodeReferenceSettings, InheritedMembers, ProjectConfig
from .errors import DocspecsiteError
from .links import parse_code_target
from .markdown import Link, MarkdownText
from .roles import RoleName, RoleRef
from .symlinks import DiskFiles, SymlinkFollower

DOCS_LINE = re.compile(r"^\s*Docs:\s*(\S+)\s*$")


class CodeError(DocspecsiteError):
    """Error for code that cannot be read for the docs, naming its source file in the ``file`` attribute when known."""

    file: str | None
    """See :meth:`__init__`."""

    def __init__(self, message: str, *values: object, file: str | None = None) -> None:
        """Hold a message template, its values and the source file the error is about.

        Args:
            message: Static ``%``-style template that never changes between occurrences, so error trackers group by
                it.
            *values: Values filled into the template with ``str()``; with none, the template is the message as is.
            file: Repo-relative path of the source file the error is about; None when unknown.
        """
        super().__init__(message, *values)
        self.file = file


@dataclass(frozen=True)
class Package:
    """Python package found in one of the code directories, with its directory and the code directory holding it."""

    name: str
    """The package's import name."""

    package_dir: Path
    """The package directory."""

    repo_code_dir: str
    """The code directory containing it, relative to the repo root (POSIX); ``.`` for the root.

    For a code directory that is a symlink, the directory it leads to.
    """


@dataclass(frozen=True)
class UnusableInput:
    """Input in the code directories that the code reference cannot use, and leaves out.

    Docs: behavior/commands/index.md#input-that-cannot-be-used
    """

    path: str
    """Repo path of the file or directory left out."""

    reason: str
    """Why it cannot be used, as the check's problem and the build's warning give it."""


@dataclass(frozen=True)
class FoundPackages:
    """The packages found in the code directories, and what in them is left out."""

    packages: tuple[Package, ...]
    """The packages that can be loaded, by code directory and then by name."""

    left_out: tuple[UnusableInput, ...]
    """The package directories and code directories left out, with the reason for each."""


UNKNOWN_ROLE_TARGET_WARNING = "unknown code element in the docstring of %s: %s"
"""The build's warning about a role in a docstring that names no shown code element: a ``%``-style template of the
element whose docstring holds it and the role's content."""

CODE_LINK_IN_DOCSTRING_MESSAGE = "code: link in a docstring; docstrings refer to code with roles"
"""The code check's problem for a ``code:`` link in a docstring.

Docs: behavior/commands/check.md#what-the-check-reports
"""


def make_several_matches_message(target: str, matches: Sequence[str]) -> str:
    """Return the warning about a role whose target matches several elements, as the code check and the site give it.

    Args:
        target: The role's target as written, without ``~``.
        matches: The dotted paths of the elements it matches, in the order they are named.
    """
    quoted_matches = ", ".join(f'"{match}"' for match in matches)
    return f'more than one code element for "{target}": {quoted_matches}'


class FindingKind(StrEnum):
    """What is wrong with a role or ``code:`` link of a docstring."""

    NOT_FOUND = "not found"
    """It is a role that names no code element the code reference shows."""

    SEVERAL_MATCHES = "several matches"
    """It is a role whose target matches several code elements by the end of their dotted paths."""

    CODE_LINK = "code link"
    """It is a ``code:`` link, which docstrings do not use: they refer to code with roles."""

    @property
    def is_warning(self) -> bool:
        """Whether the code check reports a finding of this kind as a warning rather than a problem."""
        return self is FindingKind.SEVERAL_MATCHES


@dataclass(frozen=True)
class ReferenceFinding:
    """Role or ``code:`` link of a docstring that the code check reports, with its place in the source.

    That is a role that names no single code element, or any ``code:`` link.
    """

    text: str
    """The reference as written, such as `` :meth:`nope` `` or ``code:a.b``."""

    file: str
    """Repo-relative path of the source file."""

    line_number: int
    """Line of the reference in the source file, from 1."""

    kind: FindingKind = FindingKind.NOT_FOUND
    """What is wrong with it."""

    matches: tuple[str, ...] = ()
    """The dotted paths of the elements a target with several matches matches, sorted; empty for the other kinds."""

    target: str | None = None
    """The role's target as written, without ``~``, for a target with several matches; the dotted path after the
    scheme for a ``code:`` link, empty when there is none; None for a role that is not found."""

    @property
    def message(self) -> str:
        """The code check's message about the finding; for several matches, also the site's warning."""
        match self.kind:
            case FindingKind.NOT_FOUND:
                return f'unknown code element: "{self.text}"'
            case FindingKind.SEVERAL_MATCHES:
                return make_several_matches_message(self.target or "", self.matches)
            case FindingKind.CODE_LINK:
                return CODE_LINK_IN_DOCSTRING_MESSAGE
            case _:
                assert_never(self.kind)

    @property
    def hint(self) -> str | None:
        """How to fix the finding, for a ``code:`` link: the role to write in its place; None for the other kinds.

        Docs: behavior/commands/check.md#what-the-check-reports
        """
        if self.kind is not FindingKind.CODE_LINK:
            return None
        if not self.target:
            return "write a role that names the code element, or remove the link"
        return f'write it as a role, such as ":obj:`{self.target}`"'


@dataclass(frozen=True)
class DocsLine:
    """``Docs:`` line of a docstring, with its place in the source."""

    target: str
    """Doc path relative to ``docs/``, with an optional ``#anchor``."""

    file: str
    """Repo-relative path of the source file."""

    line_number: int
    """Line of the ``Docs:`` line in the source file, from 1."""


def get_definition(obj: griffe.Object | griffe.Alias) -> griffe.Object:
    """Return the object that defines a member: the member itself, or the definition an inherited member stands for.

    Args:
        obj: Module or member of the loaded code; an alias is one of the inherited members
            :meth:`Codebase.iter_members` gives, or a member of one.
    """
    return obj.final_target if isinstance(obj, griffe.Alias) else obj


def split_docs_lines(text: str) -> tuple[list[str], str]:
    """Split a docstring into the targets of its ``Docs:`` lines and the remaining text.

    Args:
        text: Docstring text (cleaned, as griffe gives it); a ``Docs:`` line is one holding only ``Docs: <target>``.

    Returns:
        The targets and the text without the ``Docs:`` lines.
    """
    targets: list[str] = []
    kept: list[str] = []
    for line in text.splitlines(keepends=True):
        match = DOCS_LINE.match(line)
        if match:
            targets.append(match.group(1))
        else:
            kept.append(line)
    return targets, "".join(kept).rstrip("\n") + "\n" if kept and targets else "".join(kept)


def extract_summary_line(docstring: str) -> str:
    """Return the first line of a docstring without its ``Docs:`` lines, stripped; empty for a docstring without text.

    Args:
        docstring: Docstring text, cleaned.
    """
    _, text = split_docs_lines(docstring)
    return text.strip().split("\n", 1)[0]


@dataclass(frozen=True)
class RoleLookup:
    """What looking up the target of a docstring's role finds."""

    matches: tuple[str, ...]
    """Full dotted paths of the code elements found, in the index's order; empty when none is found."""

    is_other_package: bool = False
    """Whether the target, found nowhere, is another package's name or a name built into Python: plain text."""

    @property
    def dotted_path(self) -> str | None:
        """The element the role leads to: the first match; None when none is found."""
        return self.matches[0] if self.matches else None

    @property
    def has_several_matches(self) -> bool:
        """Whether the target matches several elements, which is warned about."""
        return len(self.matches) > 1


@dataclass(frozen=True)
class CodeLinkTarget:
    """What a docstring's Python role or ``code:`` link refers to, as the codebase finds it.

    A ``code:`` link in a docstring is not looked up: docstrings refer to code with roles only.
    """

    role: RoleRef | None
    """What the role says; None for a ``code:`` link."""

    lookup: RoleLookup
    """What the codebase finds for the role; nothing for a ``code:`` link."""

    code_target: str | None = None
    """The dotted path after the scheme of a ``code:`` link, empty when there is none; None for a role."""

    @property
    def dotted_path(self) -> str | None:
        """Full dotted path of the code element the role leads to; None when it leads to none."""
        return self.lookup.dotted_path

    @property
    def is_not_found(self) -> bool:
        """Whether the link is a role naming no element the code reference shows, which gets the "gone" marker."""
        return self.role is not None and not self.lookup.matches and not self.lookup.is_other_package

    @property
    def finding_kind(self) -> FindingKind | None:
        """What the code check finds wrong with the link; None for a role to one element or one that is plain text."""
        if self.role is None:
            return FindingKind.CODE_LINK
        if self.lookup.has_several_matches:
            return FindingKind.SEVERAL_MATCHES
        if self.is_not_found:
            return FindingKind.NOT_FOUND
        return None


@dataclass(frozen=True)
class ParsedDocstring:
    """Docstring as the code reference pages show it: its ``Docs:`` targets and its Google-style sections."""

    # Constants
    TABLE_TITLES: ClassVar[Mapping[griffe.DocstringSectionKind, str]] = MappingProxyType[
        griffe.DocstringSectionKind, str
    ](
        {
            griffe.DocstringSectionKind.parameters: "Parameters",
            griffe.DocstringSectionKind.other_parameters: "Other parameters",
            griffe.DocstringSectionKind.type_parameters: "Type parameters",
            griffe.DocstringSectionKind.returns: "Returns",
            griffe.DocstringSectionKind.yields: "Yields",
            griffe.DocstringSectionKind.receives: "Receives",
            griffe.DocstringSectionKind.raises: "Raises",
            griffe.DocstringSectionKind.warns: "Warns",
            griffe.DocstringSectionKind.attributes: "Attributes",
            griffe.DocstringSectionKind.functions: "Functions",
            griffe.DocstringSectionKind.classes: "Classes",
            griffe.DocstringSectionKind.type_aliases: "Type aliases",
            griffe.DocstringSectionKind.modules: "Modules",
        }
    )
    """Headings of the docstring sections shown as tables, by section kind."""

    # Fields
    docs_targets: tuple[str, ...]
    """Targets of the ``Docs:`` lines, doc paths relative to ``docs/`` with an optional ``#anchor``."""

    sections: tuple[griffe.DocstringSection, ...]
    """The sections of the rest of the docstring, in source order."""

    @classmethod
    def parse(cls, obj: griffe.Object | griffe.Alias) -> Self:
        """Split the docstring of an object into its ``Docs:`` targets and its sections; no docstring gives neither.

        Args:
            obj: Module or member whose docstring is parsed; its parent context lets griffe parse the sections.
        """
        if obj.docstring is None:
            return cls((), ())
        targets, text = split_docs_lines(obj.docstring.value)
        return cls(
            tuple(targets),
            tuple(griffe.parse_google(griffe.Docstring(text, parent=get_definition(obj)), warnings=False)),
        )

    @classmethod
    def get_table_items(cls, section: griffe.DocstringSection) -> list[griffe.DocstringElement] | None:
        """Return the items of a section shown as a table (parameters, returns and similar), or None for a text section.

        Args:
            section: Section from griffe's Google-style parse of a docstring.
        """
        section_value: object = section.value
        if section.kind not in cls.TABLE_TITLES or not isinstance(section_value, list):
            return None
        return [item for item in section_value if isinstance(item, griffe.DocstringElement)]

    @staticmethod
    def is_examples(section: griffe.DocstringSection) -> bool:
        """Return whether a section is an Examples section, whose code parts are shown as ``pycon`` blocks.

        Args:
            section: Section from griffe's Google-style parse of a docstring.
        """
        return section.kind is griffe.DocstringSectionKind.examples

    @classmethod
    def get_section_title(cls, section: griffe.DocstringSection) -> str:
        """Return the heading of a text section: its own title, else "Examples" for an Examples section, else empty.

        Args:
            section: Section from griffe's Google-style parse of a docstring that is not shown as a table.
        """
        return section.title or ("Examples" if cls.is_examples(section) else "")

    @staticmethod
    def get_section_text(section: griffe.DocstringSection) -> str:
        """Return the Markdown of a text section; examples become ``pycon`` code blocks between their prose.

        Args:
            section: Section from griffe's Google-style parse of a docstring that is not shown as a table.
        """
        section_value: object = section.value
        if isinstance(section_value, griffe.DocstringAdmonition | griffe.DocstringDeprecated):
            return section_value.description
        if ParsedDocstring.is_examples(section) and isinstance(section_value, list):
            parts: list[str] = []
            for item in section_value:
                if isinstance(item, tuple) and len(item) == 2:
                    part_kind, part = item
                    is_code = part_kind is griffe.DocstringSectionKind.examples
                    parts.append(f"```pycon\n{part}\n```" if is_code else str(part))
            return "\n\n".join(parts)
        return str(section_value)

    def iter_texts(self) -> Iterator[str]:
        """Return the Markdown texts the code reference renders, in source order: text sections and table cells."""
        for section in self.sections:
            items = self.get_table_items(section)
            if items is None:
                yield self.get_section_text(section)
            else:
                yield from (item.description for item in items)


class Codebase:
    """The project's code as docspecsite sees it.

    Its public modules, the repository paths of their packages, the index of ``code:`` link targets and the ``Docs:``
    lines of its docstrings.
    """

    # Constants
    BUILTIN_CONSTANTS = frozenset({"None", "True", "False"})
    """Names built into Python that are keywords, so not names of the ``builtins`` module."""

    INIT_SUFFIX = ".__init__"
    """End of a role target that stands for how a class is constructed."""

    INVALID_PACKAGE_NAME_REASON = 'directory name "{name}" is not a valid Python package name'

    TYPE_ALIAS_ANNOTATIONS = frozenset({"TypeAlias", "typing.TypeAlias", "typing_extensions.TypeAlias"})
    """Annotations, as written, that make module data a type alias, as sphinx-autoapi reads them."""

    OPENING_QUOTES = re.compile(r'^\s*[A-Za-z]{0,2}("""|\'\'\'|"|\')')
    """Opening quotes of a docstring (group 1), with its prefix and the indentation before it."""

    # Loaded code
    inherited_members: InheritedMembers
    """Which inherited members are elements of the classes that inherit them (``inherited_members``)."""

    index: CodeIndex
    """The ``code:`` link targets: every module and public member, by dotted path, with its kind."""

    left_out: tuple[UnusableInput, ...]
    """The input in the code directories that was not loaded, with the reason for each."""

    modules: list[griffe.Module]
    """The loaded modules, sorted by path."""

    packages_by_name: dict[str, Package]
    """The packages the modules were loaded from, by package name."""

    # Read sources
    source_lines_by_file: dict[Path, list[str]]
    """Lines of the source files read so far, by file, so that each file is read once."""

    def __init__(
        self,
        modules: list[griffe.Module],
        packages: Sequence[Package],
        left_out: Sequence[UnusableInput] = (),
        inherited_members: InheritedMembers = CodeReferenceSettings.DEFAULT_INHERITED_MEMBERS,
    ) -> None:
        """Index the loaded modules.

        Args:
            modules: Loaded modules to index; their public members become code elements, sorted by path.
            packages: Packages the modules were loaded from; used to find the file defining an object.
            left_out: Input in the code directories that was not loaded, for the check and the build to report.
            inherited_members: Which inherited members become elements at the inheriting class's path.
        """
        self.modules = sorted(modules, key=lambda m: m.path)
        self.packages_by_name = {p.name: p for p in packages}
        self.left_out = tuple(left_out)
        self.inherited_members = inherited_members
        self.source_lines_by_file = {}
        targets: dict[str, CodeTarget] = {}
        for module in self.modules:
            targets[module.path] = CodeTarget(module.path, None)
            for member in self.walk(module):
                targets[member.path] = CodeTarget(module.path, member.path, self.derive_kind(member))
        self.index = MappingProxyType(targets)

    @classmethod
    def derive_kind(cls, member: griffe.Object | griffe.Alias) -> CodeKind:
        """Return the kind of a member of a module or class, as Sphinx's Python domain counts it for roles.

        A ``type`` statement and module data annotated as ``TypeAlias`` are type aliases, as sphinx-autoapi documents
        them.

        Args:
            member: Public member of a loaded module or class, not a module; an inherited member is of the kind of its
                definition, in the class that inherits it.

        Raises:
            CodeError: The member is of a kind no role names.
        """
        definition = get_definition(member)
        if isinstance(definition, griffe.Class):
            return CodeKind.CLASS
        if isinstance(definition, griffe.TypeAlias):
            return CodeKind.TYPE_ALIAS
        parent = member.parent
        is_in_class = parent is not None and parent.is_class
        if isinstance(definition, griffe.Function):
            return CodeKind.METHOD if is_in_class else CodeKind.FUNCTION
        if isinstance(definition, griffe.Attribute):
            if "property" in definition.labels:
                return CodeKind.PROPERTY
            if is_in_class:
                return CodeKind.ATTRIBUTE
            is_type_alias = str(definition.annotation) in cls.TYPE_ALIAS_ANNOTATIONS
            return CodeKind.TYPE_ALIAS if is_type_alias else CodeKind.DATA
        raise CodeError("code element of an unknown kind: %s", member.path)

    @classmethod
    def load(cls, root: Path, config: ProjectConfig) -> Codebase:
        """Load the code of the packages in the code directories, without importing or running it.

        Docstrings are parsed as Google style. All packages share one collection, so aliases across packages resolve.
        What :meth:`find_packages` leaves out is in the codebase's ``left_out`` attribute.

        Args:
            root: Directory holding the code: the repository root, or the code extracted from the ref.
            config: Settings whose :attr:`~docspecsite.config.ProjectConfig.code_dirs` globs are expanded under ``root``
                to find the packages.

        Raises:
            CodeError: A package's code cannot be loaded, such as code that is not valid UTF-8, or a package name is
                found in more than one code directory.
            griffe.GriffeError: griffe cannot load a package.
        """
        found = cls.find_packages(root, config)
        collection = griffe.ModulesCollection()
        modules: list[griffe.Module] = []
        for package in found.packages:
            try:
                loaded = griffe.load(
                    package.name,
                    search_paths=[package.package_dir.parent],
                    docstring_parser="google",
                    allow_inspection=False,
                    resolve_aliases=True,
                    modules_collection=collection,
                    try_relative_path=False,
                )
            except ValueError as error:  # also UnicodeDecodeError, for code that is not valid UTF-8
                raise CodeError("cannot load the code of package %s: %s", package.name, error) from error
            if isinstance(loaded, griffe.Module):
                modules.extend(cls.iter_modules(loaded))
        return cls(modules, found.packages, found.left_out, config.code_reference.inherited_members)

    @classmethod
    def find_packages(cls, root: Path, config: ProjectConfig) -> FoundPackages:
        """Return the packages of the code directories: each ``<code dir>/<pkg>/`` directory with an ``__init__.py``.

        A ``.`` entry of :attr:`~docspecsite.config.ProjectConfig.code_dirs` is the root itself. A code directory
        that is a symlink is followed under ``root``, where the code is read, and the directory it leads to is its
        packages' code directory; one that leads to an absolute path, out of ``root`` or to nothing is left out. A
        package directory whose name Python cannot import is left out too; only these top-level names are checked.

        Docs: behavior/commands/index.md#input-that-cannot-be-used
        Docs: behavior/commands/build.md#what-the-build-does

        Args:
            root: Directory holding the code: the repository root, or the code extracted from the ref.
            config: Settings whose :attr:`~docspecsite.config.ProjectConfig.code_dirs` globs are expanded under
                ``root``.

        Raises:
            CodeError: A package name is found in more than one code directory.
        """
        root = root.resolve()
        real_code_dirs, left_out = cls._resolve_code_dirs(root, config)
        packages: list[Package] = []
        for repo_code_dir in real_code_dirs:
            found = cls._find_dir_packages(root, repo_code_dir)
            packages.extend(found.packages)
            left_out.extend(found.left_out)
        cls._check_unique_package_names(packages)
        return FoundPackages(tuple(packages), tuple(left_out))

    @classmethod
    def _resolve_code_dirs(cls, root: Path, config: ProjectConfig) -> tuple[Collection[str], list[UnusableInput]]:
        """Return the real directories the code directories are, and the code directories left out.

        A code directory that is a symlink is followed under ``root`` and stands for the directory it leads to.

        Args:
            root: The resolved directory holding the code, where the code directory globs are expanded.
            config: Settings whose :attr:`~docspecsite.config.ProjectConfig.code_dirs` globs are expanded and whose
                :meth:`~docspecsite.config.ProjectConfig.is_code_dir` decides which matches are code directories.

        Returns:
            The repo paths (POSIX, ``.`` for the root) of the real code directories, each once, in the order of the
            sorted matches; and the symlinked code directories left out, with the reason for each.
        """
        follower = SymlinkFollower(DiskFiles(root))
        candidates: set[Path] = set()
        for code_dir_glob in config.code_dirs:
            candidates.update([root] if code_dir_glob == "." else root.glob(code_dir_glob))
        real_code_dirs: dict[str, None] = {}  # repo paths of the directories the code directories are, each once
        left_out: list[UnusableInput] = []
        for code_dir in sorted(candidates):
            repo_code_dir = code_dir.relative_to(root).as_posix()
            if not config.is_code_dir(repo_code_dir):
                continue
            if follower.files.is_symlink(repo_code_dir):
                target = follower.follow(repo_code_dir)
                reason = target.get_code_dir_left_out_reason()
                if reason is None:
                    real_code_dirs[target.found_path] = None
                else:
                    left_out.append(UnusableInput(repo_code_dir, reason))
            elif code_dir.is_dir():
                real_code_dirs[repo_code_dir] = None
        return real_code_dirs.keys(), left_out

    @classmethod
    def _find_dir_packages(cls, root: Path, repo_code_dir: str) -> FoundPackages:
        """Return the packages of one real code directory, by name, and the package directories left out.

        A package directory whose name Python cannot import is left out.

        Args:
            root: The resolved directory holding the code.
            repo_code_dir: Repo path (POSIX, ``.`` for the root) of the code directory, a real directory under
                ``root``.
        """
        packages: list[Package] = []
        left_out: list[UnusableInput] = []
        for package_dir in sorted((root / repo_code_dir).iterdir()):
            if not (package_dir.is_dir() and (package_dir / "__init__.py").is_file()):
                continue
            if cls.is_package_name(package_dir.name):
                packages.append(Package(package_dir.name, package_dir, repo_code_dir))
            else:
                left_out.append(
                    UnusableInput(
                        posixpath.normpath(posixpath.join(repo_code_dir, package_dir.name)),
                        cls.INVALID_PACKAGE_NAME_REASON.format(name=package_dir.name),
                    )
                )
        return FoundPackages(tuple(packages), tuple(left_out))

    @staticmethod
    def _check_unique_package_names(packages: Sequence[Package]) -> None:
        """Check that no package name is found in more than one code directory.

        Args:
            packages: The packages found, in code directory order.

        Raises:
            CodeError: A package name is found in more than one code directory; the first such name in sorted order
                is named.
        """
        # Repo paths of the code directories holding each package name, in code directory order.
        code_dirs_by_name: dict[str, list[str]] = {}
        for package in packages:
            code_dirs_by_name.setdefault(package.name, []).append(package.repo_code_dir)
        for name, repo_code_dirs in sorted(code_dirs_by_name.items()):
            if len(repo_code_dirs) > 1:
                raise CodeError("package %s is in more than one code directory: %s", name, ", ".join(repo_code_dirs))

    @staticmethod
    def is_package_name(name: str) -> bool:
        """Return whether Python can import a directory name as a package: an identifier that is not a keyword.

        Args:
            name: Name of a package directory.
        """
        return name.isidentifier() and not keyword.iskeyword(name)

    @classmethod
    def iter_modules(cls, module: griffe.Module) -> Iterator[griffe.Module]:
        """Return a module and its public submodules, recursively.

        Args:
            module: Loaded package or module, yielded first; submodules whose name starts with ``_`` are skipped with
                their subtrees.
        """
        yield module
        for name, member in module.members.items():
            if isinstance(member, griffe.Module) and not name.startswith("_"):
                yield from cls.iter_modules(member)

    @staticmethod
    def is_public(name: str, obj: griffe.Object | griffe.Alias) -> bool:
        """Return whether a member is shown: public names, and ``__init__`` when documented.

        Args:
            name: Name of the member in its parent; decides public versus private.
            obj: The member itself; only its docstring is read, for ``__init__``.
        """
        if name == "__init__":
            return obj.docstring is not None
        return not name.startswith("_")

    def iter_members(self, obj: griffe.Object | griffe.Alias) -> Iterator[griffe.Object | griffe.Alias]:
        """Return the public members of a class or module, leaving out imports and submodules.

        A class's own members come first, in definition order. With :attr:`inherited_members` set to
        ``"project"``, the public members a class inherits follow, each as an alias at the class's path: those of its
        base classes in the loaded packages, the nearest base first and each base's in definition order, since the
        bases of other packages are never loaded.

        Docs: behavior/code-reference.md#requirements

        Args:
            obj: Class or module whose members are listed; an inherited class lists the members of its definition,
                each at the inheriting class's path.
        """
        for name, member in obj.members.items():
            # A member of an inherited class is an alias of the definition's member; any other alias is an import.
            is_import = isinstance(member, griffe.Alias) and not isinstance(obj, griffe.Alias)
            if is_import or member.is_module or not self.is_public(name, member):
                continue
            yield member
        if obj.is_class and self.inherited_members is InheritedMembers.PROJECT:
            yield from (member for name, member in self.list_inherited_members(obj) if self.is_public(name, member))

    @staticmethod
    def list_inherited_members(class_: griffe.Object | griffe.Alias) -> list[tuple[str, griffe.Alias]]:
        """Return the members a class inherits from its loaded base classes, by name, the nearest base first.

        Args:
            class_: Class whose members not defined by itself are listed, each as griffe's alias at its path.
        """
        definition = get_definition(class_)
        if not isinstance(definition, griffe.Class):
            return []
        inherited = class_.inherited_members
        try:
            mro = definition.mro()
        except ValueError:  # an inconsistent order of the bases: griffe lists no inherited member either
            return []
        names = dict.fromkeys(name for base in mro for name in base.members if name in inherited)
        return [(name, inherited[name]) for name in names]

    def walk(self, obj: griffe.Object | griffe.Alias) -> Iterator[griffe.Object | griffe.Alias]:
        """Return every public member of an object, including those of nested classes.

        Args:
            obj: Module or class whose members are walked (:meth:`iter_members`); members of nested classes follow
                their class.
        """
        for member in self.iter_members(obj):
            yield member
            if member.is_class:
                yield from self.walk(member)

    def list_shown_parents(self, module_path: str) -> list[str]:
        """Return the dotted paths of the packages above a module that the code reference shows, the outermost first.

        Args:
            module_path: The module's dotted path.
        """
        parts = module_path.split(".")
        parents = (".".join(parts[:length]) for length in range(1, len(parts)))
        return [parent for parent in parents if parent in self.index]

    @staticmethod
    def find_page_module(obj: griffe.Object | griffe.Alias) -> griffe.Object | griffe.Alias:
        """Return the module whose page shows an object: its own, or for an inherited member the inheriting class's.

        Args:
            obj: Module or member of the loaded code.
        """
        while not obj.is_module and obj.parent is not None:
            obj = obj.parent
        return obj

    @staticmethod
    def get_filepath(obj: griffe.Object | griffe.Alias) -> Path:
        """Return the file defining an object.

        Args:
            obj: Module or member of the loaded code whose defining file is returned.

        Raises:
            CodeError: ``obj`` is in a namespace package, which has no single file.
        """
        filepath = obj.filepath
        if isinstance(filepath, list):
            raise CodeError("namespace package has no single file: %s", obj.path)
        return filepath

    def get_repo_path(self, obj: griffe.Object | griffe.Alias) -> str:
        """Return the POSIX path of the file defining an object, relative to the repository root.

        Args:
            obj: Loaded object of one of the packages this codebase was loaded from, or an inherited member, whose
                definition's file is meant; the top-level package of the definition gives the code directory the path
                starts from.

        Raises:
            CodeError: ``obj`` is in a namespace package, which has no single file, or its file is outside the code
                directory of its package.
        """
        obj = get_definition(obj)
        filepath = self.get_filepath(obj)
        package = self.packages_by_name[obj.path.split(".")[0]]
        try:
            relative_filepath = filepath.relative_to(package.package_dir.parent)
        except ValueError as error:
            raise CodeError(
                "the file of %s is outside the code directory of its package: %s", obj.path, filepath
            ) from error
        return posixpath.normpath(posixpath.join(package.repo_code_dir, relative_filepath.as_posix()))

    def find_role_target(self, role: RoleRef, owner: griffe.Object | griffe.Alias) -> RoleLookup:
        """Return what the target of a docstring's role leads to, found as Sphinx 9.2's Python domain finds it.

        A target without a leading ``.`` is looked up as written, then among the definitions of the docstring's
        module, then among the members of its class (``owner`` itself when it is a class, else the class ``owner``
        belongs to), whatever the element's kind; a ``:mod:`` target only as written. A target with a leading ``.`` is
        looked up among the members of the class, then the definitions of the module, then as written, then as the end
        of any element's dotted path, each step counting only the kinds the role finds; with no match, the steps are
        tried again with each of the role's "or else" kinds (:attr:`~docspecsite.roles.RoleName.kind_steps`). The
        rest is as :meth:`look_up_role` says. Only elements of :attr:`index` are found, so an import is never found at
        the importing module's path, nor an inherited member at the subclass's path unless :attr:`inherited_members`
        makes it an element there.

        Docs: behavior/code-reference.md#requirements

        Args:
            role: The role, with its name and its target as written.
            owner: Module or member whose docstring holds the role; the place the lookup starts from. For an
                inherited member, the module is the inheriting class's.
        """
        return self.look_up_role(role, lambda name, target: self.find_matches(name, target, owner))

    def look_up_role(self, role: RoleRef, find_matches: Callable[[RoleName, str], tuple[str, ...]]) -> RoleLookup:
        """Return what the target of a docstring's role leads to, with the matches a reader of the code finds.

        One trailing ``()`` is left out of the target, as Sphinx's Python domain leaves it out. A ``<class>.__init__``
        target found nowhere is looked up as the class. A target found nowhere that is another package's name or a
        name built into Python is marked so.

        Docs: behavior/code-reference.md#requirements

        Args:
            role: The role, with its name and its target as written.
            find_matches: Function returning the dotted paths of the elements a role's name and target, without the
                trailing ``()``, match from the docstring.
        """
        target = role.target.removesuffix(RoleRef.CALL_SUFFIX)
        matches = find_matches(role.name, target)
        if not matches and target.endswith(self.INIT_SUFFIX):
            matches = find_matches(RoleName.CLASS, target.removesuffix(self.INIT_SUFFIX))
        if matches:
            return RoleLookup(matches)
        return RoleLookup((), is_other_package=self.is_other_package_name(target))

    def find_matches(self, name: RoleName, target: str, owner: griffe.Object | griffe.Alias) -> tuple[str, ...]:
        """Return the dotted paths of the elements a role's target matches from a docstring.

        These are the steps :meth:`find_role_target` lists, without what :meth:`look_up_role` adds.

        Args:
            name: The role's name, which gives the kinds counted with a leading ``.``.
            target: The target as written, without ``~`` and a trailing ``()``.
            owner: Module or member whose docstring holds the role.
        """
        if not target.startswith(".") and target in self.index:
            return (target,)
        if not target.startswith(".") and name is RoleName.MOD:
            return ()
        module_path = self.find_page_module(owner).path
        parent = owner.parent
        class_ = owner if owner.is_class else parent if parent is not None and parent.is_class else None
        class_path = class_.path if class_ is not None else None
        if not target.startswith("."):
            candidates = [f"{module_path}.{target}"] + ([f"{class_path}.{target}"] if class_path else [])
            return next(((candidate,) for candidate in candidates if candidate in self.index), ())
        rest = target.removeprefix(".")
        candidates = ([f"{class_path}.{rest}"] if class_path else []) + [f"{module_path}.{rest}", rest]
        for kinds in name.kind_steps:
            found = next((candidate for candidate in candidates if self.is_of_kind(candidate, kinds)), None)
            if found is not None:
                return (found,)
            ends = tuple(path for path in self.index if path.endswith(f".{rest}") and self.is_of_kind(path, kinds))
            if ends:
                return ends
        return ()

    def is_of_kind(self, dotted_path: str, kinds: frozenset[CodeKind]) -> bool:
        """Return whether a dotted path is an element of :attr:`index` of one of some kinds.

        Args:
            dotted_path: Full dotted path to look up.
            kinds: The kinds that count.
        """
        target = self.index.get(dotted_path)
        return target is not None and target.kind in kinds

    def is_other_package_name(self, target: str) -> bool:
        """Return whether a role's target found nowhere is another package's name or a name built into Python.

        That is a target without a leading ``.`` whose first of two or more dotted parts is none of the loaded
        packages, or a single name of Python's ``builtins`` module or one of :attr:`BUILTIN_CONSTANTS`.

        Args:
            target: The target as written, without ``~``.
        """
        if target.startswith("."):
            return False
        first, dot, _ = target.partition(".")
        if dot:
            return first not in self.packages_by_name
        return target in self.BUILTIN_CONSTANTS or hasattr(builtins, target)

    def find_link_target(self, href: str, owner: griffe.Object | griffe.Alias) -> CodeLinkTarget | None:
        """Find what a link of a docstring refers to; None when the link is no role or ``code:`` link.

        A Python role is looked up as :meth:`find_role_target` does. A ``code:`` link is not looked up, since
        docstrings refer to code with roles only.

        Docs: behavior/code-reference.md#requirements

        Args:
            href: Percent-decoded target of a link in a docstring; a Python role's link starts with ``role:``.
            owner: Module or member whose docstring holds the link; a role's target is looked up from it.
        """
        role = RoleRef.parse_href(href)
        if role is not None:
            return CodeLinkTarget(role, self.find_role_target(role, owner))
        code_target = parse_code_target(href)
        if code_target is None:
            return None
        return CodeLinkTarget(None, RoleLookup(()), code_target)

    def collect_in_objects[T](self, collect: Callable[[griffe.Object | griffe.Alias], list[T]]) -> list[T]:
        """Return what a collector finds in each loaded module and each of its public members, in order, each once.

        An inherited member's docstring is its definition's, so what is found there twice, at the same place, is kept
        once.

        Args:
            collect: Function returning what it finds in one module or member.
        """
        return list(
            dict.fromkeys(
                found for module in self.modules for obj in [module, *self.walk(module)] for found in collect(obj)
            )
        )

    def collect_docs_lines(self) -> list[DocsLine]:
        """Return every ``Docs:`` line of the docstrings in the loaded code, with its file and line.

        Raises:
            CodeError: A source file is not valid UTF-8, or a docstring's ``Docs:`` lines cannot be located in it.
        """
        return self.collect_in_objects(self.collect_docs_lines_of)

    def collect_reference_findings(self) -> list[ReferenceFinding]:
        """Return what the code check reports in the loaded code's docstrings: roles and ``code:`` links.

        That is each role that names no single shown code element, and each ``code:`` link.

        Raises:
            CodeError: A source file is not valid UTF-8, or a reference cannot be located in it.
        """
        return self.collect_in_objects(self.collect_reference_findings_of)

    def read_source_lines(self, obj: griffe.Object | griffe.Alias) -> list[str]:
        """Return the lines of the file defining an object; each file is read once.

        Args:
            obj: Module or member of the loaded code, not in a namespace package.

        Raises:
            CodeError: ``obj`` is in a namespace package, or its file is not valid UTF-8.
        """
        filepath = self.get_filepath(obj)
        lines = self.source_lines_by_file.get(filepath)
        if lines is None:
            try:
                # Python counts a line only at "\n" (read_text turns "\r\n" and "\r" into it), where splitlines() also
                # splits at form feeds and Unicode separators, which shifts every line number after them.
                lines = filepath.read_text(encoding="utf-8").split("\n")
            except UnicodeDecodeError as error:
                raise CodeError("%s is not valid UTF-8: %s", obj.path, error, file=self.get_repo_path(obj)) from error
            self.source_lines_by_file[filepath] = lines
        return lines

    def read_docstring_lines(self, obj: griffe.Object | griffe.Alias, docstring: griffe.Docstring) -> list[str]:
        """Return the source lines of a docstring, from its opening to its closing quotes, without the quotes.

        Args:
            obj: Module or member of the loaded code whose source file is read, not in a namespace package.
            docstring: The docstring of ``obj``; its line numbers give the lines, and no ``lineno`` gives none.

        Raises:
            CodeError: ``obj`` is in a namespace package, or its file is not valid UTF-8.
        """
        if docstring.lineno is None:
            return []
        lines = self.read_source_lines(obj)[docstring.lineno - 1 : docstring.endlineno or docstring.lineno]
        opening = self.OPENING_QUOTES.match(lines[0])
        if opening is None:
            return lines
        quotes = opening.group(1)
        lines[0] = lines[0][opening.end() :]
        # The closing quotes are the first of their kind on the last line (a docstring cannot hold them unescaped);
        # what follows them, such as a comment, is not part of the docstring.
        closing = re.search(rf"(?<!\\){re.escape(quotes)}", lines[-1])
        if closing is not None:
            lines[-1] = lines[-1][: closing.start()]
        return lines

    @classmethod
    def find_docstring_holder(cls, obj: griffe.Object | griffe.Alias) -> griffe.Object | griffe.Alias:
        """Return the object whose docstring the code reference page shows for an object.

        An overloaded function without a docstring of its own shows the docstring of its first documented overload.

        Args:
            obj: Module or public member.
        """
        definition = get_definition(obj)
        if isinstance(definition, griffe.Function) and definition.docstring is None:
            return next((overload for overload in definition.overloads or () if overload.docstring is not None), obj)
        return obj

    def collect_reference_findings_of(self, obj: griffe.Object | griffe.Alias) -> list[ReferenceFinding]:
        """Return the roles and ``code:`` links the code check reports in the docstring of an object, with their lines.

        The texts scanned are those its code reference page renders (see :class:`ParsedDocstring`); a link is found
        when :meth:`find_link_target` gives it a :attr:`~CodeLinkTarget.finding_kind`. The docstring is the one the
        page shows (:meth:`find_docstring_holder`). Objects of a namespace package have no single file and are
        skipped.

        Args:
            obj: Module or public member whose docstring is scanned.

        Raises:
            CodeError: The file is outside the code directory of its package or not valid UTF-8, or a reference cannot
                be located in it.
        """
        holder = self.find_docstring_holder(obj)
        docstring = holder.docstring
        if docstring is None or docstring.lineno is None or isinstance(holder.filepath, list):
            return []
        # One (rendered text line holding the link, the link, what it refers to, what is wrong with it) per link found,
        # in source order.
        found_links: list[tuple[str, Link, CodeLinkTarget, FindingKind]] = []
        for text in ParsedDocstring.parse(holder).iter_texts():
            text_lines = text.splitlines()
            for link in MarkdownText(text, use_roles=True).extract_links():
                target = self.find_link_target(link.target, holder)
                kind = target.finding_kind if target is not None else None
                if target is not None and kind is not None:
                    found_links.append((text_lines[link.line_number - 1].strip(), link, target, kind))
        if not found_links:
            return []
        file = self.get_repo_path(holder)
        source_lines = self.read_docstring_lines(holder, docstring)
        value_start = docstring.lineno + next(i for i, text in enumerate(source_lines) if text.strip())
        value_lines = [line.strip() for line in docstring.value.splitlines()]
        findings: list[ReferenceFinding] = []
        value_line_index = 0
        for text_line, link, target, kind in found_links:
            reference_text = link.role_source or link.target
            # A rendered line is a docstring line without its indentation, or without a table item's name and type.
            located_index = next(
                (i for i in range(value_line_index, len(value_lines)) if value_lines[i].endswith(text_line)), None
            )
            if located_index is None:
                raise CodeError("cannot locate %s in the docstring of %s", reference_text, obj.path, file=file)
            value_line_index = located_index
            line_number = value_start + value_line_index
            if target.role is None:
                findings.append(ReferenceFinding(reference_text, file, line_number, kind, target=target.code_target))
            elif kind is FindingKind.SEVERAL_MATCHES:
                matches = tuple(sorted(target.lookup.matches))
                findings.append(ReferenceFinding(reference_text, file, line_number, kind, matches, target.role.target))
            else:
                findings.append(ReferenceFinding(reference_text, file, line_number, kind))
        return findings

    def collect_docs_lines_of(self, obj: griffe.Object | griffe.Alias) -> list[DocsLine]:
        """Return the ``Docs:`` lines of the docstring of an object, with their locations in the source file.

        The docstring is the one the page shows (:meth:`find_docstring_holder`).

        Args:
            obj: Module or public member whose docstring is scanned; its source file is read to find the line numbers.
                Objects of a namespace package have no single file and are skipped.

        Raises:
            CodeError: The source file is not valid UTF-8, or a line cannot be located in it.
        """
        holder = self.find_docstring_holder(obj)
        docstring = holder.docstring
        if docstring is None or docstring.lineno is None or isinstance(holder.filepath, list):
            return []
        targets, _ = split_docs_lines(docstring.value)
        if not targets:
            return []
        source_lines = self.read_docstring_lines(holder, docstring)
        line_numbers = [docstring.lineno + i for i, text in enumerate(source_lines) if DOCS_LINE.match(text)]
        file = self.get_repo_path(holder)
        if len(line_numbers) != len(targets):
            raise CodeError("cannot locate Docs: lines of %s", obj.path, file=file)
        return [DocsLine(target, file, line_number) for target, line_number in zip(targets, line_numbers, strict=True)]
