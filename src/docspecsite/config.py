"""Project settings read from ``docspecsite.toml`` at the root of the checked repository.

Docs: behavior/configuration.md
Docs: architecture/docs-tooling.md#configuration
Docs: architecture/statuses.md#adr-ids
Docs: architecture/check-warnings.md#settings
"""

import tomllib
import warnings
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Annotated, ClassVar, Self, cast, override

from pydantic import AfterValidator, Field, StringConstraints, ValidationError, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

from .errors import DocspecsiteError, DocspecsiteWarning
from .rules import BUILT_IN_KINDS, RELATED_OWNERS_OPTION, KindTable, LayerTable, RuleResolver
from .schema import ADR_DIR, ADR_NAME_PATTERN, STATUS_NOTES
from .settings import RelativeGlob, SettingsModel, describe_validation_error, make_rule_error
from .statuses import Status
from .warning_kinds import CheckSettings

type AdrPrefix = Annotated[str, StringConstraints(pattern=r"^[A-Z]+$")]
"""An ADR prefix: capital letters only."""

type LayerName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$")]
"""The name of a layer, which is its directory's name: lowercase letters, digits and hyphens."""


def _strip_trailing_slashes(url: str) -> str:
    """Return a URL without its trailing slashes.

    Args:
        url: The URL as the settings give it.
    """
    return url.rstrip("/")


type BaseUrl = Annotated[str, AfterValidator(_strip_trailing_slashes)]
"""A URL that links are made from, without its trailing slashes, so a path can be joined to it with one ``/``."""


class SiteRendererName(StrEnum):
    """The name of a site renderer, as the ``renderer`` setting and the build's ``--renderer`` option give it.

    Docs: architecture/site/index.md#the-renderer-seam
    """

    SPHINX = "sphinx"
    """The renderer built on Sphinx."""

    INTERNAL = "internal"
    """The custom renderer of docspecsite, kept for the migration."""


class InheritedMembers(StrEnum):
    """Which inherited members a class's entry in the code reference lists (the ``inherited_members`` setting).

    Docs: behavior/configuration.md#code-reference
    """

    NONE = "none"
    """No inherited member: a member is an element only where it is defined."""

    PROJECT = "project"
    """The members inherited from base classes in the project's own code, each an element of the inheriting class."""


