---
title: Check warnings and their levels — design
summary: How `docspecsite check` builds its warnings — one registry of warning kinds, the effective `[check]` settings, one level step that resolves levels and the pass-or-fail decision, text checks in a module of their own, and the visible-text segments that `MarkdownText` hands them.
layer: architecture
status: implemented
milestone: hardening
priority: must
components: [checks, cli]
tags: [checks, configuration, markdown]
related:
  - behavior/check-warnings.md
  - scenarios/check-warnings.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - architecture/docs-tooling.md
  - architecture/statuses.md
  - architecture/decisions/DSS-0010-warning-levels-in-check.md
code: [docspecsite.check, docspecsite.problems, docspecsite.warning_kinds, docspecsite.config, docspecsite.cli, docspecsite.markdown, docspecsite.text_checks]
---

# Check warnings and their levels — design

Every warning of `docspecsite check` names a [warning kind](../behavior/glossary.md), and one registry in the code lists the kinds with their default [warning level](../behavior/glossary.md), default limit and extra settings.
The checks create warnings that name only their kind; after all checks ran, one level step in `docspecsite.check` gives each warning its kind's effective level, drops level 0 and decides, next to it, whether the run passes under its [fail-on](../behavior/glossary.md).
The checks of the five text kinds live in a module of their own.
The four `text.*` kinds read a doc through `MarkdownText`, which hands them the visible text of lines, table cells and text blocks as segments with their source lines; `doc.size` counts the file's characters.
Why levels are resolved in one place and measures are taken on the parse: [DSS-0010](decisions/DSS-0010-warning-levels-in-check.md).
What the kinds report and how fail-on is chosen: [behavior/check-warnings.md](../behavior/check-warnings.md).

## Responsibilities and boundaries

This doc owns:

- the registry of warning kinds and who reads it;
- `Problem`'s warning kind and level;
- the `[check]` part of the parsed settings;
- the level step and the pass-or-fail decision;
- how the `check` command turns `--fail-on`, `--strict` and the settings into one fail-on;
- how the text checks get their settings and read a doc's text.

Not here:

