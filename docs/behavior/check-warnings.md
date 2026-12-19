---
title: Check warnings and their levels
summary: The warning kinds of `docspecsite check` — what each one reports and measures, its default level and limit — and how a level and the `fail_on` threshold decide whether a warning fails the check.
layer: behavior
status: [implemented, changed]
milestone: hardening
priority: must
components: [checks, cli]
tags: [checks, configuration]
related:
  - architecture/check-warnings.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - behavior/docs-format.md
  - behavior/requirements.md
  - behavior/glossary.md
  - meta/authoring.md
  - scenarios/check-warnings.md
  - scenarios/commands/check.md
---

# Check warnings and their levels

Besides problems, which always fail the check, `docspecsite check` prints warnings: things that break no rule but deserve a look, such as a line that holds too many sentences.
Every warning belongs to a [warning kind](glossary.md), and every kind has a [warning level](glossary.md), a whole number that says how serious its warnings are.
A project picks a threshold, [fail-on](glossary.md): warnings at that level or above fail the check, and the others are only printed.
Five kinds read the text of the docs and report what makes a doc hard to read, by the writing rules of [meta/authoring.md](../meta/authoring.md).
One more kind reports an ignored front-matter value.
Each kind's level, and the limit of each kind that has one, is a project setting ([configuration.md](configuration.md#check)).

## Requirements

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md).

