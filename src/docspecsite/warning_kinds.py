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

from .settings import SettingsModel

# An entry of a table under [check.warnings]: the kind whose table it is, or the entries of a deeper table by key.
type _KindTableTree = WarningKind | dict[str, _KindTableTree]

# The regular expression of where a sentence ends, when the sentence_end setting gives none: a character that is not a
# space, an end mark, one or more spaces, and, not taken into the match, what starts the next sentence: a letter, the
# backtick of a code span or the bracket of a link's text in the matching text.
_DEFAULT_SENTENCE_END_REGEX = r"\S[.?!]\s+(?=[^\W\d_]|`|\[)"
# A line with the sentence ends the default finds and other text, in which an expression that matches the empty string
# somewhere in a line, such as \b or a lookahead alone, has an empty match.
_SENTENCE_END_PROBE_TEXT = "One. Two? Three! Then `code` and [a link], 3.5 and e.g. more"

FAIL_ON_NO_WARNING = 0
"""The fail-on with which no warning fails the check; a run's fail-on when neither the command line nor the settings
give one."""

OFF_LEVEL = 0
"""The level that turns a kind off: its warnings are neither printed nor counted."""


class WarningKindName(StrEnum):
    """The name of a kind of warning, as the settings file and every warning line spell it."""

    CODE_AMBIGUOUS_ROLE = "code.ambiguous_role"
    DOC_SIZE = "doc.size"
    IGNORED_BUILD_STATUS = "front_matter.ignored_build_status"
    LINE_LENGTH = "text.line_length"
    NESTED_PARENTHESES = "text.nested_parentheses"
    SENTENCES_PER_LINE = "text.sentences_per_line"
    TABLE_CELL_LENGTH = "text.table_cell_length"


@dataclass(frozen=True)
class ExtraSetting[T]:
    """A setting that only some kinds of warnings have, besides ``level`` and ``limit``."""

    name: str
    """The setting's key in a kind's table of ``docspecsite.toml``."""

    default: T
    """The value when the settings give none."""

    type_: object
    """The pydantic type that the kind's settings model declares for the setting: it checks a value read from the
    settings file and normalizes it into a ``T``. A ``ValueError`` of its validator gives the problem's text, such as
    ``must not match the empty string``."""


def _add_final_period(abbreviation: str) -> str:
    """Return an ``extra_abbreviations`` entry with a final period.

    Args:
        abbreviation: The entry as the settings file gives it.

    Raises:
        ValueError: The entry is empty or only spaces.
    """
    if not abbreviation.strip():
        raise ValueError("must not be empty or only spaces")
    return abbreviation if abbreviation.endswith(".") else f"{abbreviation}."


EXTRA_ABBREVIATIONS_SETTING: ExtraSetting[tuple[str, ...]] = ExtraSetting(
    "extra_abbreviations",
    default=(),
    type_=Annotated[list[Annotated[str, AfterValidator(_add_final_period)]], AfterValidator(tuple)],
)
"""The abbreviations a project adds to the built-in ones of ``text.sentences_per_line``."""


def _compile_sentence_end(value: str) -> re.Pattern[str]:
    """Return the compiled regular expression of a ``sentence_end`` value.

    Args:
        value: The value read from the settings file, valid when it compiles to an expression that does not match
            the empty string.

    Raises:
        ValueError: The value is not a valid regular expression, or matches the empty string, on its own or inside a
            sample line.
    """
    try:
        sentence_end = re.compile(value)
    except re.error as error:
        raise ValueError(f"must be a valid regular expression: {error}") from error
    # An expression that matches the empty string would end sentences where a line has no end mark. An empty text is
    # not enough to show it: \b matches the empty string only between characters.
    if sentence_end.match("") is not None or any(
        not match.group() for match in sentence_end.finditer(_SENTENCE_END_PROBE_TEXT)
    ):
        raise ValueError("must not match the empty string")
    return sentence_end


SENTENCE_END_SETTING: ExtraSetting[re.Pattern[str]] = ExtraSetting(
    "sentence_end",
    default=re.compile(_DEFAULT_SENTENCE_END_REGEX),
    type_=Annotated[str, AfterValidator(_compile_sentence_end)],
)
"""The regular expression of where a sentence ends, for ``text.sentences_per_line``."""