class ConfigError(DocspecsiteError):
    """Error for a ``docspecsite.toml`` that cannot be used: unreadable, not valid TOML, or with an invalid setting."""

    problems: tuple[str, ...]
    """See :meth:`__init__`."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        """Hold the problems of the settings file, for a message that names the file and joins them.

        Args:
            problems: The problems, each ``<dotted path>: <what is wrong>``, or one problem without a path for a file
                that cannot be read or is not valid TOML.
        """
        super().__init__("%s: %s", ProjectConfig.CONFIG_FILE, "; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class CodeComponentsCheck:
    """The ``[code_components]`` ids split into known and unknown ones.

    :meth:`ProjectConfig.check_code_components` splits them.

    Docs: architecture/docs-tooling.md#configuration
    """

    known: Mapping[str, tuple[str, ...]]
    """The known component ids of each key, in the order the settings give them; a key keeps its entry when none is
    known."""

    unknown: tuple[tuple[str, str], ...]
    """The unknown entries as ``(key, component)``, in the order the settings give them."""


class StatusNotesSettings(SettingsModel):
    """The status note texts of the ``[status_notes]`` table, one per build status, each with a default.

    Docs: behavior/configuration.md#settings
    """

    DEFAULT_TEXTS: ClassVar[Mapping[Status, str]] = {status: label for label, status in STATUS_NOTES.items()}
    """The default status note text of each build status."""

    # Each text is a label without ``**`` and ``>``. In the order of the statuses' fields, which the problem about two
    # statuses with one text follows.
    specified: str = DEFAULT_TEXTS[Status.SPECIFIED]
    """The label of a section that is not built yet."""

    changed: str = DEFAULT_TEXTS[Status.CHANGED]
    """The label of a section whose change is not built yet."""

    implemented: str = DEFAULT_TEXTS[Status.IMPLEMENTED]
    """The label of a section that is built."""

    @field_validator("specified", "changed", "implemented")
    @classmethod
    def _check_text_is_trimmed(cls, text: str) -> str:
        """Return a status note text that could match a bold label.

        Args:
            text: The text as the ``[status_notes]`` table gives it.

        Raises:
            ValueError: The text is empty or has spaces at its start or end.
        """
        if not text or text != text.strip():
            raise ValueError("must be non-empty text without spaces at its ends")
        return text

    @model_validator(mode="after")
    def _check_distinct_texts(self) -> Self:
        """Return the settings when no two statuses have one text, which would make a label give two statuses.

        Raises:
            PydanticCustomError: A status has the text of an earlier one, and the error names the later status.
        """
        statuses_by_text: dict[str, str] = {}
        for status, text in self.model_dump().items():
            if text in statuses_by_text:
                raise make_rule_error(
                    (status,), f'gives "{statuses_by_text[text]}" and "{status}" the same text: "{text}"'
                )
            statuses_by_text[text] = status
        return self

    @property
    def statuses_by_label(self) -> Mapping[str, Status]:
        """The status note labels, each with the status it announces."""
        return MappingProxyType({text: Status(status) for status, text in self.model_dump().items()})


class SiteSettings(SettingsModel):
    """The settings of the ``[site]`` table: the site that ``build`` draws.

    Docs: behavior/configuration.md#site
    """

    # TOML gives an enum's value as text, which strict validation would refuse.
    renderer: SiteRendererName = Field(default=SiteRendererName.SPHINX, strict=False)
    """The site renderer that draws the site."""


class CodeReferenceSettings(SettingsModel):
    """The settings of the ``[code_reference]`` table: the code reference's pages.

    Docs: behavior/configuration.md#code-reference
    """

    DEFAULT_INHERITED_MEMBERS: ClassVar[InheritedMembers] = InheritedMembers.PROJECT
    """Default of the ``inherited_members`` setting."""

    # TOML gives an enum's value as text, which strict validation would refuse.
    inherited_members: InheritedMembers = Field(default=DEFAULT_INHERITED_MEMBERS, strict=False)
    """Which inherited members the code reference lists."""


class ProjectConfig(SettingsModel):
    """Docspecsite settings: the keys of the project's ``docspecsite.toml``, each a field of the same name.

    :meth:`load` reads them for the commands other than ``check``, and :class:`ProjectConfigFile` is the model that
    reads the file.
    """

    CONFIG_FILE: ClassVar[str] = "docspecsite.toml"
    """Name of the settings file at the repository root."""

    adr_prefix: AdrPrefix | None = None
    """The repository's own ADR prefix, ``None`` when unset, so only external ADRs are valid."""

    external_adr_prefixes: list[AdrPrefix] = Field(default_factory=list)
    """Prefixes of ADRs taken from elsewhere, in the order listings show them."""

    source_url: BaseUrl = ""
    """Base URL of the repository host, without a trailing ``/``, empty when unset."""

    sibling_repos: dict[str, BaseUrl] = Field(default_factory=dict)
    """Web address of each repo beside this one that the text of a doc may link to, without a trailing ``/``, by the
    name of the repo's folder (``[sibling_repos]``)."""

    code_dirs: list[RelativeGlob] = Field(default_factory=list)
    """Globs of the directories holding the Python packages, relative to the repository root."""

    code_components: dict[str, list[str]] = Field(default_factory=dict)
    """Component ids by dotted-name prefix."""

    toc_min_headings: int = Field(default=5, ge=0)
    """Number of ``##`` sections from which a doc gets a Contents list. 0 turns it off."""

    status_notes: StatusNotesSettings = StatusNotesSettings()
    """The status note texts (``[status_notes]``)."""

    site: SiteSettings = SiteSettings()
    """The settings of the site (``[site]``)."""

    code_reference: CodeReferenceSettings = CodeReferenceSettings()
    """The settings of the code reference (``[code_reference]``)."""

    check: object = None
    """The ``[check]`` table, not read: only the check reads it, through :class:`CheckProjectConfigFile`, so nothing
    in it stops another command."""

    layers: dict[LayerName, LayerTable] = Field(default_factory=dict)
    """The project's layer definitions (``[layers.<name>]``), by layer name, in the file's order."""

    doc_kinds: dict[str, KindTable] = Field(default_factory=dict)
    """The project's doc kind definitions (``[doc_kinds.<name>]``), by kind name, in the file's order."""

    @model_validator(mode="after")
    def _check_external_adr_prefixes(self) -> Self:
        """Return the settings when no ``external_adr_prefixes`` entry equals ``adr_prefix`` or repeats an earlier one.

        Raises:
            PydanticCustomError: The first entry that does, named by its index.
        """
        for index, prefix in enumerate(self.external_adr_prefixes):
            if prefix == self.adr_prefix:
                raise make_rule_error(("external_adr_prefixes", index), "must not equal adr_prefix")
            if prefix in self.external_adr_prefixes[:index]:
                raise make_rule_error(("external_adr_prefixes", index), "repeats an earlier entry")
        return self

    @model_validator(mode="after")
    def _check_new_kinds_have_match(self) -> Self:
        """Return the settings when each doc kind table without a built-in kind's name has ``match``.

        Raises:
            PydanticCustomError: The first kind without it, named by its ``match`` key.
        """
        for name, table in self.doc_kinds.items():
            if name not in BUILT_IN_KINDS and table.match is None:
                raise make_rule_error(
                    ("doc_kinds", name, "match"), "required for a new kind: a list of globs relative to docs/"
                )
        return self

    @model_validator(mode="after")
    def _check_related_owners_are_layers(self) -> Self:
        """Return the settings when every layer that a ``related_owners`` option names is defined.

        Raises:
            PydanticCustomError: The first unknown layer, named by its index, with the known layers.
        """
        known_layers = self.resolver.layers
        for group_key, tables in (("layers", self.layers), ("doc_kinds", self.doc_kinds)):
            for name, table in tables.items():
                owners = cast(list[str] | None, getattr(table, RELATED_OWNERS_OPTION.key))
                for index, owner in enumerate(owners or ()):
                    if owner not in known_layers:
                        raise make_rule_error(
                            (group_key, name, RELATED_OWNERS_OPTION.key, index),
                            f'unknown layer "{owner}", known layers: {", ".join(known_layers)}',
                        )
        return self

    @cached_property
    def resolver(self) -> RuleResolver:
        """The resolver of the doc paths, by the built-in definitions and the project's tables."""
        return RuleResolver.from_tables(self.layers, self.doc_kinds)

    @property
    def adr_prefixes(self) -> tuple[str, ...]:
        """The prefixes an ADR file name may start with, in listing order: the external ones, then the repo's own."""
        if self.adr_prefix is None:
            return tuple(self.external_adr_prefixes)
        return (*self.external_adr_prefixes, self.adr_prefix)

    @classmethod
    def load(cls, root: Path) -> ProjectConfig:
        """Read the project settings from a working tree's ``docspecsite.toml``, for the commands other than ``check``.

        The ``[check]`` table is not read. Each unknown setting is ignored with a
        :exc:`~docspecsite.errors.DocspecsiteWarning`, so a setting of a newer release does not stop an older one.
        Without the file every setting takes its default.

        Args:
            root: Root of the working tree.

        Raises:
            ConfigError: The file cannot be read or is not valid TOML, or a setting is invalid, unknown settings
                aside.
        """
        try:
            return ProjectConfigFile.from_root(root)
        except ConfigError as error:
            # from_root raises the problems of a validation from its ValidationError, and those of a file that
            # cannot be used from the read error, which stops this command too.
            validation_error = error.__cause__
            if not isinstance(validation_error, ValidationError) or any(
                details["type"] != "extra_forbidden" for details in validation_error.errors()
            ):
                raise
            for problem in error.problems:
                warnings.warn(DocspecsiteWarning("%s: %s", cls.CONFIG_FILE, problem), stacklevel=2)
        # The root model cannot ignore unknown keys for one validation (pydantic-settings applies only its own
        # model_config), so this plain model validates the file's content a second time.
        content = TomlConfigSettingsSource(ProjectConfigFile, toml_file=root / cls.CONFIG_FILE)()
        try:
            return cls.model_validate(content, extra="ignore")
        except ValidationError as error:
            # The first validation stops at the unknown settings' field errors, so only this one runs the model's
            # rules that span values.
            raise ConfigError(describe_validation_error(error)) from error

    def is_code_dir(self, directory: str) -> bool:
        """Return whether a directory is one of the ``code_dirs`` attribute's directories (``.`` matches only the root).

        Args:
            directory: POSIX path of the directory relative to the repo root; ``.`` is the root itself.
        """
        path = PurePosixPath(directory)
        return any(path.full_match(pattern) for pattern in self.code_dirs)

    def check_code_components(self, components: Collection[str]) -> CodeComponentsCheck:
        """Split the ``code_components`` ids into known and unknown ones; the one owner of whether an id is known.

        Docs: behavior/configuration.md#settings

        Args:
            components: The component vocabulary: the ids that have a page.
        """
        known = {key: tuple(c for c in ids if c in components) for key, ids in self.code_components.items()}
        unknown = tuple((key, c) for key, ids in self.code_components.items() for c in ids if c not in components)
        return CodeComponentsCheck(known, unknown)

    def find_components(self, dotted_path: str) -> tuple[str, ...]:
        """Return the component ids of a code element.

        They are those of the longest :attr:`code_components` prefix that matches ``dotted_path`` on whole dotted
        segments; the result is empty when no prefix matches.

        Args:
            dotted_path: Dotted path of the module or member to classify.
        """
        longest_prefix = ""
        for prefix in self.code_components:
            if (dotted_path == prefix or dotted_path.startswith(prefix + ".")) and len(prefix) > len(longest_prefix):
                longest_prefix = prefix
        return tuple(self.code_components[longest_prefix]) if longest_prefix else ()

    def make_sort_key(self, path: str) -> tuple[str, int, str]:
        """Return the key that sorts doc paths alphabetically, except that ADRs are ordered by prefix first.

        The key is ``(path, 0, "")`` for a path outside the decisions directory, and ``(ADR_DIR, prefix rank, rest of
        the path)`` inside it, so the decisions directory keeps its place among the other paths. ADRs come in this
        order: the external prefixes in their configured order, then other prefixes alphabetically (such as ``BASE``
        in a version from before it was listed), then the repository's own prefix; files that are not named like ADRs
        come last.

        Args:
            path: Doc path relative to ``docs/``, or a site path that keeps the doc's directories and file name.
        """
        if not path.startswith(ADR_DIR):
            return (path, 0, "")
        name = path.removeprefix(ADR_DIR)
        external_count = len(self.external_adr_prefixes)
        name_match = ADR_NAME_PATTERN.match(name)
        if name_match is None:
            prefix_rank = external_count + 2
        elif name_match["prefix"] == self.adr_prefix:
            prefix_rank = external_count + 1
        elif name_match["prefix"] in self.external_adr_prefixes:
            prefix_rank = self.external_adr_prefixes.index(name_match["prefix"])
        else:
            prefix_rank = external_count
        return (ADR_DIR, prefix_rank, name)


