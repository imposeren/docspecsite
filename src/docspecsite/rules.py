"""The rule options of layers and doc kinds, the models of their tables, the built-in definitions and the resolver.

Docs: architecture/docs-tooling.md#layers-doc-kinds-and-rule-options
Docs: behavior/layers-and-doc-kinds.md
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Annotated, Any, ClassVar, NamedTuple, Self, cast

from pydantic import Field, StringConstraints, create_model, model_validator

from .settings import RelativeGlob, SettingsModel, make_rule_error
from .statuses import BUILD_STATUSES, Status

type StatusName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
"""The name of a status: lowercase words joined by hyphens, since it becomes a ``--status`` value and a CSS class."""

_METHOD_REQUIRED_FIELDS = ("title", "summary", "layer", "status", "components", "tags", "related")
"""The front-matter fields the method requires of a doc, the default of ``required_fields``."""

_REQUIRED_FIELDS_WITHOUT_STATUS = [field for field in _METHOD_REQUIRED_FIELDS if field != "status"]
"""The required fields of the built-in definitions that are not build-tracked: the method's, without ``status``."""

_ROOT_LAYER = "root"
"""The layer of the docs directly in ``docs/``."""


@dataclass(frozen=True)
class RuleOption[T]:
    """A rule option: a key that a layer or doc kind table may set, with the type of its value and its default.

    Docs: architecture/docs-tooling.md#layers-doc-kinds-and-rule-options
    """

    key: str
    """The option's key in a table of ``docspecsite.toml``, the name of its field in the table models."""

    type_: object
    """The pydantic type that the table models declare for the option. A list type gives a tuple in a rule set."""

    default: T
    """The method default: the value of a doc whose layer and kinds leave the option unset."""


class CodeLinksRule(StrEnum):
    """Whether a ``code:`` link or a ``code`` entry that names no code element is reported (``code_links``)."""

    CHECKED = "checked"
    """Such a link is a problem in ``check`` and a warning in ``build``."""

    UNCHECKED = "unchecked"
    """Such a link gives no problem and no warning. Its page still marks it as no longer existing."""

    @property
    def should_report_unknown_links(self) -> bool:
        """Whether a link that names no code element is a problem in ``check`` and a warning in ``build``."""
        return self is CodeLinksRule.CHECKED


class FrontMatterRule(StrEnum):
    """Whether a doc without a front-matter block is a problem (``front_matter``)."""

    REQUIRED = "required"
    """A doc without a front-matter block is a problem."""

    OPTIONAL = "optional"
    """A doc may have no front-matter block, and then nothing is required of it."""


class IndexEntryRule(StrEnum):
    """Whether a doc must be listed in its directory's ``index.md`` (``index_entry``)."""

    FOLDER = "folder"
    """The doc must be listed in the ``index.md`` of its own directory."""

    NONE = "none"
    """The doc needs no entry in any ``index.md``."""


class FieldType(StrEnum):
    """The type of the value of a declared front-matter field."""

    TEXT = "text"
    """The value is text, one of the field's ``values`` when it has them."""

    DATE = "date"
    """The value is a calendar date."""


class FieldDefinition(SettingsModel):
    """An extra front-matter field that a table declares under ``fields``, with what its value may be.

    Docs: architecture/docs-tooling.md#layers-doc-kinds-and-rule-options
    """

    # TOML gives an enum's value as text, which strict validation would refuse.
    type: FieldType = Field(default=FieldType.TEXT, strict=False)
    """The type of the field's value."""

    values: list[str] | None = Field(default=None, min_length=1)
    """The texts a text field may take. None means any text."""

    @model_validator(mode="after")
    def _check_values_type(self) -> Self:
        """Return the definition when it gives ``values`` only to a text field.

        Raises:
            PydanticCustomError: A date field has ``values``.
        """
        if self.values is not None and self.type is FieldType.DATE:
            raise make_rule_error(("values",), f'not allowed with type = "{FieldType.DATE}"')
        return self


# in the order of the design's table of rule options
STATUSES_OPTION: RuleOption[tuple[str, ...]] = RuleOption(
    "statuses", list[StatusName], tuple(status.value for status in Status if status is not Status.REDIRECT)
)
"""The values ``status`` may have besides ``redirect``."""

BUILD_TRACKED_OPTION: RuleOption[bool] = RuleOption("build_tracked", bool, True)
"""Whether the doc has a build status."""

REQUIRED_FIELDS_OPTION: RuleOption[tuple[str, ...]] = RuleOption("required_fields", list[str], _METHOD_REQUIRED_FIELDS)
"""The front-matter fields a doc must have."""

