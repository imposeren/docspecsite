"""The base of the settings models of ``docspecsite.toml``, and the problems made from their validation errors.

Docs: architecture/docs-tooling.md#configuration
Docs: behavior/configuration.md#what-an-invalid-setting-does
"""

from collections.abc import Iterable, Sequence
from pathlib import PurePosixPath
from typing import Annotated, ClassVar

from pydantic import AfterValidator, BaseModel, ConfigDict, ValidationError
from pydantic_core import PydanticCustomError

_KEY_MARKER = "[key]"
"""The last item of an error's ``loc`` when the error is about a mapping's key, which the item before it holds."""

_SETTINGS_RULE_ERROR_TYPE = "settings_rule"
"""The error type of a broken rule of a settings model, which :func:`make_rule_error` gives."""


class SettingsModel(BaseModel):
    """The base of every settings model: it refuses unknown keys, never converts a value's type, and is frozen.

    Docs: architecture/docs-tooling.md#configuration
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True, frozen=True)
    """Refuse unknown keys, never convert a value's type, and freeze the model."""


def _format_key_path(loc: Sequence[str | int]) -> str:
    """Return the dotted path of a setting, as a problem names it.

    A key that holds a ``.`` is written in double quotes, as TOML writes it, and a list index in brackets after its
    key, such as ``code_components."example.api"[0]``.

    Args:
        loc: The keys and list indexes from the file's top level down to the setting, as a validation error's
            ``loc`` gives them.
    """
    path = ""
    for item in loc:
        if isinstance(item, int):
            path += f"[{item}]"
        else:
            key = f'"{item}"' if "." in item else item
            path = f"{path}.{key}" if path else key
    return path


def make_rule_error(key_path: tuple[str | int, ...], reason: str) -> PydanticCustomError:
    """Return the error a settings model raises when one of its rules that spans values is broken.

    Args:
        key_path: The keys and list indexes of the setting at fault, relative to the model, so that the problem
            names that setting and not only the model.
        reason: What is wrong, the text the problem gives after the path.
    """
    return PydanticCustomError(_SETTINGS_RULE_ERROR_TYPE, "{reason}", {"key_path": key_path, "reason": reason})


def describe_validation_error(error: ValidationError) -> tuple[str, ...]:
    """Return one problem text per error of a settings validation, in pydantic's order.

    Each reads ``<dotted path>: <what is wrong>``: an unknown setting, a required setting, the validator's own text for
    a value it rejects, the reason of a broken rule (whose path is the model's followed by the setting at fault), or
    else pydantic's message. A wrong mapping key is named by the path of its mapping, and the problem gives the key.

    Args:
        error: The error of validating the root settings model, so that each path starts at the file's top level.
    """
    problems: list[str] = []
    for details in error.errors():
        loc = details["loc"]
        error_type = details["type"]
        if error_type == "extra_forbidden":
            reason = "unknown setting"
        elif error_type == "missing":
            reason = "required setting"
        elif error_type == "value_error":
            # pydantic's message puts "Value error, " before the validator's own text.
            reason = str(details["ctx"]["error"])
        elif error_type == _SETTINGS_RULE_ERROR_TYPE:
            loc = (*loc, *details["ctx"]["key_path"])
            reason = str(details["ctx"]["reason"])
        else:
            reason = details["msg"]
        if loc and loc[-1] == _KEY_MARKER:
            *loc, key, _ = loc
            reason = f'name "{key}": {reason}'
        problems.append(f"{_format_key_path(loc)}: {reason}")
    return tuple(problems)


def _normalize_relative_glob(entry: str) -> str:
    """Return a path glob relative to a root, normalized as a POSIX path, so ``./src`` becomes ``src``.

    ``./`` becomes ``.``, the root itself.

    Args:
        entry: The glob as the settings give it.

    Raises:
        ValueError: The entry is empty, absolute or holds ``..``, so it may lead outside the root.
    """
    path = PurePosixPath(entry)
    if not entry or path.is_absolute() or ".." in path.parts:
        raise ValueError('must be a non-empty relative path without ".."')
    return path.as_posix()


type RelativeGlob = Annotated[str, AfterValidator(_normalize_relative_glob)]
"""A path glob relative to a root, which may not lead outside it, normalized as a POSIX path."""


def matches_any_glob(path: str, globs: Iterable[RelativeGlob]) -> bool:
    """Return whether one of the globs matches the whole path, case-sensitively; without globs, none does.

    Args:
        path: The POSIX path, relative to the root that the globs are relative to.
        globs: The globs of a setting.
    """
    posix_path = PurePosixPath(path)
    return any(posix_path.full_match(glob) for glob in globs)
