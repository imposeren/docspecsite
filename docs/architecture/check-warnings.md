---
title: Check warnings and their levels — design
summary: How `docspecsite check` builds its warnings — one registry of warning kinds, the effective `[check]` settings, one level step that resolves levels and the pass-or-fail decision, text checks in a module of their own, and the visible-text segments that `MarkdownText` hands them.
layer: architecture
status: [implemented, changed]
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
The checks create warnings that name only their kind.
After all checks ran, one level step in `docspecsite.check` gives each warning its kind's effective level, drops level 0 and decides, next to it, whether the run passes under its [fail-on](../behavior/glossary.md).
The checks of the five text kinds live in a module of their own.
The four `text.*` kinds read a doc through `MarkdownText`, which hands them the visible text of lines, table cells and text blocks as segments with their source lines; `doc.size` counts the file's characters.
Why levels are resolved in one place and measures are taken on the parse: [DSS-0010](decisions/DSS-0010-warning-levels-in-check.md).
What the kinds report and how fail-on is chosen: [behavior/check-warnings.md](../behavior/check-warnings.md).

## Context and scope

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
- How the [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) warning is detected: [statuses.md](statuses.md#statuses-and-status-notes).

## Requirements fulfilled

- [Every warning has a kind and the kind's level, and level 0 turns a kind off](../behavior/check-warnings.md#requirements) (DSR-54): [The registry of warning kinds](#the-registry-of-warning-kinds), [Problems and warnings](#problems-and-warnings) and [The level step](#the-level-step-and-the-pass-or-fail-decision).
- [A warning at or above fail-on fails, a problem always fails](../behavior/check-warnings.md#levels-and-fail-on): [The level step and the pass-or-fail decision](#the-level-step-and-the-pass-or-fail-decision).
- [Where a run's fail-on comes from](../behavior/check-warnings.md#levels-and-fail-on): [The check command](#the-check-command).
- [The `[check]` settings and their problems](../behavior/configuration.md#check): [Settings](#settings).
- [The five text kinds and what they read](../behavior/check-warnings.md#the-warning-kinds) (DSR-55): [The text checks](#the-text-checks).

### Not built yet in full

> **Changed, not built yet.** The text checks do not read a doc's rule set yet.

- [What the text warnings read](../behavior/check-warnings.md#what-the-text-warnings-read): [The text checks](#the-text-checks).

## Solution strategy

```mermaid
flowchart TD
  Settings["docspecsite.toml"] --> Parser["Settings models:<br/>effective [check] settings"]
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

## Building blocks

### The registry of warning kinds

One table in the code lists each kind: its name, its default level, its default limit when it has one, and its extra settings.
Each extra setting comes with the kind of value it takes and its check or normalization, such as:

- `sentence_end`: a regular expression, checked when the settings are read;
- `extra_abbreviations`: a list of words, each given a final period when it lacks one.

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

`ProjectConfig` holds the `[check]` table as read into the settings models: the fail-on when the file sets it, and each kind's effective level, limit and extra settings.
The registry of warning kinds gives the models of `[check.warnings]`, so a new kind is still one registry entry ([docs-tooling.md](docs-tooling.md#configuration)).
The models follow the segments of the kinds' names, with one model per segment down to the kind's own settings.
The effective values are the registry's defaults with the file's values in their place.
The table path below `check.warnings`, joined with `.`, is a kind's name, as [behavior/configuration.md](../behavior/configuration.md#check) shows, and the models read the keys around it as follows:

- A key that holds a `.` can only come from quotes, and is one key that names no kind.
- A key under `check.warnings` whose path without its last part is not a kind's name, and a key that the kind does not have, is an unknown setting named by its dotted path.
- A table that holds only kinds' tables, such as `check.warnings.text`, is not itself checked.
- A `sentence_end` setting that is not a valid regular expression is an invalid value.

Only `check` reads `[check]`; `list`, `build` and `backlinks` skip the whole table and report nothing about it ([behavior/configuration.md](../behavior/configuration.md#check)).

A file that cannot be read or is not valid TOML is reported by `check`, which then stops before the docs are checked, so no level or fail_on is ever taken from a file that failed ([behavior/commands/check.md](../behavior/commands/check.md#problems-in-the-settings)).

### The level step and the pass-or-fail decision

After all checks of a run, `docspecsite.check` gives each warning its kind's effective level and drops the warnings at level 0, before they are sorted, printed or counted.
This step is the only reader of a level.
The pass-or-fail decision of [Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on) lives next to it in the same module.

### The check command

`docspecsite.cli` turns `--fail-on`, `--strict` and `[check]` `fail_on` into one value, in the order [behavior/check-warnings.md](../behavior/check-warnings.md#levels-and-fail-on) gives.
The order stays in the command because two of its three sources are options that only the command line holds, and the check module then gets one value without knowing where it came from.
The argument parser rejects a `--fail-on` that is not a whole number of 0 or more, and `--strict` given together with `--fail-on`, as command-line errors before the check runs ([behavior/commands/index.md](../behavior/commands/index.md)), so the check module receives the one fail-on as a non-negative integer.
`--strict` has no settings key of its own.
The command passes the one fail-on to the check module, prints the result and maps it to the exit code; it reads no level.

### The text checks

> **Changed, not built yet.** The five text checks run on every doc, with no skip by rule set.

The four checks that read text blocks, `text.line_length`, `text.table_cell_length`, `text.sentences_per_line` and `text.nested_parentheses`, run as one check, `DocumentTextBlockChecks`, in a module of their own, apart from `docspecsite.check`.
It walks a doc's text blocks once and hands each block to each of its parts, one `TextBlockCheck` for each of the four kinds.
`docspecsite.check` passes it the effective `CheckSettings` of `ProjectConfig`, and `DocumentTextBlockChecks` builds each part with its kind's effective limit and extra settings, so no part reads settings while it runs.
A part whose warning kind is at level 0 is not built, so a turned-off kind costs no work; with all four at level 0, the check is not built.
`doc.size` stays a check of its own and is likewise not built at level 0.
All five skip a doc whose rule set has `body_checks` false, which they read from the rule set of the doc they are given ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
The title check skips such a doc too ([statuses.md](statuses.md#statuses-and-status-notes)), and the other checks of a doc, such as the link check, still run.
The text-check module uses only the doc model (`Doc`, `DocCheck`), `MarkdownText`, `Problem` and the registry; `docspecsite.config` does not import it.
The existing [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) warning keeps its detection in the front-matter check and only names its kind, `front_matter.ignored_build_status`.
The code check's warning on a role with several matches keeps its detection in the code reference's lookup and names its kind, `code.ambiguous_role`, where the check turns the lookup's findings into problems.

The `docspecsite.markdown` module, through `MarkdownText.text_blocks`, is the one place that reads markdown-it-py tokens for these checks.
It hands each line, table cell and text block on as visible text split into segments, each with its source line and one of three marks:

- text;
- code span;
- link text.

A text block is one paragraph, heading or table cell, and each paragraph of a list item or block quote is one of its own ([behavior/check-warnings.md](../behavior/check-warnings.md#textnested_parentheses)).
The checks build what they search, such as the text that sentence ends are looked for in and the text whose parentheses are matched, from those segments.
To walk nested tokens, such as list items, block quotes and table cells, `MarkdownText` uses markdown-it-py's `SyntaxTreeNode` instead of a walk of its own.
A change of token shapes in a later markdown-it-py then touches `MarkdownText` only.
`MarkdownText` reads the tokens of the parse that `check` already makes, so the text checks add no second reading of the docs; the checks see only segments, never tokens.

Sentence detection is one step with a line in and match positions out: it builds the line's matching text from its segments, then looks for the ends.
Its default expression, the built-in abbreviations and the two settings that change them are in [behavior/check-warnings.md](../behavior/check-warnings.md#where-a-sentence-ends).

## Settings and limits

- **`[check]` `fail_on`**: read by the settings models ([Settings](#settings)) and joined with the command line in [The check command](#the-check-command).
- **Each kind's `level`**: default from [the registry](#the-registry-of-warning-kinds), read by [the level step](#the-level-step-and-the-pass-or-fail-decision).
- **Each kind's `limit` and extra settings**: defaults and checks from [the registry](#the-registry-of-warning-kinds), read when [the text checks](#the-text-checks) are built.
- **`--fail-on` and `--strict`**: read in [The check command](#the-check-command).

## Fixed in place and seams

- **A new kind** is one registry entry and one check, its extra settings' checks included; a kind that reads text blocks is one more part of the text-block check instead.
- **Every level and limit, and fail-on,** is a setting.
- **The area in a kind's name,** such as `text`, leaves room for more kinds without name clashes; no setting or behavior belongs to an area.
- **`[check.warnings.<name>]` is a table,** so a later key can carry an exemption or a limit per layer or path without a new layout.
  Neither is built: [behavior/check-warnings.md](../behavior/check-warnings.md#what-it-does-not-do).
- **The settings are plain nested tables,** so a declared settings model can read them later without renaming a key.
- **Sentence detection** is a step with a line in and positions out (`SentenceEnds`), so a sentence-splitting library can replace it without touching the checks.
- **`[check]` names its command,** so levels for `build` could follow the same shape in a `[build]` table; none is built.

## Interfaces

- **Settings:** the `[check]` table of `docspecsite.toml` ([behavior/configuration.md](../behavior/configuration.md#check)).
- **Command line:** `docspecsite check --fail-on <n>` and `--strict` ([behavior/commands/check.md](../behavior/commands/check.md#warnings)).
- **Output:** each warning line names its level and kind; the count line on stderr counts the printed warnings.

## Operational notes

The registry's defaults make every kind work without settings, and fail-on defaults to 0, so a project that sets nothing sees warnings and never fails on them, and `--fail-on 0` lets one run pass with warnings even when the settings set a threshold ([Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on)).

## Decisions

- [DSS-0010 — Numeric warning levels with one fail-on, resolved in one place on the parsed Markdown](decisions/DSS-0010-warning-levels-in-check.md)

## See also

- [behavior/check-warnings.md](../behavior/check-warnings.md) — the warning kinds, their levels and limits, and what each text kind measures.
- [scenarios/check-warnings.md](../scenarios/check-warnings.md) — the exact cases for levels, fail-on and each text kind.
- [docs-tooling.md](docs-tooling.md#problems-and-hints) — `Problem`, its problem line and its hint.
