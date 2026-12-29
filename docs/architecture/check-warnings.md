---
title: Check warnings and their levels — design
summary: How `docspecsite check` reads the text of the files it checks, and turns what it finds into warnings and a result.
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
code: [docspecsite.check, docspecsite.problems, docspecsite.warning_kinds, docspecsite.config, docspecsite.cli, docspecsite.docs, docspecsite.markdown, docspecsite.text_checks]
---

# Check warnings and their levels — design

Every warning of `docspecsite check` names a [warning kind](../behavior/glossary.md), and one registry in the code lists the kinds with their default [warning level](../behavior/glossary.md), default limit and extra settings.
The checks create warnings that name only their kind.
After all checks have run, one level step in `docspecsite.check` gives each warning its kind's effective level and drops the warnings that the settings turn off.
Next to that step, `docspecsite.check` decides whether the run passes under its [fail-on](../behavior/glossary.md).
The checks of the five text kinds and of `front_matter.summary_length` live in a module of their own.
The four `text.*` kinds read a file's text through `MarkdownText`, which hands them the visible text of lines, table cells and text blocks as segments with their source lines.
`doc.size` counts the file's characters.
The same checks of links, title and text run on a doc and on a [listed outside file](../behavior/commands/check.md#files-outside-docs), which `OutsideFilesCheck` finds.
Why levels are resolved in one place and measures are taken on the parse: [DSS-0010](decisions/DSS-0010-warning-levels-in-check.md).
What the kinds report and how fail-on is chosen: [behavior/check-warnings.md](../behavior/check-warnings.md).

## Context and scope

This doc owns:

- The registry of warning kinds and who reads it.
- The warning kind and level of a `Problem`.
- The `[check]` part of the parsed settings.
- The level step and the pass-or-fail decision.
- How the `check` command turns `--fail-on`, `--strict` and the settings into one fail-on.
- How the text checks get their settings and read a file's text.
- How the listed outside files are found and checked.

Not here:

- The kinds, their defaults, their messages and the order fail-on is taken from: [behavior/check-warnings.md](../behavior/check-warnings.md).
- The keys of `[check]` and their allowed values: [behavior/configuration.md](../behavior/configuration.md#check).
- The printed form of a warning and the exit code: [behavior/commands/check.md](../behavior/commands/check.md#warnings).
- The warnings of `build`, which are Python warnings with their own `--strict`: [docs-tooling.md](docs-tooling.md#errors-and-warnings).
- How the [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) warning is detected: [statuses.md](statuses.md#statuses-and-status-notes).
- How the `link.sibling_target` warning is detected: [history.md](history.md#links-to-sibling-repos).

## Requirements fulfilled

- [Every warning has a kind and the kind's level, and level 0 turns a kind off](../behavior/check-warnings.md#requirements) (DSR-54): [The registry of warning kinds](#the-registry-of-warning-kinds), [Problems and warnings](#problems-and-warnings) and [The level step](#the-level-step-and-the-pass-or-fail-decision).
- [Off for some paths](../behavior/check-warnings.md#off-for-some-paths): [Settings](#settings), [Problems and warnings](#problems-and-warnings) and [The level step](#the-level-step-and-the-pass-or-fail-decision).
- [A warning at or above fail-on fails, a problem always fails](../behavior/check-warnings.md#levels-and-fail-on): [The level step and the pass-or-fail decision](#the-level-step-and-the-pass-or-fail-decision).
- [Where a run's fail-on comes from](../behavior/check-warnings.md#levels-and-fail-on): [The check command](#the-check-command).
- [The five text kinds and what they read](../behavior/check-warnings.md#the-warning-kinds) (DSR-55): [The text checks](#the-text-checks).
- [`front_matter.summary_length`](../behavior/check-warnings.md#front_mattersummary_length): [The text checks](#the-text-checks).
- [What the text warnings read](../behavior/check-warnings.md#what-the-text-warnings-read): [The text checks](#the-text-checks).
- [Visible text](../behavior/check-warnings.md#visible-text): [The text checks](#the-text-checks).
- [Where a sentence ends](../behavior/check-warnings.md#where-a-sentence-ends): [The registry of warning kinds](#the-registry-of-warning-kinds) and [The text checks](#the-text-checks).
- [`text.nested_parentheses`](../behavior/check-warnings.md#textnested_parentheses): [The level step](#the-level-step-and-the-pass-or-fail-decision) and [The text checks](#the-text-checks).

### The `[check]` table

- [Check](../behavior/configuration.md#check): [Settings](#settings) and [Listed outside files](#listed-outside-files).

### Files outside docs

> **Changed, not built yet.** Only the links of these files are checked.

- [`doc.size`](../behavior/check-warnings.md#docsize): [The text checks](#the-text-checks).
- [Requirements](../behavior/commands/check.md#requirements) (DSR-59): [Listed outside files](#listed-outside-files) and [The text checks](#the-text-checks).
- [What the check reports](../behavior/commands/check.md#what-the-check-reports): [The level step and the pass-or-fail decision](#the-level-step-and-the-pass-or-fail-decision) and [The text checks](#the-text-checks).
- [Files outside docs](../behavior/commands/check.md#files-outside-docs): [Listed outside files](#listed-outside-files) and [The text checks](#the-text-checks).

## Solution strategy

```mermaid
flowchart TD
  Settings["docspecsite.toml"] --> Parser["Settings models:<br/>effective [check] settings"]
  Registry["Registry of warning kinds:<br/>name, default level, default limit, extra settings"] --> Parser
  Parser --> Config["ProjectConfig:<br/>effective levels, limits,<br/>globs and extra settings"]
  Config --> CheckModule["docspecsite.check:<br/>sets up the text checks"]
  CheckModule --> TextChecks["Text checks, set up with<br/>their kind's limit and extra settings"]
  Markdown["MarkdownText:<br/>visible-text segments with source lines"] --> TextChecks
  TextChecks --> Found["Problems and warnings;<br/>a warning names only its kind"]
  Other["The other checks"] --> Found
  Found --> Level["Level step in docspecsite.check:<br/>each warning gets its kind's level,<br/>turned-off ones are dropped"]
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

The [settings models](#settings) are built on the two parts of a kind's name, its area and its name ([The warning kinds](../behavior/check-warnings.md#the-warning-kinds)).
A kind's name is part of the settings file and of every warning line, so a renamed kind is an incompatible change ([versioning.md](versioning.md)).

### Problems and warnings

`docspecsite.problems.Problem` is the one type of both problems and warnings.
It carries the name of a warning's kind, which a problem does not have, and the warning's level once the level step has resolved it.
A check that creates a warning names only the kind and never reads a level.
A warning prints with its level and kind before the problem line, as [behavior/commands/check.md](../behavior/commands/check.md#warnings) shows, so only a warning whose level is resolved can print.
`Problem` offers the path of its file from the repo root, the form its line prints.
A problem has no level: no setting can turn a broken rule into a pass.

### Settings

`CheckProjectConfigFile` holds the `[check]` table as read into the settings models:

- The fail-on, when the file sets it.
- Whether an index must list its drafts.
- The `files_outside_docs` globs, of the same type as those of `off_for_paths`, for the [search of the listed outside files](#listed-outside-files).
- Each kind's effective level, limit, `off_for_paths` globs and extra settings.

The registry of warning kinds gives the models of `[check.warnings]`, so a new kind is one registry entry ([docs-tooling.md](docs-tooling.md#configuration)).
The models follow the two parts of the kinds' names: one model per area, with a field for each of its kinds.
The effective values are the registry's defaults with the file's values in their place.
The table path below `check.warnings`, joined with `.`, is a kind's name, as [behavior/configuration.md](../behavior/configuration.md#check) shows, and the models read the keys around it as follows:

- A key that holds a `.` can only come from quotes, and is one key that names no kind.
- An area or a kind that the registry does not have, and a key that the kind does not have, is an unknown setting named by its dotted path.
- Every kind's model has `off_for_paths`, whatever its registry entry, with the same glob type as `code_dirs` and the `match` key of a doc kind, so its globs are checked when the file is read.
- A table that holds only kinds' tables, such as `check.warnings.text`, is not itself checked.
- A `sentence_end` setting that is not a valid regular expression is an invalid value.

Only `check` reads `[check]`; `list`, `build` and `backlinks` skip the whole table and report nothing about it ([behavior/configuration.md](../behavior/configuration.md#check)).

A file that cannot be read or is not valid TOML is reported by `check`, which then stops before the docs are checked, so no level or fail_on is ever taken from a file that failed ([behavior/commands/check.md](../behavior/commands/check.md#problems-in-the-settings)).

### The level step and the pass-or-fail decision

After all checks of a run, `docspecsite.check` gives each warning its kind's effective level and drops the warnings at level 0 and those on a file that their kind's `off_for_paths` matches, before they are sorted, printed or counted.
Only this step reads `off_for_paths` and gives a warning its level.
The globs are matched against the path from the repo root that `Problem` offers.
A check still measures a file for which its kind is off, since what is reported is decided in this one place ([DSS-0010](decisions/DSS-0010-warning-levels-in-check.md)).
Equal problems, and equal warnings, are then merged into one, so the text checks merge none of their own.
The pass-or-fail decision of [Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on) lives next to it in the same module.

### The check command

`docspecsite.cli` turns `--fail-on`, `--strict` and `[check]` `fail_on` into one value, in the order [behavior/check-warnings.md](../behavior/check-warnings.md#levels-and-fail-on) gives.
The order stays in the command because two of its three sources are options that only the command line holds, and the check module then gets one value without knowing where it came from.
The argument parser rejects a `--fail-on` that is not a whole number of 0 or more, and `--strict` given together with `--fail-on`, as command-line errors before the check runs ([behavior/commands/index.md](../behavior/commands/index.md)), so the check module receives the one fail-on as a non-negative integer.
`--strict` has no settings key of its own.
The command passes the one fail-on to the check module, prints the result and maps it to the exit code; it reads no level.

### The text checks

> **Changed, not built yet.** There is no checked file and no `FileCheck`: `TitleCheck` and the text checks read only a `Doc`.

A **checked file** is a small class beside `Doc` in `docspecsite.docs`, which holds what the checks of links, title and text read:

- The file's path from the repo root.
- The parsed Markdown text without the front-matter block.
- The line of the file where that text starts, with the method that turns a line of the text into a line of the file.
- The number of characters of the whole file.
- The title that a hint may offer, or none.

A `Doc` gives its checked file, made once, with the front matter's `title` as the title to offer.
A checked file is also made from the path and the whole text of a listed outside file, with no title to offer.
That way splits off the front-matter block without parsing it.
So a check never asks which of the two it reads.

`FileCheck`, an abstract class beside `DocCheck` in `docspecsite.problems`, takes a checked file and returns its problems, on the path from the repo root.
The **file checks** implement it: `LinkCheck`, `TitleCheck`, `DocumentTextBlockChecks` and `DocSizeCheck`.
Each of them is a `DocCheck` too, which keeps what only a doc has, such as the test of `body_checks`, and then runs the file check on the doc's checked file.

The four checks that read text blocks, `text.line_length`, `text.table_cell_length`, `text.sentences_per_line` and `text.nested_parentheses`, run as one check, `DocumentTextBlockChecks`, in a module of their own, apart from `docspecsite.check`.
It walks the text blocks of a checked file once and hands each block, with the checked file, to each of its parts, one `TextBlockCheck` for each of the four kinds.
`docspecsite.check` passes it the effective `CheckSettings` of `ProjectConfig`, and `DocumentTextBlockChecks` builds each part with its kind's effective limit and extra settings, so no part reads settings while it runs.
A part whose warning kind is at level 0 is not built, so a kind at level 0 costs no work; with all four at level 0, the check is not built.
`doc.size` is a check of its own, `DocSizeCheck`, and is likewise not built at level 0.
All five skip a doc whose rule set has `body_checks` false, which they read from the rule set of the doc they are given ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
The title check skips such a doc too ([statuses.md](statuses.md#statuses-and-status-notes)), and the other checks of a doc, such as the link check, still run.
The text-check module uses only the doc model (`Doc` and the checked file), `DocCheck`, `FileCheck`, `MarkdownText`, `Problem` and the registry.
`docspecsite.config` does not import that module.
The check of `front_matter.summary_length` lives in the same module, because it shares the message of the length checks, and is likewise not built at level 0.
It reads the parsed front matter and does not read `body_checks`.
The existing [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) warning keeps its detection in the front-matter check and only names its kind, `front_matter.ignored_build_status`.
The code check's warning on a role with several matches keeps its detection in the code reference's lookup and names its kind, `code.ambiguous_role`, where the check turns the lookup's findings into problems.

The `docspecsite.markdown` module, through `MarkdownText.text_blocks`, is the one place that reads markdown-it-py tokens for these checks.
It hands each line, table cell and text block on as visible text split into segments, each with its source line and one of three marks:

- text;
- code span;
- link text, for an address in angle brackets too.

A text block is one paragraph, heading or table cell, and each paragraph of a list item or block quote is one of its own ([behavior/check-warnings.md](../behavior/check-warnings.md#textnested_parentheses)).
The checks build what they search, such as the text that sentence ends are looked for in and the text whose parentheses are matched, from those segments.
To walk nested tokens, such as list items, block quotes and table cells, `MarkdownText` uses markdown-it-py's `SyntaxTreeNode` instead of a walk of its own.
A change of token shapes in a later markdown-it-py then touches `MarkdownText` only.
`MarkdownText` reads the tokens of the parse that `check` already makes, so the text checks add no second reading of the docs; the checks see only segments, never tokens.

Sentence detection is one step with a line in and match positions out: it builds the line's matching text from its segments, then looks for the ends.
Its default expression, the built-in abbreviations and the two settings that change them are in [behavior/check-warnings.md](../behavior/check-warnings.md#where-a-sentence-ends).

### Listed outside files

> **Changed, not built yet.** `Checker` finds these files itself and runs only `LinkCheck` on them, and no entry that gives no file is reported.

`OutsideFilesCheck` in `docspecsite.check` owns everything about the [listed outside files](../behavior/commands/check.md#files-outside-docs).
`Checker` gives it the repo root, the `files_outside_docs` entries of `CheckSettings` and the [file checks](#the-text-checks) among the checks that it builds for docs.
So a kind at level 0 costs no work for these files either.
`OutsideFilesCheck` runs each file check on the checked file of every file it finds.
It makes no `Doc` of the file, so `DocSet`, the other checks and the other commands never see it.

- **The search** starts at the resolved repo root for each entry and skips folders the entry cannot match: `tools/**/*.md` never enters `.venv` at the root.
  It keeps symlinks, as [Files outside docs](../behavior/commands/check.md#files-outside-docs) says.
- **An entry without a wildcard that gives no file** becomes a `Problem` on `docspecsite.toml` with the entry's dotted key path.
  One test, whether the entry gave a file, covers every such case.
- **An unreadable file** becomes a `Problem` on its path from the repo root, and the run goes on.

## Fixed in place and seams

> **Changed, not built yet.** There is no `FileCheck` and no `OutsideFilesCheck`, so a new check does not run on the listed outside files by itself.

- **A new kind that reads text blocks** is one more part of the text-block check instead of a check of its own.
- **A later check for docs and listed outside files** is one more `FileCheck`, and `OutsideFilesCheck` then runs it without a change.
- **Sentence detection** is a step with a line in and positions out (`SentenceEnds`), so a sentence-splitting library can replace it without touching the checks.
- **`[check]` names its command,** so levels for `build` could follow the same shape in a `[build]` table; none is built.

## Ways not taken

- **Finding the listed outside files with the search of `Codebase`.**
  That search leaves symlinks out, and a listed outside file may be a symlink.

## Decisions

- [DSS-0010 — Numeric warning levels with one fail-on, resolved in one place on the parsed Markdown](decisions/DSS-0010-warning-levels-in-check.md)

## See also

- [behavior/check-warnings.md](../behavior/check-warnings.md) — the warning kinds, their levels and limits, and what each text kind measures.
- [scenarios/check-warnings.md](../scenarios/check-warnings.md) — the exact cases for levels, fail-on, each text kind and the summary length.
- [docs-tooling.md](docs-tooling.md#problems-and-hints) — `Problem`, its problem line and its hint.
