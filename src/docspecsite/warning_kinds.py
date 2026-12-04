"""The registry of the kinds of warnings that the docs check reports, with their default levels and limits.

Docs: architecture/check-warnings.md#the-registry-of-warning-kinds
Docs: behavior/check-warnings.md
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from .docs import is_str_list

# The regular expression of where a sentence ends, when the sentence-end setting gives none: a character that is not a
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

    CODE_AMBIGUOUS_ROLE = "code.ambiguous-role"
    DOC_SIZE = "doc.size"
    IGNORED_BUILD_STATUS = "front-matter.ignored-build-status"
    LINE_LENGTH = "text.line-length"
    NESTED_PARENTHESES = "text.nested-parentheses"
    SENTENCES_PER_LINE = "text.sentences-per-line"
    TABLE_CELL_LENGTH = "text.table-cell-length"


@dataclass(frozen=True)
class ExtraSetting[T]:
    """A setting that only some kinds of warnings have, besides ``level`` and ``limit``."""

    name: str
    """The setting's key in a kind's table of ``docspecsite.toml``."""

    default: T
    """The value when the settings give none, or give an invalid one."""

    parse: Callable[[object], T]
    """The function that checks and normalizes a value read from the settings file; it raises ``ValueError`` with the
    end of the problem message, such as ``must be a list of strings``, when the value is invalid."""


def _parse_extra_abbreviations(value: object) -> tuple[str, ...]:
    """Return the abbreviations of an ``extra-abbreviations`` value, each with a final period.

    Args:
        value: The value read from the settings file; valid when it is a list of strings, none empty or only spaces.

    Raises:
        ValueError: The value is not a list of strings, or one of them is empty or only spaces.
    """
    if not is_str_list(value) or any(not entry.strip() for entry in value):
        raise ValueError("must be a list of strings, none empty or only spaces")
    return tuple(entry if entry.endswith(".") else f"{entry}." for entry in value)


EXTRA_ABBREVIATIONS_SETTING: ExtraSetting[tuple[str, ...]] = ExtraSetting(
    "extra-abbreviations", default=(), parse=_parse_extra_abbreviations
)
"""The abbreviations a project adds to the built-in ones of ``text.sentences-per-line``."""


def _parse_sentence_end(value: object) -> re.Pattern[str]:
    """Return the compiled regular expression of a ``sentence-end`` value.

    Args:
        value: The value read from the settings file; valid when it is a string that compiles to an expression that
            does not match the empty string.

    Raises:
        ValueError: The value is not a string, not a valid regular expression, or matches the empty string, on its own
            or inside a sample line.
    """
    if not isinstance(value, str):
        raise ValueError("must be a string")  # noqa: TRY004 -- an invalid setting value, as ExtraSetting.parse says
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
    "sentence-end", default=re.compile(_DEFAULT_SENTENCE_END_REGEX), parse=_parse_sentence_end
)
"""The regular expression of where a sentence ends, for ``text.sentences-per-line``."""


@dataclass(frozen=True)
class KindSettings:
    """The effective settings of one kind of warning besides its limit.

    They are the registry's defaults with the file's values in their place; the limits are in
    :attr:`CheckSettings.limits_by_kind`.
    """

    level: int
    """The level of the kind's warnings; :data:`OFF_LEVEL` turns the kind off."""

    extra_values: Mapping[str, object]
    """The values of the kind's extra settings, by setting name; read them with the ``get_extra`` method."""

    def get_extra[T](self, setting: ExtraSetting[T]) -> T:
        """Return the value of one of the kind's extra settings.

        Args:
            setting: The extra setting, one of those the kind has.
        """
        # The parser stores each value under its setting's name, from that setting's default or parse.
        return cast(T, self.extra_values[setting.name])

    @property
    def is_off(self) -> bool:
        """Whether the kind is turned off.

        Its warnings are neither printed nor counted, and the text block checks and the ``doc.size`` check are not
        built for it.
        """
        return self.level == OFF_LEVEL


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

    @property
    def has_limit(self) -> bool:
        """Whether the kind's check measures against a limit."""
        return self.default_limit is not None

    @property
    def default_settings(self) -> KindSettings:
        """The kind's settings besides its limit when the settings file gives none."""
        return KindSettings(self.default_level, {setting.name: setting.default for setting in self.extra_settings})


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


@dataclass(frozen=True)
class CheckSettings:
    """The settings of the check's warnings, from the ``[check]`` table of ``docspecsite.toml``.

    Docs: architecture/check-warnings.md#settings
    """

    fail_on: int | None
    """The level from which a warning fails the check; None when the settings file does not set it."""

    settings_by_kind: Mapping[WarningKindName, KindSettings]
    """The effective settings of every kind of the registry besides its limit, by the kind's name."""

    limits_by_kind: Mapping[WarningKindName, int]
    """The effective limit of each kind that has one, by the kind's name; a kind without a limit has no entry."""

    @classmethod
    def from_registry(cls) -> CheckSettings:
        """Return the settings when the file gives none: each kind's defaults, and no fail-on."""
        settings_by_kind: dict[WarningKindName, KindSettings] = {}
        limits_by_kind: dict[WarningKindName, int] = {}
        for name, kind in WARNING_KINDS.items():
            settings_by_kind[name] = kind.default_settings
            if kind.default_limit is not None:
                limits_by_kind[name] = kind.default_limit
        return cls(fail_on=None, settings_by_kind=settings_by_kind, limits_by_kind=limits_by_kind)

    def is_kind_off(self, kind_name: WarningKindName) -> bool:
        """Return whether a kind of warning is turned off.

        What that means is in :attr:`KindSettings.is_off`.

        Args:
            kind_name: The name of the kind, one of the registry's.
        """
        return self.settings_by_kind[kind_name].is_off
