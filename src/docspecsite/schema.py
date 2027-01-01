"""The front-matter rules of docs, and the file-name rule of ADRs.

Docs: meta/front-matter.md
Docs: meta/lifecycle.md
Docs: meta/structure.md#adr-ids
"""

import datetime
import re
from collections.abc import Collection, Mapping
from types import MappingProxyType
from typing import Annotated, Any, Literal, NamedTuple

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, create_model

from .docs import (
    Doc,
    DocStatus,
    Priority,
    is_dir_index,
    is_str_list,
)
from .problems import DocCheck, Problem
from .rules import (
    FIELDS_OPTION,
    FRONT_MATTER_OPTION,
    REQUIRED_FIELDS_OPTION,
    FieldDefinition,
    FieldType,
    FrontMatterRule,
)
from .statuses import BUILD_STATUSES, Status
from .vocabulary import Vocabulary
from .warning_kinds import WarningKindName

type _FieldsKey = tuple[tuple[str, FieldType, tuple[str, ...] | None], ...]
"""A set of field definitions as a key: each field's name, type and values, sorted by name."""

ADR_DIR = "architecture/decisions/"
ADR_NAME_PATTERN = re.compile(r"^(?P<prefix>[A-Z]+)-\d{4}-[a-z0-9]+(-[a-z0-9]+)*\.md$")

STATUS_NOTES: Mapping[str, Status] = MappingProxyType(
    {"Not built yet.": Status.SPECIFIED, "Changed, not built yet.": Status.CHANGED, "Built.": Status.IMPLEMENTED}
)
"""Status note labels, each with the status it announces.

Docs: behavior/status-notes.md#requirements
"""


def is_valid_status(status: DocStatus) -> bool:
    """Return whether a status is one allowed value, or a list of two or more distinct values that may be combined.

    Docs: behavior/status-notes.md#requirements

    Args:
        status: Status of a doc to validate. It knows which values the doc allows.
    """
    values = status.values
    if status.is_single:
        return values[0] in status.allowed_values
    return (
        bool(values)
        and len(set(values)) == len(values)
        and all(value in status.allowed_list_values for value in values)
    )


def make_status_edit_hint(edit: str, status: DocStatus) -> str:
    """Return a hint that changes the ``status`` field, naming the change and the whole field as it then reads.

    For example ``add "changed" to "status" so it reads "status: [implemented, changed]"``.

    Docs: architecture/docs-tooling.md#problems-and-hints

    Args:
        edit: The change, as the words that come before ``"status"``, such as ``remove "draft" from``.
        status: Status the doc has after the change.
    """
    return f'{edit} "status" so it reads "status: {status.format_yaml()}"'


def describe_milestone_problem(milestone: object, vocab: Vocabulary) -> str | None:
    """Return the message for a milestone that the roadmap does not list, or None when it lists it.

    Docs: behavior/status-notes.md#requirements

    Args:
        milestone: Milestone as written in a doc's front matter or in a milestone note.
        vocab: Vocabulary with the milestones of the roadmap.
    """
    if milestone in vocab.milestones:
        return None
    return f'unknown milestone "{milestone}" (milestones are listed in roadmap.md)'


def describe_enum_problem(field_name: str, value: object, allowed: Collection[str]) -> str | None:
    """Return the message for a value outside the allowed ones of a field, or None for an allowed value.

    Args:
        field_name: Name of the front-matter field, also when a section note gives the value.
        value: Value as written in a doc.
        allowed: Values the field may take. The message lists them.
    """
    if value in allowed:
        return None
    return f'"{field_name}" must be one of: {", ".join(allowed)}'


def is_adr(path: str) -> bool:
    """Return whether a path is an architecture decision record.

    Every doc under ``architecture/decisions/`` other than an ``index.md`` is one, whether or not its file name
    follows the ADR naming rule.

    Args:
        path: Doc path relative to ``docs/``.
    """
    return path.startswith(ADR_DIR) and not is_dir_index(path)


class _FieldModel(NamedTuple):
    """The model that checks the declared fields of a doc, with what each field takes as its problems say it."""

    model: type[BaseModel]
    rule_texts: Mapping[str, str]  # by field name, such as "a date (YYYY-MM-DD)"