RELATED_OWNERS_OPTION: RuleOption[tuple[str, ...]] = RuleOption("related_owners", list[str], ())
"""The layers of which a current doc must name a current build-tracked doc in ``related``.

An empty list means no such rule.
"""

CODE_LINKS_OPTION: RuleOption[CodeLinksRule] = RuleOption(
    "code_links", Annotated[CodeLinksRule, Field(strict=False)], CodeLinksRule.CHECKED
)
"""Whether a link to code that names no code element is reported."""

FRONT_MATTER_OPTION: RuleOption[FrontMatterRule] = RuleOption(
    "front_matter", Annotated[FrontMatterRule, Field(strict=False)], FrontMatterRule.REQUIRED
)
"""Whether a doc without a front-matter block is a problem."""

BODY_CHECKS_OPTION: RuleOption[bool] = RuleOption("body_checks", bool, True)
"""Whether the title rule and the text warnings apply."""

INDEX_ENTRY_OPTION: RuleOption[IndexEntryRule] = RuleOption(
    "index_entry", Annotated[IndexEntryRule, Field(strict=False)], IndexEntryRule.FOLDER
)
"""Whether the doc must be listed in its directory's ``index.md``."""

FIELDS_OPTION: RuleOption[Mapping[str, FieldDefinition]] = RuleOption(
    "fields", dict[str, FieldDefinition], MappingProxyType({})
)
"""The extra front-matter fields whose values are checked, by field name."""

RULE_OPTIONS: Mapping[str, RuleOption[object]] = MappingProxyType(
    {
        option.key: cast(RuleOption[object], option)
        for option in (
            STATUSES_OPTION,
            BUILD_TRACKED_OPTION,
            REQUIRED_FIELDS_OPTION,
            RELATED_OWNERS_OPTION,
            CODE_LINKS_OPTION,
            FRONT_MATTER_OPTION,
            BODY_CHECKS_OPTION,
            INDEX_ENTRY_OPTION,
            FIELDS_OPTION,
        )
    }
)
"""Every rule option, by its key: the one list of the keys that layer and doc kind tables share.

Docs: behavior/layers-and-doc-kinds.md#the-rule-options
"""


class RuleTable(SettingsModel):
    """The rules that span the options of a layer or doc kind table, the base of both table models.

    Each model adds one optional field per rule option, unset when the table leaves the option out.

    Docs: behavior/layers-and-doc-kinds.md#what-each-problem-names
    """

    _BUILT_IN_FIELDS: ClassVar[tuple[str, ...]] = (
        *_METHOD_REQUIRED_FIELDS,
        "milestone",
        "priority",
        "code",
        "redirect_kind",
        "redirect_to",
        "reason",
        "decision",
        "superseded_by",
        "date",
    )
    """The front-matter fields the method defines, which a ``fields`` option cannot declare again.

    Docs: behavior/layers-and-doc-kinds.md#the-rule-options
    """

    @model_validator(mode="after")
    def _check_statuses_are_not_ignored(self) -> Self:
        """Return the table unless it sets ``build_tracked = false`` and names a build status in ``statuses``.

        Such a status would be allowed and then ignored.

        Raises:
            PydanticCustomError: The first build status in ``statuses``, named by its index.
        """
        if getattr(self, BUILD_TRACKED_OPTION.key) is not False:
            return self
        statuses = cast(list[str] | None, getattr(self, STATUSES_OPTION.key))
        for index, status in enumerate(statuses or ()):
            if status in BUILD_STATUSES:
                raise make_rule_error(
                    (STATUSES_OPTION.key, index), f'"{status}" is a build status, and the table is not build-tracked'
                )
        return self

    @model_validator(mode="after")
    def _check_fields_are_not_built_in(self) -> Self:
        """Return the table unless it declares under ``fields`` a field the method defines.

        Raises:
            PydanticCustomError: The first such field, named by its key.
        """
        fields = cast(dict[str, FieldDefinition] | None, getattr(self, FIELDS_OPTION.key))
        for name in fields or ():
            if name in self._BUILT_IN_FIELDS:
                raise make_rule_error(
                    (FIELDS_OPTION.key, name), f'"{name}" is a field of the method and cannot be declared'
                )
        return self

    @property
    def explicit_values(self) -> Mapping[str, object]:
        """The values of the rule options the table sets, by key, as a rule set holds them.

        A list becomes a tuple and a mapping a read-only one, so a rule set gives the type its option declares.
        """
        values: dict[str, object] = {}
        for key in RULE_OPTIONS.keys() & self.model_fields_set:
            value = getattr(self, key)
            if isinstance(value, list):
                value = tuple(cast(list[object], value))
            elif isinstance(value, dict):
                value = MappingProxyType(cast(dict[str, object], value))
            values[key] = value
        return values

    def merge(self, table: Self) -> Self:
        """Return this table with the options and keys that another table sets replaced by its values.

        A key the other table leaves out keeps this table's value, and stays unset when this table leaves it out too.

        Args:
            table: The table that changes this one, such as a project's table with a built-in name.
        """
        return self.model_copy(update={key: getattr(table, key) for key in table.model_fields_set})


