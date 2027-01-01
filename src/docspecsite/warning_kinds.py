"""The registry of the kinds of warnings that the docs check reports, with their default levels and limits.

Docs: architecture/check-warnings.md#the-registry-of-warning-kinds
Docs: behavior/check-warnings.md
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Any, cast

from pydantic import AfterValidator, Field, create_model

from .settings import RelativeGlob, SettingsModel, matches_any_glob

# The regular expression of where a sentence ends, when the sentence_end setting gives none: a character that is not a
# space, an end mark, one or more spaces, and, not taken into the match, what starts the next sentence: a letter, the
# backtick of a code span or the bracket of a link's text in the matching text.
_DEFAULT_SENTENCE_END_REGEX = r"\S[.?!]\s+(?=[^\W\d_]|`|\[)"

FAIL_ON_NO_WARNING = 0
"""The fail-on with which no warning fails the check; a run's fail-on when neither the command line nor the settings
give one."""

OFF_LEVEL = 0
"""The level that turns a kind off: its warnings are neither printed nor counted."""


class WarningKindName(StrEnum):
    """The name of a kind of warning, as the settings file and every warning line spell it: its area, ``.``, its key."""

    CODE_AMBIGUOUS_ROLE = "code.ambiguous_role"
    DOC_SIZE = "doc.size"
    IGNORED_BUILD_STATUS = "front_matter.ignored_build_status"
    LINE_LENGTH = "text.line_length"
    NESTED_PARENTHESES = "text.nested_parentheses"
    OLD_DECISION_FIELD = "front_matter.old_decision_field"
    SENTENCES_PER_LINE = "text.sentences_per_line"
    SIBLING_TARGET = "link.sibling_target"
    SUMMARY_LENGTH = "front_matter.summary_length"
    TABLE_CELL_LENGTH = "text.table_cell_length"

    @property
    def area_and_key(self) -> tuple[str, str]:
        """The two parts of the name, such as ``("text", "line_length")``."""
        area, key = self.split(".")
        return area, key


@dataclass(frozen=True)
class ExtraSetting[T]:
    """A setting that only some kinds of warnings have, besides ``level``, ``off_for_paths`` and ``limit``."""

    name: str
    """The setting's key in a kind's table of ``docspecsite.toml``."""

    default: T
    """The value when the settings give none."""

    type_: object
    """The pydantic type that the kind's settings model declares for the setting: it checks a value read from the
    settings file and normalizes it into a ``T``."""


def _normalize_abbreviations(abbreviations: list[str]) -> tuple[str, ...]:
    """Return the entries of ``extra_abbreviations``, each with a final period.

    Args:
        abbreviations: The entries as the settings file gives them.
    """
    return tuple(abbreviation if abbreviation.endswith(".") else f"{abbreviation}." for abbreviation in abbreviations)


EXTRA_ABBREVIATIONS_SETTING: ExtraSetting[tuple[str, ...]] = ExtraSetting(
    "extra_abbreviations",
    default=(),
    type_=Annotated[list[str], AfterValidator(_normalize_abbreviations)],
)
"""The abbreviations a project adds to the built-in ones of ``text.sentences_per_line``."""


SENTENCE_END_SETTING: ExtraSetting[re.Pattern[str]] = ExtraSetting(
    "sentence_end",
    default=re.compile(_DEFAULT_SENTENCE_END_REGEX),
    type_=re.Pattern[str],
)
"""The regular expression of where a sentence ends, for ``text.sentences_per_line``."""


class KindSettings(SettingsModel):
    """The settings of one kind of warning besides its limit, from its table under ``[check.warnings]``.

    Each kind has a model of its own, made by :meth:`WarningKind.make_settings_model`, which adds the kind's default
    level, its limit and its extra settings. This class is their base.
    """

    level: int = Field(ge=0)
    """The level of the kind's warnings; :data:`OFF_LEVEL` turns the kind off."""

    off_for_paths: list[RelativeGlob] = Field(default_factory=list)
    """The path globs, relative to the repo root, of the files the kind is off for."""

    def get_extra[T](self, setting: ExtraSetting[T]) -> T:
        """Return the value of one of the kind's extra settings.

        Args:
            setting: The extra setting, one of those the kind has.
        """
        # The kind's model declares each extra setting as a field of the setting's name and type.
        return cast(T, getattr(self, setting.name))

    @property
    def is_off(self) -> bool:
        """Whether the kind is turned off for every file, by its level.

        Its warnings are neither printed nor counted, and the text block checks and the checks of ``doc.size`` and
        ``front_matter.summary_length`` are not built for it.
        """
        return self.level == OFF_LEVEL


class LimitedKindSettings(KindSettings):
    """The settings of a kind of warning whose check measures against a limit, with that limit."""

    limit: int = Field(ge=1)
    """The limit the kind's check measures against."""


@dataclass(frozen=True)
class WarningKind:
    """A kind of warning: its name and the defaults of its settings."""

    name: WarningKindName
    """The kind's name."""

    default_level: int
    """The level of the kind's warnings when the settings give none; :data:`OFF_LEVEL` turns the kind off."""

    default_limit: int | None = None
    """The limit the kind's check measures against when the settings give none; None for a kind without a limit."""

    extra_settings: tuple[ExtraSetting[object], ...] = ()
    """The settings the kind has besides ``level``, ``off_for_paths`` and ``limit``."""

    def make_settings_model(self) -> type[KindSettings]:
        """Return the model of the kind's table: its level, ``off_for_paths``, its limit if any, and its extra settings.

        Each field defaults to the kind's default, and ``off_for_paths``, which the base model declares, to no globs.
        """
        # The field definitions of create_model: each field's type, then its default.
        fields: dict[str, Any] = {"level": (int, Field(default=self.default_level, ge=0))}
        base = KindSettings
        if self.default_limit is not None:
            fields["limit"] = (int, Field(default=self.default_limit, ge=1))
            base = LimitedKindSettings
        for setting in self.extra_settings:
            fields[setting.name] = (setting.type_, setting.default)
        return create_model(self.name, __base__=base, **fields)