class FrontMatterValidator(DocCheck):
    """The validator of docs' front matter and ADR file names, holding what the rules depend on in one run.

    Docs: behavior/layers-and-doc-kinds.md#the-rule-options
    """

    FIELD_MODEL_CONFIG: ConfigDict = ConfigDict(strict=True, extra="ignore")
    """The configuration of a declared fields' model: strict, so a number is not read as text, and ignoring the
    fields nobody declared, which the method allows."""

    vocab: Vocabulary
    """See :meth:`__init__`."""

    adr_prefixes: tuple[str, ...]
    """See :meth:`__init__`."""

    layer_names: tuple[str, ...]
    """See :meth:`__init__`."""

    def __init__(self, vocab: Vocabulary, adr_prefixes: tuple[str, ...], layer_names: tuple[str, ...]) -> None:
        """Prepare the validation of the docs of one run.

        Args:
            vocab: Components and milestones that ``components`` and ``milestone`` may name.
            adr_prefixes: Prefixes an ADR file name may start with: the external ones and the repository's own one;
                empty when none is configured, which every ADR file name breaks.
            layer_names: The names of the defined layers, in their order: the values ``layer`` may take.
        """
        self.vocab = vocab
        self.adr_prefixes = adr_prefixes
        self.layer_names = layer_names
        # One model per distinct set of field definitions, built on first use and shared for the run.
        self._field_models: dict[_FieldsKey, _FieldModel] = {}

    def check(self, doc: Doc) -> list[Problem]:
        """Check the front matter and, for an ADR, the file name of a doc against the rules and return the problems.

        A doc whose front matter did not load gets its loading error as a problem, first, without a line number,
        unless the doc has no front-matter block and its rule set makes the block optional. Its front matter is not
        checked, but its file name is. All other problems are reported on line 1: those of the method's fields, then
        those of the fields the doc's rule set declares.

        Args:
            doc: Doc whose front matter is checked. Its rules give the expected layer, the required and declared
                fields and the allowed statuses. Its path decides whether ADR rules apply.
        """
        problems = [Problem(doc.path, None, doc.error)] if doc.error and self._should_report_load_error(doc) else []
        adr_name_message = self.describe_adr_name_problem(doc.path)
        if adr_name_message is not None:
            problems.append(Problem(doc.path, 1, adr_name_message))
        if doc.front_matter is not None:
            problems.extend(FrontMatterCheck(doc, self.vocab, self.layer_names).find_problems())
            problems.extend(self._find_declared_field_problems(doc, doc.front_matter))
        return problems

    @staticmethod
    def _should_report_load_error(doc: Doc) -> bool:
        """Return whether a doc's front-matter loading error is a problem: always, but for a missing optional block.

        Args:
            doc: Doc whose front matter did not load.
        """
        return doc.has_front_matter_block or doc.get_rule(FRONT_MATTER_OPTION) is FrontMatterRule.REQUIRED

    def _find_declared_field_problems(self, doc: Doc, front_matter: Mapping[str, object]) -> list[Problem]:
        """Return a problem on line 1 for each field the doc's rule set declares whose value the field does not take.

        A field is checked only when it is present.

        Args:
            doc: Doc whose declared fields are checked.
            front_matter: The doc's loaded front matter.
        """
        field_definitions = doc.get_rule(FIELDS_OPTION)
        if not field_definitions:
            return []
        field_model = self._make_field_model(field_definitions)
        try:
            field_model.model.model_validate(front_matter)
        except ValidationError as error:
            problems: list[Problem] = []
            for details in error.errors():
                # loc is (alias,): the model is flat and validates by alias, the field's front-matter name.
                name = str(details["loc"][0])
                problems.append(
                    Problem(doc.path, 1, f'"{name}" must be {field_model.rule_texts[name]}, not "{details["input"]}"')
                )
            return problems
        return []

    def _make_field_model(self, field_definitions: Mapping[str, FieldDefinition]) -> _FieldModel:
        """Return the model of a set of declared fields, built once per distinct set in a run and then reused.

        A text field takes text, one of its ``values`` when it has them. A date field takes what the calendar-date test
        of ADR dates accepts.

        Args:
            field_definitions: The declared fields, by name.
        """
        fields_key = tuple(
            (name, definition.type, None if definition.values is None else tuple(definition.values))
            for name, definition in sorted(field_definitions.items(), key=lambda item: item[0])
        )
        if fields_key in self._field_models:
            return self._field_models[fields_key]
        field_specs: dict[str, Any] = {}
        rule_texts: dict[str, str] = {}
        for index, (name, definition) in enumerate(field_definitions.items()):
            if definition.type is FieldType.DATE:
                # pydantic's strict date type would refuse the YYYY-MM-DD text that an ADR's date may be.
                value_type: object = Annotated[Any, AfterValidator(self._require_calendar_date)]
                rule_texts[name] = "a date (YYYY-MM-DD)"
            elif definition.values is not None:
                # A Literal of values known only at run time, which pydantic reads like any other Literal.
                value_type = Literal[tuple(definition.values)]  # pyrefly: ignore[invalid-literal]
                rule_texts[name] = f"one of: {', '.join(definition.values)}"
            else:
                value_type = str
                rule_texts[name] = "text"
            # Named by an alias, since a field's name need not be a valid or free attribute name of a model.
            field_specs[f"field_{index}"] = (value_type, Field(default=None, alias=name))
        field_model = _FieldModel(
            create_model("DeclaredFields", __config__=self.FIELD_MODEL_CONFIG, **field_specs), rule_texts
        )
        self._field_models[fields_key] = field_model
        return field_model

    @staticmethod
    def _require_calendar_date(value: object) -> object:
        """Return a declared date field's value when it is a calendar date.

        Args:
            value: The field's value as YAML loaded it.

        Raises:
            ValueError: The value is not a calendar date.
        """
        if not FrontMatterCheck.is_iso_date(value):
            raise ValueError("not a calendar date")
        return value

    def describe_adr_name_problem(self, path: str) -> str | None:
        """Return the message for an ADR whose path is not ``architecture/decisions/<PREFIX>-NNNN-<slug>.md``.

        The prefix must be one of the known ADR prefixes. Return None for a valid name and for a doc that is not an
        ADR.

        Args:
            path: Doc path relative to ``docs/``.
        """
        if not is_adr(path):
            return None
        name_match = ADR_NAME_PATTERN.match(path.removeprefix(ADR_DIR))
        if name_match is not None and name_match["prefix"] in self.adr_prefixes:
            return None
        return (
            "ADR file name must be <PREFIX>-NNNN-<slug>.md, with a PREFIX set by adr_prefix or external_adr_prefixes "
            f"in docspecsite.toml (set now: {', '.join(self.adr_prefixes) or 'none'})"
        )