- **DSR-54** Every warning of the check belongs to a warning kind, and every kind has one level, a whole number of 0 or more that a project may set for it.
  A kind at level 0 is off.
  A warning whose level is at or above the run's fail-on makes the check fail.
  Fail-on comes from the command line, else from the settings, else it is 0, which fails on no warning ([Levels and fail-on](#levels-and-fail-on)).
  Each warning line names its kind and its level.
- **DSR-55** The check reports five kinds of warnings on the text of the docs: a line too long, a long line with more than one sentence, a parenthesis inside another, a table cell too long, and a doc too big ([The warning kinds](#the-warning-kinds)).
  Each of them except `doc.size`, which counts the whole file, measures only what a reader of the rendered doc sees, and each limit is a project setting.

## Levels and fail-on

- A kind has exactly one level, and every warning of that kind carries it.
- A level is a whole number of 0 or more.
  Level 0 turns a kind off: its warnings are neither printed nor counted.
  Apart from 0, no level has a meaning of its own: only how it compares with fail-on counts.
- Fail-on is a whole number of 0 or more.
  A warning whose level is at or above fail-on makes the check exit with 1.
  A fail-on of 0 means that no warning fails the check.
- A problem has no level and always makes the check exit with 1.
  A broken rule can never be set to pass.

The fail-on of one run of the check comes from the first of these that is given:

1. The command line: `--fail-on <n>`, or `--strict`, which is the same as `--fail-on 1` ([check.md](commands/check.md#warnings)).
   Giving both is a command-line error.
2. `fail_on` in the `[check]` table of `docspecsite.toml` ([configuration.md](configuration.md#check)).
3. The default, 0.

```mermaid
flowchart TD
  A{"--fail-on and --strict both given?"} -- yes --> E["command-line error"]
  A -- no --> B{"--fail-on or --strict given?"}
  B -- yes --> V["that value, --strict as 1"]
  B -- no --> C{"fail_on set in the [check] table?"}
  C -- yes --> S["that value"]
  C -- no --> Z["0"]
```

The command line comes first so that continuous integration (CI) can be stricter than the commit hook, and a local run can ignore the threshold, without editing `docspecsite.toml`.
So `--fail-on 0` lets a run pass with warnings even when the settings file sets a threshold.

## The warning kinds

A kind's name has two parts joined by `.`: an area, such as `text`, and a name within it.
The area only groups the names: no setting or behavior belongs to an area.

| Kind | Default level | Default limit | Reports |
| -- | -- | -- | -- |
| `text.table_cell_length` | 1 | 200 characters | A table cell longer than the limit. |
| `code.ambiguous_role` | 1 | none | A role in a docstring whose target matches several code elements, with the code check only. |
| `front_matter.ignored_build_status` | 2 | none | `implemented` in the `status` field of a doc without a build status ([DSR-53](docs-format.md#docs-without-a-build-status)). |
| `text.line_length` | 2 | 800 characters | A line longer than the limit. |
| `text.sentences_per_line` | 2 | 120 characters | A line longer than the limit that holds more than one sentence. |
| `doc.size` | 2 | 30,000 characters | A doc file longer than the limit. |
| `text.nested_parentheses` | 3 | none | A parenthesis inside another. |

`text.sentences_per_line` is at level 2 so that a misread sentence end never fails a project whose fail-on is 3.
`doc.size` is at level 2 for the same reason: a big doc never fails there, and whether to split it stays advice.

How a warning is printed, with its level and kind, is in [check.md](commands/check.md#warnings).
Each section below says what its kind's message tells.
A message of a kind that measures a length gives the measure, the limit and how far over the limit the measure is, as a share of the limit:

- The share is a whole percent, rounded down, such as 109% for a line of 1674 characters over a limit of 800.
- Under 1%, the message says that the measure is just over the limit instead.

## What the text warnings read

> **Changed, not built yet.** A doc with `body_checks = false` is skipped.

The four `text.*` kinds read only the text a reader of the rendered doc sees, part by part, and `doc.size` reads the file:

- **Lines.** Each line of a paragraph, of a list item's text, of a heading or of a block quote's text.
  `text.line_length`, `text.sentences_per_line` and `text.nested_parentheses` read them.
- **Table cells.** Each cell of a table, header cells included, on its own.
  `text.table_cell_length` and `text.nested_parentheses` read them.
- **The file.** `doc.size` reads the whole file.

The four `text.*` kinds do not read these; `doc.size` is the exception and counts them all:

- The front matter.
- Code blocks, fenced or indented.
- HTML blocks.
- A table row as a line: its length is not measured, and its sentences are not counted, whatever its length.
- A line that only gives a link's target, the Markdown form `[name]: target`.

The text warnings cover every doc the check checks, the project's copies of the method's `docs/meta/` and `docs/agents/` included.
A doc whose rule set has `body_checks = false` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)) is skipped by the `text.*` kinds and by `doc.size`.

### Visible text

The visible text of a line or of a table cell is what a reader of the rendered doc sees of it:

- the text itself;
- what each code span holds;
- the text of each link, and the alternative text of each image.

Not part of the visible text:

- the targets of links and images, and their titles;
- Markdown marks: emphasis marks, the backticks of a code span, list marks, quote marks, heading marks and indentation.

Some forms count in a way of their own:

- HTML inside a line counts as written.
- A link written as a bare address in angle brackets shows its address, so the address counts.
- A code span or an image's alternative text that runs over a line break counts toward the line it starts on, and the text after it toward the line it ends on.

A length is the number of characters of the visible text.
The visible text follows the rules above, not a browser's rendering, so a count can differ from what a browser shows.

## `text.line_length`

A line whose visible text is longer than the limit gets one warning on that line.

## `text.table_cell_length`

A table cell whose visible text is longer than the limit gets one warning on the line of its row.
The message names the cell by its column number, counted from 1.
Spaces around a cell's text do not count.

## `text.sentences_per_line`

A line gets one warning when both of these hold:

- its visible text is longer than the limit;
- it holds two or more sentences, that is, at least one sentence end with another sentence after it on the same line.

The end of a line's last sentence is never counted, so a line with one sentence never gets this warning, however long it is.
The message gives the number of sentences, which is the counted sentence ends plus one, and the line's length, without a percent, and says that a line over the limit holds one sentence.

### Where a sentence ends

Sentence ends are looked for in the line's matching text, which is its visible text with two changes:

- each code span becomes an empty pair of backticks, so nothing inside a code span is looked at;
- each link's text is put in square brackets.

By default, a sentence ends where these four come in a row:

1. a character that is not a space;
2. one of `.`, `?` or `!`;
3. one or more spaces;
4. a letter, a code span or a link, which starts the next sentence.

As a regular expression over the matching text:

```
\S[.?!]\s+(?=[^\W\d_]|`|\[)
```

A project's own `sentence_end` expression replaces this one; for any expression:

- the end mark of a match is its last `.`, `?` or `!`, or its last character that is not a space when it has none of them;
- matches may overlap, so an expression that also takes the next sentence's first letter still finds every end;
- an end is counted only when a letter, a digit or a code span follows it on the line, so the end of a line's last sentence is never counted.

A sentence end found this way is not counted in two cases:

- **An abbreviation.** The word the sentence end lies in is a known abbreviation, compared without regard to case.
  The word is the run of characters around the end mark up to the spaces on each side, without brackets and quotes at its start.
  The built-in abbreviations are `e.g.`, `i.e.`, `etc.`, `vs.` and `cf.`.
- **A bold label.** The end mark is the last character inside a bold run that starts the line, or the character right after that run.
  A label that runs over a line break stays a label until its bold run closes.
  So both `**Changed, not built yet.** The old form still works.` and `**Changed, not built yet**. The old form still works.` hold one sentence.
  A note or a list item may start with such a label, and the label is not a sentence of its own.

What the default finds on common forms:

- `version 3.5 is` has no space after the period, so no sentence ends there.
- `see Fig. 3` has a digit after the period, so no sentence ends there.
- `e.g. a list` is an abbreviation, so no sentence end is counted.
- `it works.) Then` has a bracket after the period, so no sentence end is found, and a real one is missed.
- `the end. the next` counts, since any letter may start the next sentence, not only a capital.

A missed sentence end leaves a line unreported.
A wrongly found one gives a warning at the kind's level, 2 by default, which rewording the line or a project setting removes.

Two settings of this kind change how sentence ends are found ([configuration.md](configuration.md#check)):

- `extra_abbreviations` adds abbreviations to the built-in ones, each written with its final period.
  An entry without a final period gets one, so `"approx"` works like `"approx."`.
- `sentence_end` replaces the default regular expression with the project's own, looked for in the same matching text; an expression that can match an empty string anywhere in a line is a wrong value.
  The two cases above, abbreviations and bold labels, apply to its matches too.

## `text.nested_parentheses`

Parentheses are looked for in text blocks.
A text block is one paragraph, heading or table cell, with its lines taken together.
Each paragraph of a list item or of a block quote is a text block of its own.
Parentheses are the characters `(` and `)` in the text of a text block in the text of its links and in the alternative text of its images.
Parentheses in code spans, in the targets of links and images, and in a link written as a bare address in angle brackets are not looked at; an address written without angle brackets is plain text, and its parentheses are looked at.

- The parentheses of a text block are matched in pairs: each `)` with the nearest `(` before it that is not matched yet.
- A `)` with no `(` before it is passed over, so a list number such as `1)` or `a)` never gets a warning.
- A `(` that is never closed in its text block counts as an outer parenthesis that runs to the end of the text block.
- A pair inside another pair, or inside such an unclosed `(`, is a nested parenthesis.

A pair may run over several lines of its text block.
A line gets one warning when an inner pair opens on it, however many open there.
The Markdown form of a link, `[text](target)`, never counts as a parenthesis, so `(see [the guide](guide.md))` gets no warning.

The warning is about the first inner pair that opens on the line.
Its message names the lines of the outermost parenthesis around that pair:

- the line where the outer parenthesis opens;
- the line where it closes, or, when it is not closed, the text block's last line.

So a stray `(` that is never closed, and so holds the text after it, shows up as the cause.

## `doc.size`

A doc whose file is longer than the limit gets one warning, without a line number, since it is about the whole file.
The measure is the number of characters of the whole file, front matter and code blocks included.

## `front_matter.ignored_build_status`

A doc without a build status gets this warning when its `status` field holds `implemented`, as [DSR-53](docs-format.md#docs-without-a-build-status) says.
The warning is on the doc's first line, and what its message tells, the same for every doc without a build status, is in [check.md](commands/check.md#docs-without-a-build-status).

## `code.ambiguous_role`

With the code check ([check.md](commands/check.md#what-the-check-reports)), a role in a docstring whose target matches several code elements by the end of their dotted paths gets this warning, on its code file and line.
What its message tells is in [check.md](commands/check.md#what-the-check-reports).

## What it does not do

- It does not exempt one line or one doc from a warning: a line is reworded, or the kind's level or limit is set for the whole project.
  An exemption is not needed for a misread sentence end: at its default level 2, `text.sentences_per_line` never fails a project whose fail-on is 3, and rewording the line or adding an abbreviation removes the warning.
- It has no limits per layer or per path.
  A kind's settings are a table of their own, so such a limit can be added later without a new layout.
- It does not count sentences in table cells.
  A table cell cannot hold a line break, so a cell has no way to put each sentence on a line of its own.
- It knows only the end marks `.`, `?` and `!` and the parentheses `(` and `)`.
  The `sentence_end` setting covers other end marks.
- `build` has no levels: its warnings and its own `--strict` work as [build.md](commands/build.md) says.

## See also

- [check.md](commands/check.md#warnings) — how the check prints warnings, `--fail-on` and `--strict`, and the exit code.
- [configuration.md](configuration.md#check) — the `[check]` settings: fail_on, and each kind's level, limit and sentence_end settings.
- [meta/authoring.md](../meta/authoring.md#line-breaks) — the writing rules these warnings report on.
- [architecture/check-warnings.md](../architecture/check-warnings.md) — how the warnings, their levels and the text measures are built.
