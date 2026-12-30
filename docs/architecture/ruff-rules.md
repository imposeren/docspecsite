---
title: Ruff rules
summary: The Ruff rules every Python file is checked against, and how the project adapts them in its own settings.
layer: architecture
status: implemented
milestone: foundation
priority: should
components: [quality-gate]
tags: [quality, python, ruff, linting]
related:
  - architecture/quality-gate.md
  - architecture/decisions/PYCHK-0001-prebuilt-python-checks.md
---

# Ruff rules

[Ruff](https://docs.astral.sh/ruff/) is the Python linter and formatter that the commit hooks run ([quality-gate.md](quality-gate.md)).
Its rules come from a base the template owns, which the project's own settings extend ([PYCHK-0001](decisions/PYCHK-0001-prebuilt-python-checks.md)).

## Building blocks

### Where the rules live

| File | Owner | Holds |
| -- | -- | -- |
| `ruff-base.toml` (project root) | the template; the project never edits it | line length 120, the rule sets below, the tests exemption, the docstring convention and the relative-import level, written for Ruff 0.17.3 |
| `pyproject.toml`, `[tool.ruff]` | the project | `extend = "ruff-base.toml"`, then the project's own settings ([below](#a-projects-own-settings)) |

- Changes to the base and to this doc arrive together with `copier update` (Copier's command that brings a project up to a newer template release); the project fixes new findings in a commit of its own.
- The base's name and place are fixed: the `extend` line names it, and its tests pattern is matched from the directory it sits in.
- The base sets a Ruff version floor, `required-version = ">=0.17.3"`, so an older Ruff stops at once with a version message instead of failing on rule names it does not know.
  It is the one base setting a project cannot override.
  After an update raises it, Ruff stops until the project raises its two Ruff pins: the dev dependency in `pyproject.toml` and the hook's `rev` in `.pre-commit-config.yaml`.
  The floor has no upper bound, so a project may move to a newer Ruff before the template does; it then sees Ruff's own messages for rules that were renamed or removed.

### Ruff rule sets

The base extends Ruff's default rule set with the rule sets below (`extend-select`, never `select`, which would replace the defaults).
The default set is the one the pinned Ruff version enables when no rules are selected: rules that catch likely bugs and outdated or needlessly complex code (from Pyflakes, flake8-bugbear, Pylint's error checks, pyupgrade, refurb, flake8-simplify, Ruff's own `RUF` rules and others), listed on [Ruff's default rules page](https://docs.astral.sh/ruff/default-rules/).
A Ruff upgrade can add rules to it; the upgrade fixes their hits in its own commit.
The rule sets below are listed even where the default set already has some of their rules, so they stay checked if a later default set drops them:

- `E`, `W`: pycodestyle errors and warnings: indentation, whitespace, line length, statement layout.
- `F`: Pyflakes: undefined and unused names, unused imports, invalid syntax-level constructs.
- `I`: import sorting into sections (see below).
- `UP`: pyupgrade: newer syntax where the project's Python version allows it (e.g. `list[int]` instead of `List[int]`).
- `B`: flake8-bugbear: likely bugs, such as mutable default arguments or calls in defaults.
- `N`: pep8-naming: naming conventions, e.g. `CamelCase` classes and exception names ending in `Error`.
- `ISC`: implicit string concatenation: long strings are split as adjacent literals in parentheses, not joined with `+`.
- `S101`: no `assert` outside tests, since it disappears under `python -O`.
  Tests are exempt (below).
- `BLE001`: no catch-all `except Exception`.
  A deliberate one carries a `# noqa: BLE001` with its reason.
- `PLW0603`: no `global` statements.
- `TID252`: relative imports only one level deep (`from .x`, never `from ..x`).
- `D1`: public modules, classes, functions and methods have a docstring.
  Tests are exempt (below).
- `D205`, `D212`: a docstring's summary is one line that starts on the line of the opening quotes, followed by a blank line.
- `D417`: every parameter is documented in the `Args:` section of a docstring (Google convention, set in the base).
- `PLC0415`: imports sit at the top of the module.
  A deliberate import inside a function is for an optional dependency and carries a `# noqa: PLC0415` with its reason.
- `ERA001`: no commented-out code.
- `TD003`: a `TODO` comment links to an issue.
- `C901`, `PLR0912`, `PLR0915`: size limits per function, at Ruff's defaults: McCabe complexity at most 10, at most 12 branches, at most 50 statements.
  A function kept over a limit carries a `# noqa: <code>` with its reason.
- `RUF006`: a started `asyncio` task is kept in a variable or a collection, since the event loop does not keep it alive.
- `ASYNC212`, `ASYNC240`, `ASYNC250`: no blocking `httpx` call, no blocking call of `os.path` or `pathlib.Path` and no `input()` in an `async` function.
  The default set has the checks of other blocking calls, such as `time.sleep` and `open`.

Imports come in four blank-line-separated sections: standard library, third-party, first-party (the project's own package, as the tests import it), and the package's own modules as single-dot relative imports (`from .x import …`; `from ..x` is not allowed).

Files under any `tests` directory (`**/tests/**`) are exempt from `S101` and `D1`: tests use `assert`, and test functions need no docstring.

## Fixed in place and seams

### A project's own settings

A project changes the rules in `[tool.ruff]` of its `pyproject.toml`, below the `extend` line, and never in the base.
Each Ruff setting there combines with the base as follows:

| Ruff setting in the project's `pyproject.toml` | Effect on the base | Use it? |
| -- | -- | -- |
| `extend-select` | stacks: its rules are added after the base's | yes |
| `ignore` | adds to the ignored rules, also ones the base selects | yes |
| `extend-per-file-ignores` | adds exemptions to the base's | yes |
| `per-file-ignores` | replaces all of the base's exemptions | only to drop one of them on purpose, restating those the project keeps |
| `select` | resets the baseline to its own list and drops the base's ignores | never |
| a scalar (`line-length`) or one key of an option table (`[tool.ruff.lint.mccabe]`, `[tool.ruff.lint.pydocstyle]`) | overrides that key; the base's other keys stay | yes |
| `required-version` | none: the base's floor is still checked | no: the [version floor](#where-the-rules-live) is the one exception |

The size limits are changed the same way, in `[tool.ruff.lint.mccabe]` (complexity) and `[tool.ruff.lint.pylint]` (branches and statements).

## Decisions

- [PYCHK-0001 — Prebuilt Python checks: a template-owned Ruff base, the rest rendered once](decisions/PYCHK-0001-prebuilt-python-checks.md)

## See also

- [quality-gate.md](quality-gate.md) — the hooks that run Ruff.