class FrontMatterCheck:
    """One check of a doc's parsed front matter, holding the problems of the rule violations it found."""

    IGNORED_IMPLEMENTED_MESSAGE: str = (
        '"implemented" in "status" is ignored: this doc has no build status, so nobody keeps the value true and it '
        "can mislead a reader"
    )
    """Message of the warning about an ``implemented`` status in a doc without a build status."""

    REDIRECT_KINDS: tuple[str, ...] = (
        "renamed",
        "moved",
        "became-directory",
        "merged",
        "split",
        "replaced",
        "removed",
    )
    """Values ``redirect_kind`` may have."""

    # Method fields by the type of their value
    LIST_FIELDS: tuple[str, ...] = ("components", "tags", "related")
    """Method fields whose value must be a list of strings."""

    TEXT_FIELDS: tuple[str, ...] = ("title", "summary")
    """Method fields whose value must be non-empty text."""

    # Value patterns
    DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    """Pattern of a ``date`` given as text: ``YYYY-MM-DD``."""

    TAG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
    """Pattern of a valid tag: lowercase words joined by hyphens."""

    # Found so far
    problems: list[Problem]
    """Problems of the violations found so far, in the order they were found."""

    # Arguments of __init__
    doc: Doc
    """See :meth:`__init__`."""

    vocab: Vocabulary
    """See :meth:`__init__`."""

    layer_names: tuple[str, ...]
    """See :meth:`__init__`."""

    def __init__(self, doc: Doc, vocab: Vocabulary, layer_names: tuple[str, ...]) -> None:
        """Prepare the check of a doc's front matter.

        Args:
            doc: Doc whose front matter parsed. Its rules give the expected layer, its path decides whether ADR rules
                apply and is the path the problems are reported on.
            vocab: Components and milestones that ``components`` and ``milestone`` may name.
            layer_names: The names of the defined layers, in their order: the values ``layer`` may take.
        """
        self.doc = doc
        self.vocab = vocab
        self.layer_names = layer_names
        self.problems = []

    @property
    def front_matter(self) -> dict[str, object]:
        """The doc's parsed front matter, by field name; empty for a doc whose front matter did not parse."""
        return self.doc.front_matter or {}

    @staticmethod
    def is_non_blank_str(value: object) -> bool:
        """Return whether a value is a string with some non-blank text.

        Args:
            value: Front-matter value of a field that must be non-empty text, such as ``title`` or ``reason``.
        """
        return isinstance(value, str) and value.strip() != ""

    @property
    def _layer_hint(self) -> str | None:
        """The hint of a ``layer`` problem: to define the doc's layer, below a directory no layer definition names.

        None for a doc of a defined layer.
        """
        if self.doc.rules.is_layer_defined:
            return None
        return f'define the layer in docspecsite.toml as "[layers.{self.doc.rules.layer}]"'

    def find_problems(self) -> list[Problem]:
        """Return the front matter's rule violations as problems, all on line 1 of the doc.

        A check covers one doc once: call this a single time per :class:`FrontMatterCheck`.
        """
        self.check_field_types()
        self.check_enum("layer", self.layer_names, self.front_matter, hint=self._layer_hint)
        self.check_status()
        self.check_enum("priority", Priority, self.doc.status.roadmap_front_matter)
        self.check_layer()
        self.check_components()
        self.check_tags()
        self.check_milestone()
        self.check_redirect_rules()
        self.check_adr_rules()
        self.check_ignored_statuses()
        return self.problems

    def check_field_types(self) -> None:
        """Record each required field that is missing, and each text or list field whose value has the wrong type.

        The required fields are those of the doc's rule set. A present field is checked whether or not it is required.
        """
        front_matter = self.front_matter
        for field in self.doc.get_rule(REQUIRED_FIELDS_OPTION):
            if field not in front_matter:
                self.report(f'missing required field "{field}"')
        for field in self.TEXT_FIELDS:
            if field in front_matter and not self.is_non_blank_str(front_matter[field]):
                self.report(f'"{field}" must be a non-empty string')
        for field in (*self.LIST_FIELDS, "code"):
            if field in front_matter and not is_str_list(front_matter[field]):
                self.report(f'"{field}" must be a list of strings')

    def check_layer(self) -> None:
        """Record a violation if a valid ``layer`` is not the one the doc's directory decides."""
        layer = self.front_matter.get("layer")
        expected_layer = self.doc.rules.layer
        if layer in self.layer_names and layer != expected_layer:
            self.report(f'layer "{layer}" does not match the directory (expected "{expected_layer}")', self._layer_hint)

    def check_components(self) -> None:
        """Record each component in ``components`` that the vocabulary does not know."""
        components = self.front_matter.get("components")
        if is_str_list(components):
            for component in components:
                if component not in self.vocab.components:
                    self.report(f'unknown component "{component}" (add it to architecture/components.md)')

    def check_tags(self) -> None:
        """Record each tag in ``tags`` that is not lowercase words joined by hyphens."""
        tags = self.front_matter.get("tags")
        if is_str_list(tags):
            for tag in tags:
                if not self.TAG_PATTERN.match(tag):
                    self.report(f'tag "{tag}" must be lowercase words separated by "-"')

    def check_milestone(self) -> None:
        """Record a violation if the doc names a milestone that the vocabulary does not know."""
        roadmap_front_matter = self.doc.status.roadmap_front_matter
        if "milestone" in roadmap_front_matter:
            message = describe_milestone_problem(roadmap_front_matter["milestone"], self.vocab)
            if message is not None:
                self.report(message)

    def report(self, message: str, hint: str | None = None, *, kind_name: WarningKindName | None = None) -> None:
        """Record a violation, or a warning, as a problem on line 1 of the doc.

        Args:
            message: What is wrong, for the user.
            hint: How to fix this particular case; None for no hint.
            kind_name: The name of the warning's kind; None for a broken rule.
        """
        self.problems.append(Problem(self.doc.path, 1, message, kind_name=kind_name, hint=hint))

    def check_enum(
        self, field_name: str, allowed: Collection[str], fields: Mapping[str, object], *, hint: str | None = None
    ) -> None:
        """Record a violation if the field is present with a value outside the allowed ones.

        Args:
            field_name: Name of the front-matter field to check. Nothing is recorded when the doc lacks it.
            allowed: Values the field may take. The message lists them.
            fields: The fields to read it from: the front matter, or the one the doc's status reads the milestone
                and the priority from.
            hint: How to fix the violation. None means no hint.
        """
        if field_name in fields:
            message = describe_enum_problem(field_name, fields[field_name], allowed)
            if message is not None:
                self.report(message, hint)

    def check_status(self) -> None:
        """Record the violations of the ``status`` rules, with hints that fix them where a fix is clear.

        A missing ``status`` is left to the required-field rule, and one whose values were all left out, in a doc
        without a build status, counts as not written. A status that is wrong as a whole, such as a single value the
        doc does not allow, is one violation without a hint, which lists the allowed values. Otherwise each value of a
        list that the doc does not allow is one violation. When there is none, each value that is not a build status
        combined with other values is one violation, then each value listed more than once, in doc order.

        Docs: behavior/status-notes.md#requirements
        Docs: behavior/docs-format.md#docs-without-a-build-status
        """
        status = self.doc.status
        if not status.is_written or is_valid_status(status):
            return
        if self._is_status_wrong_as_a_whole(status):
            list_values = status.allowed_list_values
            list_part = f", or a list of distinct values from: {', '.join(list_values)}" if list_values else ""
            self.report(f'"status" must be one of: {", ".join(status.allowed_values)}{list_part}')
            return
        refused_values = [value for value in dict.fromkeys(status.values) if value not in status.allowed_values]
        for value in refused_values:
            self.report(f'"{value}" in "status" is not allowed here, allowed: {", ".join(status.allowed_values)}')
        if refused_values:
            return
        distinct_status = status.remove_duplicates()
        if not distinct_status.is_single:
            for value in distinct_status.values:
                if value not in BUILD_STATUSES:
                    removal = make_status_edit_hint(f'remove "{value}" from', distinct_status.remove_value(value))
                    self.report(
                        f'"{value}" is combined with other statuses in "status"',
                        hint=f'write "status: {value}", or {removal}',
                    )
        for value in distinct_status.values:
            if status.values.count(value) > 1:
                self.report(
                    f'"{value}" is listed twice in "status"',
                    hint=make_status_edit_hint(f'remove the duplicate "{value}" from', distinct_status),
                )

    @staticmethod
    def _is_status_wrong_as_a_whole(status: DocStatus) -> bool:
        """Return whether a status that is not valid gets one violation that lists the allowed values.

        That is any such status in a doc without a build status. In other docs it is a single value, no value, and a
        list with a value that neither the method defines nor the doc allows.

        Args:
            status: A written status that is not valid.
        """
        if not status.is_build_tracked or status.is_single or not status.values:
            return True
        return any(value not in status.allowed_values and value not in Status for value in status.values)

    def check_ignored_statuses(self) -> None:
        """Record the warning about an ignored ``implemented`` status, once, in a doc without a build status.

        Docs: behavior/docs-format.md#docs-without-a-build-status
        Docs: behavior/commands/check.md#docs-without-a-build-status
        """
        if Status.IMPLEMENTED not in self.doc.status.ignored_values:
            return
        self.report(self.IGNORED_IMPLEMENTED_MESSAGE, kind_name=WarningKindName.IGNORED_BUILD_STATUS)

    def check_redirect_rules(self) -> None:
        """Record any violations of the rules for ``redirect_*`` fields and ``reason``."""
        front_matter = self.front_matter
        if not self.doc.is_redirect:
            for field in ("redirect_kind", "redirect_to"):
                if field in front_matter:
                    self.report(f'"{field}" is only allowed with status: redirect')
            return
        kind = front_matter.get("redirect_kind")
        if kind is None:
            self.report('status: redirect needs "redirect_kind"')
        elif kind not in self.REDIRECT_KINDS:
            self.report(f'"redirect_kind" must be one of: {", ".join(self.REDIRECT_KINDS)}')
        if not self.is_non_blank_str(front_matter.get("reason")):
            self.report('status: redirect needs "reason" (one sentence)')
        self.check_redirect_target(kind)

    def check_redirect_target(self, kind: object) -> None:
        """Record a violation if ``redirect_to`` is missing, present or of the wrong form for the redirect's kind.

        Args:
            kind: The doc's ``redirect_kind`` value as YAML loaded it; None when the doc has none.
        """
        target = self.front_matter.get("redirect_to")
        if kind == "removed":
            if target is not None:
                self.report('redirect_kind: removed has no replacement, so no "redirect_to"')
        elif target is None:
            self.report('status: redirect needs "redirect_to"')
        elif kind == "split" and not (is_str_list(target) and target):
            self.report('"redirect_to" must be a list of paths for redirect_kind: split')
        elif not (self.is_non_blank_str(target) or (is_str_list(target) and target)):
            self.report('"redirect_to" must be a path or a list of paths')

    @staticmethod
    def is_iso_date(value: object) -> bool:
        """Return whether a value is a calendar date: a ``date`` (not a ``datetime``) or ``YYYY-MM-DD`` text.

        Args:
            value: A front-matter value as YAML loaded it, such as an ADR's ``date``.
        """
        if isinstance(value, datetime.datetime):
            return False
        if isinstance(value, datetime.date):
            return True
        if not (isinstance(value, str) and FrontMatterCheck.DATE_PATTERN.match(value)):
            return False
        try:
            datetime.date.fromisoformat(value)
        except ValueError:
            return False
        return True

    def check_adr_rules(self) -> None:
        """Record any violations of the ADR rules for ``date`` and ``superseded_by``, and the old ``decision`` field.

        The doc's path decides whether it is an ADR. The old field is a violation in a doc that is not one, and a
        warning in an ADR.
        """
        front_matter = self.front_matter
        if not is_adr(self.doc.path):
            for field in ("decision", "date", "superseded_by"):
                if field in front_matter:
                    self.report(f'"{field}" is only for ADRs (architecture/decisions/<PREFIX>-NNNN-<slug>.md)')
            return
        if "decision" in front_matter:
            self.report(self._make_old_decision_message(), kind_name=WarningKindName.OLD_DECISION_FIELD)
        date = front_matter.get("date")
        if date is None:
            self.report('ADR needs "date" (YYYY-MM-DD)')
        elif not self.is_iso_date(date):
            self.report('"date" must be YYYY-MM-DD')
        self.check_superseded_by()

    @property
    def _is_superseded_in_old_field(self) -> bool:
        """Whether the old ``decision`` field says that another ADR replaced this one."""
        return self.front_matter.get("decision") == Status.SUPERSEDED

    def _make_old_decision_message(self) -> str:
        """Return the message of the warning about an ADR's old ``decision`` field, with the edit to make.

        The edit names a new status only where the old field says something that the status does not. The edit is in
        the message, since a warning is printed without its hint.

        Docs: behavior/check-warnings.md#front_matterold_decision_field
        """
        status = self.doc.status
        # Also true without any value, which is a missing status.
        may_be_still_open = all(
            value == Status.SPECIFIED or value not in status.allowed_values for value in status.values
        )
        if self.front_matter["decision"] == Status.PROPOSED and may_be_still_open:
            edit = f'write "status: {Status.PROPOSED}" in its place'
        elif self._is_superseded_in_old_field and not (status.is_superseded or status.is_redirect):
            edit = f'write "status: {Status.SUPERSEDED}" in its place'
        else:
            edit = "remove it"
        return f'"decision" is no longer used: {edit}'

    def check_superseded_by(self) -> None:
        """Record a violation if ``superseded_by`` is missing from a superseded ADR, or present in any other.

        An ADR whose old ``decision`` field is ``superseded`` may have it with any status, since it is still in the old
        form, and the warning about that field says how to change it.
        """
        superseded_by = self.front_matter.get("superseded_by")
        if self.doc.status.is_superseded:
            if not self.is_non_blank_str(superseded_by):
                self.report('status: superseded needs "superseded_by"')
        elif superseded_by is not None and not self._is_superseded_in_old_field:
            self.report('"superseded_by" is only for ADRs with status: superseded')