class KindKeys(RuleTable):
    """The keys of a doc kind table besides the rule options, the base of the model of a doc kind table."""

    match: list[RelativeGlob] | None = None
    """The globs of the kind's doc paths, relative to ``docs/``. None when the table gives none, which only a
    table with a built-in kind's name may do. ``[]`` turns the kind off."""

    priority: int = 0
    """The kind's rank among the kinds that match one doc: the higher one gives an option's value."""

    def matches(self, path: str) -> bool:
        """Return whether a doc path is of the kind: a whole-path, case-sensitive match of one of its globs.

        A kind without globs matches no path.

        Args:
            path: The doc path relative to ``docs/``.
        """
        doc_path = PurePosixPath(path)
        return any(doc_path.full_match(glob) for glob in self.match or ())


def _make_option_fields() -> dict[str, Any]:
    """Return the field definitions of ``create_model`` for the rule options: each optional, with no default value."""
    return {key: (cast(Any, option.type_) | None, None) for key, option in RULE_OPTIONS.items()}


# layers before doc kinds, the order in which the resolver applies them
LayerTable = create_model("LayerTable", __base__=RuleTable, **_make_option_fields())
"""The model of a ``[layers.<name>]`` table.

Docs: behavior/layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables
"""

KindTable = create_model("KindTable", __base__=KindKeys, **_make_option_fields())
"""The model of a ``[doc_kinds.<name>]`` table.

Docs: behavior/layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables
"""

BUILT_IN_LAYERS: Mapping[str, LayerTable] = MappingProxyType(
    {
        _ROOT_LAYER: LayerTable.model_validate({}),
        "meta": LayerTable.model_validate({}),
        "behavior": LayerTable.model_validate({}),
        "scenarios": LayerTable.model_validate(
            {
                BUILD_TRACKED_OPTION.key: False,
                REQUIRED_FIELDS_OPTION.key: _REQUIRED_FIELDS_WITHOUT_STATUS,
                RELATED_OWNERS_OPTION.key: ["behavior", "ui"],
            }
        ),
        "architecture": LayerTable.model_validate({}),
        "ui": LayerTable.model_validate({}),
        "guides": LayerTable.model_validate({}),
        "agents": LayerTable.model_validate({}),
        "reference": LayerTable.model_validate({}),
    }
)
"""The built-in layer definitions, by layer name, in the built-in order, which is the order of ``llms.txt``.

Docs: behavior/layers-and-doc-kinds.md#built-in-definitions
"""

BUILT_IN_KINDS: Mapping[str, KindTable] = MappingProxyType(
    {
        "glossary": KindTable.model_validate(
            {
                "match": ["**/glossary.md", "**/glossary/**"],
                # Below the 0 of a project kind that sets none, so such a kind wins without a conflict.
                "priority": -1,
                BUILD_TRACKED_OPTION.key: False,
                REQUIRED_FIELDS_OPTION.key: _REQUIRED_FIELDS_WITHOUT_STATUS,
                RELATED_OWNERS_OPTION.key: [],
            }
        ),
    }
)
"""The built-in doc kind definitions, by kind name.

Docs: behavior/layers-and-doc-kinds.md#built-in-definitions
"""


@dataclass(frozen=True)
class RuleSet:
    """The value of every rule option for one doc.

    Docs: behavior/layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out
    """

    values: Mapping[str, object]
    """The value of each rule option, by key. A list option's value is a tuple."""

    def get[T](self, option: RuleOption[T]) -> T:
        """Return the value of a rule option.

        Args:
            option: The option, one of :data:`RULE_OPTIONS`.
        """
        return cast(T, self.values[option.key])


METHOD_RULE_SET = RuleSet(MappingProxyType({key: option.default for key, option in RULE_OPTIONS.items()}))
"""The rule set of the method defaults: that of a doc whose layer and kinds set no option."""