class KindSettings(SettingsModel):
    """The settings of one kind of warning besides its limit, from its table under ``[check.warnings]``.

    Each kind has a model of its own, made by :meth:`WarningKind.make_settings_model`, which adds the kind's default
    level, its limit and its extra settings. This class is their base.
    """

    level: int = Field(ge=0)
    """The level of the kind's warnings; :data:`OFF_LEVEL` turns the kind off."""

    def get_extra[T](self, setting: ExtraSetting[T]) -> T:
        """Return the value of one of the kind's extra settings.

        Args:
            setting: The extra setting, one of those the kind has.
        """
        # The kind's model declares each extra setting as a field of the setting's name and type.
        return cast(T, getattr(self, setting.name))

    @property
    def is_off(self) -> bool:
        """Whether the kind is turned off.

        Its warnings are neither printed nor counted, and the text block checks and the ``doc.size`` check are not
        built for it.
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
    """The settings the kind has besides ``level`` and ``limit``."""

    def make_settings_model(self) -> type[KindSettings]:
        """Return the model of the kind's table: its level, its limit when it has one, and its extra settings.

        Each field defaults to the kind's default.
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
        WarningKind(WarningKindName.CODE_AMBIGUOUS_ROLE, default_level=1),
        WarningKind(WarningKindName.IGNORED_BUILD_STATUS, default_level=2),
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


class _WarningsModelBuilder:
    """The builder of the model of ``[check.warnings]`` and of the tables nested in it."""

    @staticmethod
    def make_warnings_model(kinds_by_name: Mapping[WarningKindName, WarningKind]) -> type[SettingsModel]:
        """Return the model of ``[check.warnings]``, nested by the segments of the kinds' names.

        ``[check.warnings.text.line_length]`` holds the settings of ``text.line_length``, so the model has a field per
        first segment, such as ``text``, whose model has a field per next segment, down to the kind's own model.

        Args:
            kinds_by_name: The kinds of warnings, by their names.

        Raises:
            TypeError: The name of one kind starts with the name of another, so one key would hold both a kind's
                table and a deeper table.
        """
        tree: dict[str, _KindTableTree] = {}
        for kind in kinds_by_name.values():
            *table_keys, last_key = kind.name.split(".")
            table = tree
            for key in table_keys:
                entry = table.setdefault(key, {})
                if isinstance(entry, WarningKind):
                    raise TypeError(f"the name of {kind.name} starts with the name of {entry.name}")
                table = entry
            # A kind of the same name is ruled out by the mapping's keys, so a key already here holds a deeper table.
            if last_key in table:
                raise TypeError(f"the name of another kind starts with the name of {kind.name}")
            table[last_key] = kind
        return _WarningsModelBuilder._make_table_model("check.warnings", tree)

    @staticmethod
    def _make_table_model(dotted_key_path: str, entries_by_key: Mapping[str, _KindTableTree]) -> type[SettingsModel]:
        """Return the model of a table under ``[check.warnings]``: a field per key, each defaulting to its defaults.

        Args:
            dotted_key_path: The table's dotted path, the model's name.
            entries_by_key: The table's keys, each with the kind whose table it is or with the keys of a deeper table.
        """
        # The field definitions of create_model: each field's type, then its default.
        fields: dict[str, Any] = {}
        for key, entry in entries_by_key.items():
            model: type[SettingsModel] = (
                entry.make_settings_model()
                if isinstance(entry, WarningKind)
                else _WarningsModelBuilder._make_table_model(f"{dotted_key_path}.{key}", entry)
            )
            fields[key] = (model, Field(default_factory=model))
        return create_model(dotted_key_path, __base__=SettingsModel, **fields)


_WarningsSettings = _WarningsModelBuilder.make_warnings_model(WARNING_KINDS)


class CheckSettings(SettingsModel):
    """The settings of the check's warnings, from the ``[check]`` table of ``docspecsite.toml``.

    Each kind of the registry has a table under ``warnings``, and a setting the file does not give takes the kind's
    default.

    Docs: architecture/check-warnings.md#settings
    """

    fail_on: int | None = Field(default=None, ge=0)
    """The level from which a warning fails the check; None when the settings file does not set it."""

    warnings: _WarningsSettings = Field(default_factory=_WarningsSettings)
    """The tables of the kinds of warnings, nested by the segments of the kinds' names."""

    def get_kind_settings(self, kind_name: WarningKindName) -> KindSettings:
        """Return the effective settings of a kind of warning besides its limit.

        Args:
            kind_name: The name of the kind, one of the registry's.
        """
        settings: object = self.warnings
        for key in kind_name.split("."):
            settings = getattr(settings, key)
        return cast(KindSettings, settings)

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
        """Return whether a kind of warning is turned off.

        What that means is in :attr:`KindSettings.is_off`.

        Args:
            kind_name: The name of the kind, one of the registry's.
        """
        return self.get_kind_settings(kind_name).is_off