class ProjectConfigFile(ProjectConfig, BaseSettings):
    """The project settings as read from ``docspecsite.toml``: the root model, which pydantic-settings fills.

    Its values come from the arguments it is made with, then from the file, and from no other place.

    Docs: architecture/decisions/DSS-0011-pydantic-settings-for-settings.md
    """

    @override
    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Return the sources of the settings: the model's arguments, then the TOML file of ``toml_file``.

        Args:
            settings_cls: The model the sources fill.
            init_settings: The source of the model's arguments.
            env_settings: The source of environment variables, left out.
            dotenv_settings: The source of a dotenv file, left out.
            file_secret_settings: The source of a secrets directory, left out.
        """
        return (init_settings, TomlConfigSettingsSource(settings_cls))

    @classmethod
    def from_root(cls, root: Path) -> Self:
        """Read the settings from the ``docspecsite.toml`` of a working tree.

        Without the file every setting takes its default.

        Args:
            root: Root of the working tree.

        Raises:
            ConfigError: The file cannot be read or is not valid TOML, or a setting is invalid or unknown.
        """
        # pydantic-settings takes the TOML file from the model's configuration only, so each root gets a subclass.
        model_at_root = cast(
            type[Self],
            type(
                cls.__name__,
                (cls,),
                {"__module__": cls.__module__, "model_config": SettingsConfigDict(toml_file=root / cls.CONFIG_FILE)},
            ),
        )
        try:
            return model_at_root()
        except ValidationError as error:
            raise ConfigError(describe_validation_error(error)) from error
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            raise ConfigError((f"not valid TOML: {error}",)) from error
        except OSError as error:
            raise ConfigError((f"cannot be read: {error}",)) from error


class CheckProjectConfigFile(ProjectConfigFile):
    """The project settings as the check reads them, with the ``[check]`` table.

    Docs: architecture/check-warnings.md#settings
    """

    check: CheckSettings = CheckSettings()
    """The settings of the check's warnings (``[check]``)."""