@dataclass(frozen=True)
class PathRules:
    """What the resolver works out from one doc path: its layer, its doc kinds and its rule set."""

    layer: str
    """The layer: the path's first segment, or ``root`` for a doc directly in ``docs/``."""

    is_layer_defined: bool
    """Whether a layer definition has the layer's name. A doc of an undefined layer gets the method defaults."""

    kind_names: tuple[str, ...]
    """The names of the doc kinds whose globs match the path, in the order their options apply."""

    rule_set: RuleSet
    """The value of every rule option for the doc."""


@dataclass(frozen=True, order=True)
class KindConflict:
    """Two doc kinds of equal priority that give one option different values for a doc.

    Docs: behavior/layers-and-doc-kinds.md#kind-conflicts
    """

    kind_names: tuple[str, str]
    """The two kinds, in the order of definition. The later one gives the value."""

    option_key: str
    """The option's key, or ``fields.<field>`` for a field both kinds declare."""

    values: tuple[str, str]
    """The two values as text, in the order of :attr:`kind_names`."""

    first_path: str
    """The smallest doc path, relative to ``docs/``, seen so far that both kinds match."""


class _KindValue(NamedTuple):
    """The value that one matching doc kind gives one option or one declared field."""

    kind_name: str
    priority: int
    value: object


class _KindClash(NamedTuple):
    """Two kinds of the highest priority among those that give one doc an option, with different values."""

    option_key: str
    """The option's key, or ``fields.<field>`` for a declared field."""

    first: _KindValue
    """The value of the kind defined first."""

    second: _KindValue
    """The value of the kind defined later."""