- The kinds, their defaults, their messages and the order fail-on is taken from: [behavior/check-warnings.md](../behavior/check-warnings.md).
- The keys of `[check]` and their allowed values: [behavior/configuration.md](../behavior/configuration.md#check).
- The printed form of a warning and the exit code: [behavior/commands/check.md](../behavior/commands/check.md#warnings).
- The warnings of `build`, which are Python warnings with their own `--strict`: [docs-tooling.md](docs-tooling.md#errors-and-warnings).
- How the [DSR-53](../behavior/docs-format.md#layers-without-a-build-status) warning is detected: [statuses.md](statuses.md#statuses-and-status-notes).

## Design

```mermaid
flowchart TD
  Settings["docspecsite.toml"] --> Parser["ProjectConfigParser:<br/>effective [check] settings"]
  Registry["Registry of warning kinds:<br/>name, default level, default limit, extra settings"] --> Parser
  Parser --> Config["ProjectConfig:<br/>effective levels, limits and extra settings"]
  Config --> CheckModule["docspecsite.check:<br/>sets up the text checks"]
  CheckModule --> TextChecks["Text checks, set up with<br/>their kind's limit and extra settings"]
  Markdown["MarkdownText:<br/>visible-text segments with source lines"] --> TextChecks
  TextChecks --> Found["Problems and warnings;<br/>a warning names only its kind"]
  Other["The other checks"] --> Found
  Found --> Level["Level step in docspecsite.check:<br/>each warning gets its kind's level, level 0 is dropped"]
  Level --> Decision["Pass-or-fail decision:<br/>any problem, or a warning at or above fail-on, fails"]
  Cli["check command:<br/>one fail-on from --fail-on, --strict or [check]"] --> Decision
  Decision --> Exit["Printed result and exit code"]
```

### The registry of warning kinds

One table in the code lists each kind: its name, its default level, its default limit when it has one, and its extra settings.
Each extra setting comes with the kind of value it takes and its check or normalization, such as:

- `sentence-end`: a regular expression, checked when the settings are read;
- `extra-abbreviations`: a list of words, each given a final period when it lacks one.

The settings parser and the level step read the kinds from it, so no other place in the code holds a kind's default or the rule for one of its settings.
The parser applies what the registry gives it and knows no kind's settings itself.
The registry lives in a module that `docspecsite.config` and `docspecsite.check` both import, so the settings parser does not depend on the check module.
A new kind is one entry in the registry and one check: the settings parsing, the output and the level step need no change.

A kind's name is part of the settings file and of every warning line, so a renamed kind is an incompatible change ([versioning.md](versioning.md)).

### Problems and warnings

`docspecsite.problems.Problem` is the one type of both problems and warnings.
It carries the name of a warning's kind, which a problem does not have, and the warning's level once the level step resolved it.
A check that creates a warning names only the kind and never reads a level.
A warning prints with its level and kind before the problem line, as [behavior/commands/check.md](../behavior/commands/check.md#warnings) shows, so only a warning whose level is resolved can print.
A problem has no level: no setting can turn a broken rule into a pass.

### Settings

`ProjectConfig.check_settings` holds the `[check]` table as a `CheckSettings`, parsed by `ProjectConfigParser`:

- `fail_on`, when the file sets it;
- `settings_by_kind`: for each kind of the registry, a `KindSettings` with its effective `level` and its `extra_values`;
- `limits_by_kind`: the effective limit of each kind that has one.

The effective values are the registry's defaults with the file's values in their place.
The parser joins the table path below `check.warnings` with `.` into a kind's name, so `[check.warnings.text.line-length]` holds the settings of `text.line-length`.
A key that holds a `.` can only come from quotes, such as `"text.line-length"`: it is one key that names no kind.
A key under `check.warnings` whose path without its last part is not a kind's name, and a key that the kind does not have, is an unknown setting named by its dotted path, such as `check.warnings.text.line-lenght`.
A table that holds only kinds' tables, such as `check.warnings.text`, is not itself checked.
A `sentence-end` setting that is not a valid regular expression is an invalid value.
Only `check` reads `[check]`; `list`, `build` and `backlinks` skip the whole table and report nothing about it ([behavior/configuration.md](../behavior/configuration.md#check)).

When `docspecsite.toml` cannot be read, the check uses the registry's defaults and treats `fail-on` as not set, next to the problem it already reports for the file.

### The level step and the pass-or-fail decision

After all checks of a run, `docspecsite.check` gives each warning its kind's effective level and drops the warnings at level 0, before they are sorted, printed or counted.
This step is the only reader of a level.
The pass-or-fail decision lives next to it in the same module: a problem always fails, and a warning whose level is at or above the run's fail-on fails.
A fail-on of 0 fails on no warning.

### The check command

`docspecsite.cli` turns `--fail-on`, `--strict` and `[check]` `fail-on` into one value, in the order [behavior/check-warnings.md](../behavior/check-warnings.md#levels-and-fail-on) gives.
The order stays in the command because two of its three sources are options that only the command line holds, and the check module then gets one value without knowing where it came from.
The command line checks `--fail-on` as a whole number of 0 or more, otherwise a command-line error with exit code 2, and the check module receives the one fail-on as a non-negative integer.
Giving both `--strict` and `--fail-on` is a command-line error, reported before the check runs ([behavior/commands/index.md](../behavior/commands/index.md)).
`--strict` is a command-line shorthand for `--fail-on 1`, with no settings key of its own.
The command passes the one fail-on to the check module, prints the result and maps it to the exit code; it reads no level.

### The text checks

The four checks that read text blocks, `text.line-length`, `text.table-cell-length`, `text.sentences-per-line` and `text.nested-parentheses`, run as one check, `DocumentTextBlockChecks`, in a module of their own, apart from `docspecsite.check`.
It walks a doc's text blocks once and hands each block to each of its parts, one `TextBlockCheck` for each of the four kinds.
`docspecsite.check` passes it the effective `CheckSettings` of `ProjectConfig`, and `DocumentTextBlockChecks` builds each part with its kind's effective limit and extra settings, so no part reads settings while it runs.
A part whose warning kind is at level 0 is not built, so a turned-off kind costs no work; with all four at level 0, the check is not built.
`doc.size` stays a check of its own and is likewise not built at level 0.
The text-check module uses only the doc model (`Doc`, `DocCheck`), `MarkdownText`, `Problem` and the registry; `docspecsite.config` does not import it.
The existing [DSR-53](../behavior/docs-format.md#layers-without-a-build-status) warning keeps its detection in the front-matter check and only names its kind, `front-matter.ignored-build-status`.
The code check's warning on a role with several matches keeps its detection in the code reference's lookup and names its kind, `code.ambiguous-role`, where the check turns the lookup's findings into problems.

The `docspecsite.markdown` module, through `MarkdownText.text_blocks`, is the one place that reads markdown-it-py tokens for these checks.
It hands each line, table cell and text block on as visible text split into segments, each with its source line and one of three marks:

- text;
- code span;
- link text.

A text block is one paragraph, heading or table cell, and each paragraph of a list item or block quote is one of its own ([behavior/check-warnings.md](../behavior/check-warnings.md#textnested-parentheses)).
The checks build what they search, such as the text that sentence ends are looked for in and the text whose parentheses are matched, from those segments.
To walk nested tokens, such as list items, block quotes and table cells, `MarkdownText` uses markdown-it-py's `SyntaxTreeNode` instead of a walk of its own.
A change of token shapes in a later markdown-it-py then touches `MarkdownText` only.
`MarkdownText` reads the tokens of the parse that `check` already makes, so the text checks add no second reading of the docs; the checks see only segments, never tokens.

Sentence detection is one step with a line in and match positions out: it builds the line's matching text from its segments, then looks for the ends.
Its default expression, the built-in abbreviations and the two settings that change them are in [behavior/check-warnings.md](../behavior/check-warnings.md#where-a-sentence-ends).

## Interfaces

- **Settings:** the `[check]` table of `docspecsite.toml` ([behavior/configuration.md](../behavior/configuration.md#check)).
- **Command line:** `docspecsite check --fail-on <n>` and `--strict` ([behavior/commands/check.md](../behavior/commands/check.md#warnings)).
- **Output:** each warning line names its level and kind; the count line on stderr counts the printed warnings.

## Operational notes

The registry's defaults make every kind work without settings, and `fail-on` defaults to 0, so a project that sets nothing sees warnings and never fails on them.
`--fail-on 0` on the command line lets one run pass with warnings even when the settings set a threshold.

## Seams

- **A new kind** is one registry entry and one check, its extra settings' checks included; a kind that reads text blocks is one more part of the text-block check instead.
- **Every level and limit, and fail-on,** is a setting.
- **The area in a kind's name,** such as `text`, leaves room for more kinds without name clashes; no setting or behavior belongs to an area.
- **`[check.warnings.<name>]` is a table,** so a later key can carry an exemption or a limit per layer or path without a new layout.
  Neither is built: [behavior/check-warnings.md](../behavior/check-warnings.md#what-it-does-not-do).
- **The settings are plain nested tables,** so a declared settings model can read them later without renaming a key.
- **Sentence detection** is a step with a line in and positions out (`SentenceEnds`), so a sentence-splitting library can replace it without touching the checks.
- **`[check]` names its command,** so levels for `build` could follow the same shape in a `[build]` table; none is built.

## Decisions

- [DSS-0010 — Numeric warning levels with one fail-on, resolved in one place on the parsed Markdown](decisions/DSS-0010-warning-levels-in-check.md)

## See also

- [behavior/check-warnings.md](../behavior/check-warnings.md) — the warning kinds, their levels and limits, and what each text kind measures.
- [scenarios/check-warnings.md](../scenarios/check-warnings.md) — the exact cases for levels, fail-on and each text kind.
- [docs-tooling.md](docs-tooling.md#problems-and-hints) — `Problem`, its problem line and its hint.