WARNING_KINDS: Mapping[WarningKindName, WarningKind] = {
    kind.name: kind
    for kind in (
        WarningKind(WarningKindName.TABLE_CELL_LENGTH, default_level=1, default_limit=200),
        WarningKind(WarningKindName.SUMMARY_LENGTH, default_level=1, default_limit=200),
        WarningKind(WarningKindName.CODE_AMBIGUOUS_ROLE, default_level=1),
        WarningKind(WarningKindName.SIBLING_TARGET, default_level=1),
        WarningKind(WarningKindName.IGNORED_BUILD_STATUS, default_level=2),
        WarningKind(WarningKindName.OLD_DECISION_FIELD, default_level=2),
        WarningKind(WarningKindName.LINE_LENGTH, default_level=2, default_limit=800),
        WarningKind(
            WarningKindName.SENTENCES_PER_LINE,
            default_level=2,
            default_limit=120,
            extra_settings=(EXTRA_ABBREVIATIONS_SETTING, SENTENCE_END_SETTING),
        ),
        WarningKind(WarningKindName.DOC_SIZE, default_level=2, default_limit=30000),
        WarningKind(WarningKindName.NESTED_PARENTHESES, default_level=3),
    )
}
"""Every kind of warning, by its name."""


def _make_warnings_model() -> type[SettingsModel]:
    """Return the model of ``[check.warnings]``: a field per area, whose model has a field per kind of the area.

    ``[check.warnings.text.line_length]`` holds the settings of ``text.line_length``: its area is ``text``. Each
    field defaults to its table's defaults.
    """
    # The field definitions of create_model: each field's type, then its default.
    kind_fields_by_area: dict[str, dict[str, Any]] = {}
    for kind in WARNING_KINDS.values():
        area, key = kind.name.area_and_key
        kind_model: type[SettingsModel] = kind.make_settings_model()
        kind_fields_by_area.setdefault(area, {})[key] = (kind_model, Field(default_factory=kind_model))
    area_fields: dict[str, Any] = {}
    for area, kind_fields in kind_fields_by_area.items():
        area_model = create_model(f"check.warnings.{area}", __base__=SettingsModel, **kind_fields)
        area_fields[area] = (area_model, Field(default_factory=area_model))
    return create_model("check.warnings", __base__=SettingsModel, **area_fields)


_WarningsSettings = _make_warnings_model()


class CheckSettings(SettingsModel):
    """The settings that only the check has, from the ``[check]`` table of ``docspecsite.toml``.

    They are the settings of its warnings, whether an index must list its drafts, and the files outside ``docs/`` that
    it also checks. Each kind of the registry has a table under ``warnings``, and a setting the file does not give takes
    the kind's default.

    Docs: architecture/check-warnings.md#settings
    Docs: behavior/configuration.md#check
    """

    files_outside_docs: list[RelativeGlob] = Field(default_factory=list)
    """The path globs, relative to the repo root, of the Markdown files outside ``docs/`` whose links, title and text
    are checked."""

    index_must_list_drafts: bool = True
    """Whether a folder's ``index.md`` must list the drafts in the folder."""

    # The warnings
    fail_on: int | None = Field(default=None, ge=0)
    """The level from which a warning fails the check; None when the settings file does not set it."""

    warnings: _WarningsSettings = Field(default_factory=_WarningsSettings)
    """The tables of the kinds of warnings, by the area and then the name in it that the kinds' names give."""

    def get_kind_settings(self, kind_name: WarningKindName) -> KindSettings:
        """Return the effective settings of a kind of warning besides its limit.

        Args:
            kind_name: The name of the kind, one of the registry's.
        """
        area, key = kind_name.area_and_key
        return cast(KindSettings, getattr(getattr(self.warnings, area), key))

    def get_limit(self, kind_name: WarningKindName) -> int:
        """Return the effective limit of a kind of warning.

        Args:
            kind_name: The name of the kind, one of the registry's that has a limit.
        """
        kind_settings = self.get_kind_settings(kind_name)
        if not isinstance(kind_settings, LimitedKindSettings):
            raise TypeError(f"{kind_name} has no limit")
        return kind_settings.limit

    def is_kind_off(self, kind_name: WarningKindName) -> bool:
        """Return whether a kind of warning is turned off for every file.

        What that means is in :attr:`KindSettings.is_off`.

        Args:
            kind_name: The name of the kind, one of the registry's.
        """
        return self.get_kind_settings(kind_name).is_off

    def is_kind_off_for_path(self, kind_name: WarningKindName, repo_path: str) -> bool:
        """Return whether a kind of warning is off for a file: for every file, or by one of its globs.

        A glob of :attr:`KindSettings.off_for_paths` is matched against the whole path, case-sensitively.

        Docs: behavior/check-warnings.md#off-for-some-paths

        Args:
            kind_name: The name of the kind, one of the registry's.
            repo_path: The file's path from the repo root.
        """
        kind_settings = self.get_kind_settings(kind_name)
        return kind_settings.is_off or matches_any_glob(repo_path, kind_settings.off_for_paths)