class RuleResolver:
    """The resolver of doc paths: it works out a doc's layer, doc kinds and rule set from its path.

    It applies the layer and doc kind definitions it holds.

    Docs: architecture/docs-tooling.md#layers-doc-kinds-and-rule-options
    Docs: behavior/layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out
    """

    def __init__(self, layer_tables: Mapping[str, LayerTable], kind_tables: Mapping[str, KindTable]) -> None:
        """Hold the definitions the resolver applies.

        Args:
            layer_tables: The layer definitions, by layer name, in their order.
            kind_tables: The doc kind definitions, by kind name, in the order of definition.
        """
        self._layer_tables = layer_tables
        self._kind_tables = kind_tables
        # The kinds in the order their options apply: the lowest priority first, and ties in the order of definition,
        # since sorting is stable.
        self._kinds_in_order = tuple(sorted(kind_tables.items(), key=lambda item: item[1].priority))
        self._rules_by_path: dict[str, PathRules] = {}
        # Each conflict by its two kinds and option, with the smallest path seen.
        self._conflicts_by_key: dict[tuple[tuple[str, str], str], KindConflict] = {}

    @classmethod
    def from_tables(cls, layer_tables: Mapping[str, LayerTable], kind_tables: Mapping[str, KindTable]) -> Self:
        """Return the resolver of the built-in definitions and a project's tables.

        A table with a built-in name changes that definition key by key and keeps its place. The project's other
        tables follow the built-in ones in their order.

        Args:
            layer_tables: The project's ``[layers.<name>]`` tables, by layer name, in the file's order.
            kind_tables: The project's ``[doc_kinds.<name>]`` tables, by kind name, in the file's order.
        """
        merged_layer_tables = dict(BUILT_IN_LAYERS)
        for name, table in layer_tables.items():
            merged_layer_tables[name] = merged_layer_tables[name].merge(table) if name in merged_layer_tables else table
        merged_kind_tables = dict(BUILT_IN_KINDS)
        for name, table in kind_tables.items():
            merged_kind_tables[name] = merged_kind_tables[name].merge(table) if name in merged_kind_tables else table
        return cls(merged_layer_tables, merged_kind_tables)

    @property
    def layers(self) -> tuple[str, ...]:
        """The names of the defined layers: the built-in ones, then the project's in the file's order."""
        return tuple(self._layer_tables)

    @property
    def conflicts(self) -> tuple[KindConflict, ...]:
        """The conflicts between doc kinds met in the paths resolved so far, sorted."""
        return tuple(sorted(self._conflicts_by_key.values()))

    @property
    def definitions_key(self) -> str:
        """A text of the layer and kind definitions, the same for the same definitions in any run."""
        return json.dumps(
            {
                "layers": {name: table.model_dump(mode="json") for name, table in self._layer_tables.items()},
                "doc_kinds": {name: table.model_dump(mode="json") for name, table in self._kind_tables.items()},
            }
        )

    def resolve(self, path: str) -> PathRules:
        """Return the layer, the doc kinds and the rule set of a doc, and note the conflicts between its kinds.

        The rule set starts from the method defaults, takes the options the layer sets, then those of each matching
        kind, from the lowest priority to the highest and, among equal priorities, in the order of definition. The
        declared fields merge by field name in the same order. The answer is kept for the next call with the path.

        Args:
            path: The doc path relative to ``docs/``.
        """
        if path in self._rules_by_path:
            return self._rules_by_path[path]
        layer = path.split("/", 1)[0] if "/" in path else _ROOT_LAYER
        values = dict(METHOD_RULE_SET.values)
        layer_table = self._layer_tables.get(layer)
        if layer_table is not None:
            values.update(layer_table.explicit_values)
        kinds = tuple((name, kind) for name, kind in self._kinds_in_order if kind.matches(path))
        kind_values, clashes = self._pick_kind_values(kinds, values)
        values.update(kind_values)
        for clash in clashes:
            self._note_conflict(path, clash)
        path_rules = PathRules(
            layer,
            is_layer_defined=layer_table is not None,
            kind_names=tuple(name for name, _ in kinds),
            rule_set=RuleSet(MappingProxyType(values)),
        )
        self._rules_by_path[path] = path_rules
        return path_rules

    @classmethod
    def _pick_kind_values(
        cls, kinds: Sequence[tuple[str, KindTable]], layer_values: Mapping[str, object]
    ) -> tuple[dict[str, object], list[_KindClash]]:
        """Return the values that a doc's kinds give its rule options, and the clashes between those kinds.

        Args:
            kinds: The kinds that match the path, by name, in the order their options apply.
            layer_values: The rule set before the kinds, whose declared fields the kinds' fields merge into.
        """
        values_by_key: dict[str, list[_KindValue]] = {}
        values_by_field: dict[str, list[_KindValue]] = {}
        for name, kind in kinds:
            for key, value in kind.explicit_values.items():
                if key == FIELDS_OPTION.key:
                    for field_name, definition in cast(Mapping[str, FieldDefinition], value).items():
                        values_by_field.setdefault(field_name, []).append(_KindValue(name, kind.priority, definition))
                else:
                    values_by_key.setdefault(key, []).append(_KindValue(name, kind.priority, value))
        values: dict[str, object] = {}
        clashes: list[_KindClash] = []
        for key, kind_values in values_by_key.items():
            values[key], option_clashes = cls._pick_value(key, kind_values)
            clashes.extend(option_clashes)
        if values_by_field:
            fields = dict(cast(Mapping[str, FieldDefinition], layer_values[FIELDS_OPTION.key]))
            for field_name, kind_values in values_by_field.items():
                definition, field_clashes = cls._pick_value(f"{FIELDS_OPTION.key}.{field_name}", kind_values)
                fields[field_name] = cast(FieldDefinition, definition)
                clashes.extend(field_clashes)
            values[FIELDS_OPTION.key] = MappingProxyType(fields)
        return values, clashes

    @staticmethod
    def _pick_value(option_key: str, kind_values: Sequence[_KindValue]) -> tuple[object, list[_KindClash]]:
        """Return the value of the last of the kinds that give an option, with the clashes among those kinds.

        Only the kinds of the highest priority are compared, since a lower one's value is replaced anyway.

        Args:
            option_key: The option's key, or ``fields.<field>`` for a declared field.
            kind_values: The kinds that give the option a value, in the order their options apply.
        """
        winner = kind_values[-1]
        top_values = [kind_value for kind_value in kind_values if kind_value.priority == winner.priority]
        clashes: list[_KindClash] = []
        for index, first in enumerate(top_values):
            for second in top_values[index + 1 :]:
                if first.value != second.value:
                    clashes.append(_KindClash(option_key, first, second))
        return winner.value, clashes

    def _note_conflict(self, path: str, clash: _KindClash) -> None:
        """Keep the conflict of a clash between two kinds, with the smallest path seen.

        Args:
            path: The doc path relative to ``docs/`` that both kinds match.
            clash: The two kinds' values of one option for that doc.
        """
        kind_names = (clash.first.kind_name, clash.second.kind_name)
        known_conflict = self._conflicts_by_key.get((kind_names, clash.option_key))
        if known_conflict is not None and known_conflict.first_path <= path:
            return
        self._conflicts_by_key[(kind_names, clash.option_key)] = KindConflict(
            kind_names,
            clash.option_key,
            (self._describe_value(clash.first.value), self._describe_value(clash.second.value)),
            path,
        )

    @staticmethod
    def _describe_value(value: object) -> str:
        """Return an option's value as a conflict names it: text as it is, anything else as JSON.

        Args:
            value: The value as a rule set holds it.
        """
        if isinstance(value, str):
            return value
        if isinstance(value, FieldDefinition):
            return json.dumps(value.model_dump(mode="json", exclude_none=True))
        return json.dumps(value)
