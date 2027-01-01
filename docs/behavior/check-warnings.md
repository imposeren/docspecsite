---
title: Check warnings and their levels
summary: The warnings of `docspecsite check` — what each kind reports, and how levels and settings decide whether a warning fails the check.
layer: behavior
status: implemented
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
  - meta/front-matter.md
  - scenarios/check-warnings.md
  - scenarios/commands/check.md
---

# Check warnings and their levels

Besides problems, which always fail the check, `docspecsite check` prints warnings: things that break no rule but deserve a look, such as a line that holds too many sentences.
Every warning belongs to a [warning kind](glossary.md), and every kind has a [warning level](glossary.md), a whole number that says how serious its warnings are.
A project picks a threshold, [fail-on](glossary.md): warnings at that level or above fail the check, and the others are only printed.
Five kinds read the text of the docs and of the [listed outside files](commands/check.md#files-outside-docs), and report what makes a text hard to read, by the writing rules of [meta/authoring.md](../meta/authoring.md).
The other kinds report single things outside the text, such as a `summary` that is too long, an ignored front-matter value or a link to a [sibling repo](glossary.md) whose target is not found there.
All kinds are in [The warning kinds](#the-warning-kinds).
Each kind's level, and the limit of each kind that has one, is a project setting ([configuration.md](configuration.md#check)).
A project can also turn a kind off for the files of some paths only ([Off for some paths](#off-for-some-paths)).

## Requirements

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md).

- **DSR-54** Every warning of the check belongs to a warning kind, and every kind has one level, a whole number of 0 or more that a project may set for it.
  A kind at level 0 is off.
  A project may also turn a kind off only for the files whose paths match its globs ([Off for some paths](#off-for-some-paths)).
  A warning whose level is at or above the run's fail-on makes the check fail.
  Fail-on comes from the command line, else from the settings, else it is 0, which fails on no warning ([Levels and fail-on](#levels-and-fail-on)).
  Each warning line names its kind and its level.
- **DSR-55** The check reports five kinds of warnings on the text of the docs and of the [listed outside files](commands/check.md#files-outside-docs): a line too long, a long line with more than one sentence, a parenthesis inside another, a table cell too long, and a file too big ([The warning kinds](#the-warning-kinds)).
  Each of them except `doc.size`, which counts the whole file, measures only what a reader of the rendered text sees, with the approximations that [Visible text](#visible-text) names, and each limit is a project setting.
  Besides them, the check reports a doc's front-matter `summary` that is longer than its limit ([`front_matter.summary_length`](#front_mattersummary_length)).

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

The command line comes first so that continuous integration (CI) can be stricter than the commit hook, and a local run can ignore the threshold, without editing `docspecsite.toml`.
So `--fail-on 0` lets a run pass with warnings even when the settings file sets a threshold.

## Off for some paths

Some warning kinds do not fit every kind of doc.
A scenario doc, for example, is a list of cases read one at a time, so its total size says little.
The `off_for_paths` setting of a kind lists path globs ([configuration.md](configuration.md#check)), and the kind is off for each file that one of them matches:

- The kind's warnings on that file are neither printed nor counted, so they never fail the check, whatever the run's fail-on.
- The kind keeps its level and its limit for every other file, and the other kinds still report on the matched file.
- Problems have no kind, so a glob never hides a broken rule.

A glob is matched against the whole path of the file from the repo root, as a warning line prints it, such as `docs/scenarios/commands/build.md`.
So `docs/scenarios/**` covers every doc below `docs/scenarios/`, `docs/scenarios/*` covers only the docs directly in it, and `docs/scenarios` alone covers none.
Globs are written as in the [`match` setting of a doc kind](layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables), except that a `match` glob starts at `docs/` and these start at the repo root.
The match is case-sensitive.
A glob that matches no file changes nothing, and the check does not report it.
A glob can also match a [listed outside file](commands/check.md#files-outside-docs), on which the kinds `text.*`, `doc.size` and `link.sibling_target` can give a warning.

A kind at level 0 is off for every file, whatever its `off_for_paths`.

## The warning kinds

A kind's name has two parts joined by `.`: an area, such as `text`, and a name within it.
The area only groups the names: no setting or behavior belongs to an area.

| Kind | Default level | Default limit | Reports |
| -- | -- | -- | -- |
| `text.table_cell_length` | 1 | 200 characters | A table cell longer than the limit. |
| `front_matter.summary_length` | 1 | 200 characters | A `summary` in the front matter longer than the limit. |
| `code.ambiguous_role` | 1 | none | A role in a docstring whose target matches several code elements, with the code check only. |
| `link.sibling_target` | 1 | none | A link to a file, folder or heading that is not found in a cloned sibling repo ([DSR-57](commands/check.md#requirements)). |
| `front_matter.ignored_build_status` | 2 | none | `implemented` in the `status` field of a doc without a build status ([DSR-53](docs-format.md#docs-without-a-build-status)). |
| `front_matter.old_decision_field` | 2 | none | A `decision` field in an ADR ([architecture decision record](../meta/glossary.md#adr)). |
| `text.line_length` | 2 | 800 characters | A line longer than the limit. |
| `text.sentences_per_line` | 2 | 120 characters | A line longer than the limit that holds more than one sentence. |
| `doc.size` | 2 | 30,000 characters | A file longer than the limit, a doc or a listed outside file. |
| `text.nested_parentheses` | 3 | none | A parenthesis inside another. |

`text.sentences_per_line` is at level 2 so that a misread sentence end never fails a project whose fail-on is 3.
`doc.size` is at level 2 for the same reason: a big file never fails there, and whether to split it stays advice.
`front_matter.old_decision_field` is at level 2 so that a project whose fail-on is 3 passes the check while some of its ADRs still have the field.
`link.sibling_target` is at level 1 because nobody needs a clone of the sibling repo, and a clone may be on another branch, so a miss does not have to mean that the link is wrong.

How a warning is printed, with its level and kind, is in [check.md](commands/check.md#warnings).
Each section below says what its kind's message tells.
A message of a kind that measures a length gives the measure, the limit and how far over the limit the measure is, as a share of the limit:

- The share is a whole percent, rounded down, such as 109% for a line of 1674 characters over a limit of 800.
- Under 1%, the message says that the measure is just over the limit instead.

## What the text warnings read

The four `text.*` kinds read only what a reader of the rendered text sees, part by part, and `doc.size` reads the file:

- **Lines.** Each line of a paragraph, of a list item's text, of a heading or of a block quote's text.
  `text.line_length`, `text.sentences_per_line` and `text.nested_parentheses` read them.
- **Table cells.** Each cell of a table, header cells included, on its own.
  `text.table_cell_length` and `text.nested_parentheses` read them.
- **The file.** `doc.size` reads the whole file.

The four `text.*` kinds do not read these; `doc.size` is the exception and counts them all:

- The front matter, including a front-matter block of a listed outside file.
- Code blocks, fenced or indented.
- HTML blocks.
- A table row as a line: its length is not measured, and its sentences are not counted, whatever its length.
- A line that only gives a link's target, the Markdown form `[name]: target`.

The text warnings cover every doc the check checks, the project's copies of the method's `docs/meta/` and `docs/agents/` included.
They also cover every [listed outside file](commands/check.md#files-outside-docs), with the same rules, limits and levels.
A doc whose rule set has `body_checks = false` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)) is skipped by the `text.*` kinds and by `doc.size`.

### Visible text

The visible text of a line or of a table cell is what a reader of the rendered text sees of it:

- the text itself;
- what each code span holds;
- the text of each link, and the alternative text of each image.

Not part of the visible text:

- the targets of links and images, and their titles;
- Markdown marks: emphasis marks, the backticks of a code span, list marks, quote marks, heading marks and indentation.

Some forms count in a way of their own:

- HTML inside a line counts as written.
- An address in angle brackets counts as the text of a link.
- A code span, an HTML tag or an image that runs over a line break counts as a whole toward the line on which it starts, with the text after it up to the next line break of the text.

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
- it holds two or more sentences, that is, at least one counted sentence end.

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

Each match of the expression is one sentence end, with matches found one after another without overlap.
The default expression does not find the end of a line's last sentence, so a line with one sentence gets this warning only when an end is wrongly found inside that sentence, such as after an unknown abbreviation.
A project's own `sentence_end` expression has to leave out the end of a line's last sentence itself.

A match is not counted in two cases:

- **An abbreviation.** The word in which the match starts is a known abbreviation, compared without regard to case.
  The word is the run of characters up to the spaces on each side, without brackets and quotes at its start.
  A match that starts at a space or at the line's end lies in no word.
  The built-in abbreviations are `e.g.`, `i.e.`, `etc.`, `vs.` and `cf.`.
- **A bold label.** The match starts at either of the last two characters of a bold run that starts the line.
  For the default expression, this is an end mark that is the label's last character or comes right after the label.
  A label that runs over a line break stays a label until its bold run closes.
  So both `**Changed, not built yet.** The old form still works.` and `**Changed, not built yet**. The old form still works.` hold one sentence.
  A note or a list item may start with such a label, and the label is not a sentence of its own.

The default expression misses a real end before a closing bracket, as in `it works.) Then`.
A missed sentence end leaves a line unreported.
A wrongly found one gives a warning at the kind's level, 2 by default, which rewording the line or a project setting removes.

Two settings of this kind change how sentence ends are found ([configuration.md](configuration.md#check)):

- `extra_abbreviations` adds abbreviations to the built-in ones, each written with its final period.
  An entry without a final period gets one, so `"approx"` works like `"approx."`.
- `sentence_end` replaces the default regular expression with the project's own, looked for in the same matching text.
  Any valid regular expression is accepted, also one that can match the empty string.

## `text.nested_parentheses`

Parentheses are looked for in text blocks.
A text block is one paragraph, heading or table cell, with its lines taken together.
Each paragraph of a list item or of a block quote is a text block of its own.
Parentheses are the characters `(` and `)` in the text of a text block, in the text of its links and in the alternative text of its images.
Parentheses in code spans and in the targets of links and images are not looked at.
The Markdown form of a link, `[text](target)`, never counts as a parenthesis, so `(see [the guide](guide.md))` gets no warning.

The parentheses of a text block are read in order, and each `)` closes the nearest `(` that is still open.
When another `(` is still open at that moment, the closed pair is a nested parenthesis.

- A `)` with no open `(` is passed over, so a list number such as `1)` or `a)` never gets a warning.
- An inner `(` that is never closed gives no warning.
- An outer `(` that is never closed still gives a warning on each pair closed after it in its text block, so a stray `(` shows up as the cause.

The warning is on the line where the nested pair opens.
Its message says on which line the outermost `(` that is still open opens.
Since [equal warnings are printed once](commands/check.md#what-the-check-reports), a line gets one warning for each different line on which an outer parenthesis opens, normally one.

## `doc.size`

A doc or a [listed outside file](commands/check.md#files-outside-docs) that is longer than the limit gets one warning, without a line number, since it is about the whole file.
The measure is the number of characters of the whole file, a front-matter block and code blocks included.

## `front_matter.summary_length`

A doc whose `summary` is longer than the limit gets one warning, on the doc's first line.
The writing rule behind it is in [meta/front-matter.md](../meta/front-matter.md#fields).
The measure is the number of characters of the field's value, without spaces and line breaks around it.
The value counts as written, so the backticks of a code span count.
Every doc with a `summary` is measured, including a doc whose rule set has `body_checks = false`, since that option is about the doc's text below the front matter.
A `summary` that is not text is a [problem](layers-and-doc-kinds.md#rules-that-stay-fixed) instead and gets no warning.

## `front_matter.ignored_build_status`

A doc without a build status gets this warning when its `status` field holds `implemented`, as [DSR-53](docs-format.md#docs-without-a-build-status) says.
The warning is on the doc's first line, and what its message tells, the same for every doc without a build status, is in [check.md](commands/check.md#docs-without-a-build-status).

## `front_matter.old_decision_field`

The state of an ADR ([architecture decision record](../meta/glossary.md#adr)) is in its `status` field ([Statuses](status-notes.md#statuses)).
An ADR that has the old field `decision` gets this warning, on its first line, whatever the field holds.
The check reads the ADR's state from `status` alone, also when `decision` says something else.
The message says that the field is not used and what to do with it:

- **Write `status: proposed` in its place**, when `decision` is `proposed` and the `status` is `specified`, is missing or is one that an ADR may not have, such as `changed`.
- **Write `status: superseded` in its place**, when `decision` is `superseded` and the `status` is neither `superseded` nor `redirect`.
- **Remove it**, in every other case, such as an ADR that is a redirect.

A `status` that is missing or that an ADR may not have is also a problem of its own.

An ADR with `decision: superseded` may have the `superseded_by` field whatever its `status`, so the field gives no problem next to this warning.

The warning is given until release v0.16.0.
From that release on, a `decision` field in an ADR is a problem that says the same, and this warning kind and its settings do not exist.

## `code.ambiguous_role`

With the code check ([check.md](commands/check.md#what-the-check-reports)), a role in a docstring whose target matches several code elements by the end of their dotted paths gets this warning, on its code file and line.
What its message tells is in [check.md](commands/check.md#what-the-check-reports).

## `link.sibling_target`

A [sibling link](glossary.md) to a listed repo that is cloned gets this warning, on the line of the link, when its target is not found in that repo ([check.md](commands/check.md#links-to-a-sibling-repo)).
The message names the sibling repo and the path in it that is not found, or, when the file is there but the heading is not, the anchor, the sibling repo and the file.
When a link has an anchor and the headings of the Markdown file it names cannot be read, the message names the sibling repo, the path and the reason.
A link without an anchor to such a file gets no warning.

## What it does not do

- It does not exempt one line from a warning: the line is reworded, or the kind is set for the whole project or turned off for the doc's path.
  An exemption is not needed for a misread sentence end: at its default level 2, `text.sentences_per_line` never fails a project whose fail-on is 3, and rewording the line or adding an abbreviation removes the warning.
- It has no levels or limits per layer or per path: for a path, a kind is only on or off.
  A kind's settings are a table of their own, so such a limit can be added later without a new layout.
- It does not tell whether a `summary` lists topics instead of giving the doc's general idea: only its length is measured.
- A doc cannot turn a kind off for itself in its front matter: the project's settings hold every exemption in one place.
- It does not count sentences in table cells.
  A table cell cannot hold a line break, so a cell has no way to put each sentence on a line of its own.
- It knows only the end marks `.`, `?` and `!` and the parentheses `(` and `)`.
  The `sentence_end` setting covers other end marks.
- `build` has no levels: its warnings and its own `--strict` work as [build.md](commands/build.md) says.

## See also

- [check.md](commands/check.md#warnings) — how the check prints warnings, `--fail-on` and `--strict`, and the exit code.
- [configuration.md](configuration.md#check) — the `[check]` settings of the warnings: fail_on, and each kind's settings, such as its level, its limit and the paths it is off for.
- [meta/authoring.md](../meta/authoring.md#line-breaks) — the writing rules the text warnings report on.
- [architecture/check-warnings.md](../architecture/check-warnings.md) — how the warnings, their levels and the text measures are built.
