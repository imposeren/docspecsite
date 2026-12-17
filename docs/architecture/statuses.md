---
title: Statuses, status notes and ADR IDs
summary: How docspecsite parses a doc's status once into one type every reader uses, reads section notes from the Markdown parser's blocks, checks status notes, titles and a scenario doc's related list against the rules, and accepts ADR file names by their prefixes.
layer: architecture
status: implemented
code: [docspecsite.docs, docspecsite.schema, docspecsite.check, docspecsite.markdown]
milestone: first-release
priority: must
components: [docs-system, checks, queries, site]
tags: [status, status-notes, adr, checks]
related:
  - behavior/status-notes.md
  - behavior/docs-format.md
  - scenarios/status-notes.md
  - scenarios/docs-format.md
  - meta/lifecycle.md
  - meta/structure.md
  - architecture/docs-tooling.md
  - architecture/check-warnings.md
---

# Statuses, status notes and ADR IDs

A doc's `status` is parsed once, from its front matter and its path, into one type that every reader uses (the checks, `list`, `llms.txt`, index entries, the status board and the page badges).
Its section notes are read from the Markdown parser's block structure, and the checks compare both with the rules of [meta/lifecycle.md](../meta/lifecycle.md).
ADR (architecture decision record) file names are checked against the repo's own prefix and the external ones.
Requirements are cited as `DSR-N` (docs system requirement), defined in [behavior/status-notes.md](../behavior/status-notes.md) and [behavior/docs-format.md](../behavior/docs-format.md).

## Requirements fulfilled

- [A `status` of one value or a list, and its status notes](../behavior/status-notes.md#requirements) (DSR-44 to DSR-46): the parsed status, the front-matter check and the status note check, in [Statuses and status notes](#statuses-and-status-notes).
- [`list --status`, the listing's status column and `llms.txt`](../behavior/status-notes.md#requirements) (DSR-47): the parsed status, in [Statuses and status notes](#statuses-and-status-notes).
- [The status board, index entries and page badges](../behavior/status-notes.md#requirements) (DSR-48, DSR-49): the parsed status and rendering, in [Statuses and status notes](#statuses-and-status-notes).
- [The title in its place](../behavior/docs-format.md#requirements) (DSR-52): the title check, in [Statuses and status notes](#statuses-and-status-notes).
- [Docs without a build status](../behavior/docs-format.md#docs-without-a-build-status) (DSR-53): the parsed status, the front-matter check and the related check, in [Statuses and status notes](#statuses-and-status-notes).
- [ADR file names](../behavior/docs-format.md#requirements) (DSR-33): [ADR IDs](#adr-ids).

## Building blocks

### Statuses and status notes

A doc's `status` is one value or, for a partly built doc, a list ([behavior/status-notes.md](../behavior/status-notes.md), DSR-44 to DSR-49).
In a [doc without a build status](../meta/lifecycle.md#docs-without-a-build-status), docspecsite ignores the build statuses, the `milestone` and `priority` fields and status notes ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
The status is parsed once into one type that every reader uses.
The section notes are read from the Markdown parser's block structure.
The checks compare them with the rules:

- the front-matter check;
- the status note check;
- the check of a scenario doc's `related` list;
- the title check that keeps each doc's title in its place (DSR-52).

```mermaid
flowchart TD
  H["A heading at the top level of the doc<br/>(not inside a block quote or list)"] --> T{"The doc's first level-1 heading<br/>(# or underlined with ===)?"}
  T -- yes --> Title["The title: no section.<br/>It and the brief under it carry no status note;<br/>the doc's whole status describes them"]
  T -- no --> N{"A status note right after it?"}
  N -- no --> First["A section with the first value of status"]
  N -- yes --> Own["A section with the status note's status"]
```

Whether a doc has a build status is decided by its path first, then by its directory's layer:

```mermaid
flowchart TD
  P["doc path"] --> G{"a glossary's path<br/>(file glossary.md or a directory glossary)?"}
  G -- yes --> GL["no build status;<br/>related check skipped"]
  G -- no --> L{"directory's layer in the table?"}
  L -- yes --> SC["no build status;<br/>related check runs"]
  L -- no --> B["build status as in every doc"]
```

- **Vocabulary.** `docspecsite.docs` holds the closed vocabularies as enums: the statuses (`Status`, in the status board's order, with the build statuses and the draft statuses, `draft` and `parked-draft`, as named subsets), the layers (`Layer`), the priorities (`Priority`, also the status board's order) and the roadmap fields (`RoadmapField`).
  `docspecsite.schema` builds on it and holds the default status note texts by status and the one rule for a valid `status` front-matter field.
  The project's `status_notes` setting, held by `ProjectConfig`, replaces default texts.
- **Docs without a build status.** Two method rules say which docs these are, both in `docspecsite.docs`, and neither is a setting in `docspecsite.toml` ([solution strategy](index.md#solution-strategy)).
  The table of layers without a build status is keyed by `Layer` and sits next to the values a status list may hold, since `DocStatus` needs both and `docspecsite.schema` already builds on `docspecsite.docs`.
  It maps each such layer to the layers whose docs its docs must name in `related` (today `scenarios` → `behavior`, `ui`).
  `DocStatus` and the related check read the table, never a layer name, so another such layer is one more entry, added once the method's `docs/meta/` names it.
  A function next to the table tests whether a doc's path, relative to `docs/`, is a glossary's: its file name is `glossary.md`, or one of its directories is named `glossary` ([meta/structure.md](../meta/structure.md#naming)).
  A doc has no build status when its layer is in the table or its path is a glossary's.
  `DocStatus` decides this once per doc, when it is built from the front matter and the path, and keeps the answer as `is_build_tracked`, which every other reader uses.
  The related check reads the table and skips a glossary's path, so its rule stays with scenario docs.
  A doc's layer for these rules is the one of its directory, and a glossary is found by its path alone: a wrong `layer` field gets its own problem, and neither it nor the tags change which rules apply.
- **Parsed status.** `docspecsite.docs.DocStatus` is the parsed `status` with the `milestone` and `priority` fields, built once per doc from its front matter and its path (by `Doc`, and once per version for the site's pages), and every reader of them goes through it instead of reading the front matter: the front-matter check, the `list` filters and output, `llms.txt`, index entries, the status board and the page badges (parse, don't validate).
  This is the one place where the ignoring of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) happens: for a doc without a build status, `DocStatus` leaves out the build statuses, the milestone and the priority, so every reader sees the doc as if they were not written, in every version.
  It keeps the build statuses it left out apart from its values, for the warning only.
  A single value and a one-value list give the same `DocStatus`; its values stay in the doc's order with duplicates kept, so the check can report them.
  It formats itself for listings, for JSON and for hints.
  A `status` of the wrong shape gives no values, so the doc is left off the status board like one with an unknown status, and every reader shows it as a doc without a `status` ([DSR-47](../behavior/status-notes.md#requirements), [DSR-49](../behavior/status-notes.md#requirements)).
- **Front-matter check.** `FrontMatterCheck` reports an invalid `status` (DSR-44), and a single-only value in a list and a value listed twice, with hints (DSR-46), and checks the milestone and the priority, all from the doc's `DocStatus`.
  For a doc without a build status, `status` is not a required field, and a `status` whose values were all left out counts as not written.
  Any other `status` is checked by the same rules as in every doc.
  It gives the [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) warning when the left-out values hold `implemented`, as a `Problem` with the warning kind `front_matter.ignored_build_status`.
  The message is the same for every doc without a build status: the reasons why the value can mislead are in [DSR-53](../behavior/docs-format.md#docs-without-a-build-status), and what the message tells in [behavior/commands/check.md](../behavior/commands/check.md#docs-without-a-build-status).
  `check` prints the warnings after the problems and exits with 1 when the kind's level is at or above the run's fail-on, with the counts unchanged ([check-warnings.md](check-warnings.md), [behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports)).
- **Title and sections.** `docspecsite.markdown.MarkdownText` is the one place that decides which heading is the doc's title: the first level-1 heading at the top level, in either style.
  The title check and the section notes both take the title from it, so they never disagree.
  Every other top-level heading opens a section, and sections form no tree: a section's status is its own status note's, else the first value, and nothing is compared between a heading and the headings above or below it.
- **Section notes.** `MarkdownText` reads each note line with a bold label from the block quotes right after a heading and gives it as a `SectionNote`, with its heading as written in the file (`#` marks included, so problems quote it as it is).
  It reads the tokens of markdown-it, which docspecsite already uses for links and headings, so code blocks and notes after other content are left out without rules of their own (DSR-45).
  It does not filter labels.
- **Note kinds.** `docspecsite.check` keeps a registry of note kinds in `StatusNoteCheck`, from label to kind; `StatusNote` (a label and its status) is the only kind, and a later kind (such as a warning) is a new entry.
  A label that is not in the registry stays ordinary text (DSR-45), and nothing relies on the order of the notes in a block.
- **Status note check.** `StatusNoteCheck`, a `DocCheck`, compares a doc's `DocStatus` with its status notes (DSR-46).
  One mistake gives one problem: it skips a doc whose `status` the front-matter check rejects, a status note under the title gives only the title problem, and a second status note in a section gives only its own problem while its status still counts as given.
  Its hints are built from the `DocStatus` with a value added or removed, and offer adding a value only when the result is a valid `status`.
  It skips a doc without a build status, so its status notes stay ordinary text (DSR-53).
- **Related check.** `RelatedOwnersCheck`, a `DocCheck` in `docspecsite.check` built by `Checker` with the loaded `DocSet`, reports a doc in a layer of that table whose `DocStatus` has no values or is one of the draft statuses, and whose `related` front-matter field names no doc of the mapped layers whose `DocStatus` has a build status and is neither `deprecated` nor `redirect` (DSR-53).
  It reads `is_build_tracked` from the `DocStatus` of each named doc, so a named glossary does not count.
  It reads the other docs' statuses from the `DocSet`, so it needs no second read of any file; an entry that is not a doc of the `DocSet` does not count, and the link check reports it.
  It reads the entries as `DocLinks` reads every front-matter link (anchor removed, path normalized), so an entry names the same doc for it as for the link check.
  Its hint offers `status: deprecated` when one of the named docs of the mapped layers is `deprecated`.
  It skips:
  - a glossary, by the same path test as `DocStatus`;
  - an `index.md`;
  - a `deprecated` or `redirect` doc;
  - a doc whose `status` the front-matter check rejects;
  - a missing `related`, which is already the missing-field problem;
  - a `related` that is not a list of strings, which the front-matter check already reports as a problem.
- **Title check.** `TitleCheck`, a `DocCheck` in `docspecsite.check`, reports a doc whose text does not start with its title and each level-1 heading after the title (DSR-52); it skips a doc whose front matter is missing or does not load.
  It compares lines, not blocks, since markdown-it leaves link reference definitions out of its blocks: any line that is not blank before the title's line is text before the title.
  Its hints quote the heading as written and, for a doc without a title, offer the front matter's `title`.
- **Rendering** does not touch status notes: they are ordinary block quotes in the body.
  The badges, index entries and status board entries of [DSR-48](../behavior/status-notes.md#requirements) and [DSR-49](../behavior/status-notes.md#requirements) are drawn from the values of `DocStatus`.

### ADR IDs

An ADR's file name carries its ID: `architecture/decisions/<PREFIX>-NNNN-<slug>.md` ([meta/structure.md](../meta/structure.md#adr-ids)).
`check` enforces [DSR-33](../behavior/docs-format.md#requirements) on the names under `architecture/decisions/`, with the repo's own `adr_prefix` and the prefixes in `external_adr_prefixes` from `ProjectConfig`.
Each prefix's numbers are zero-padded, so sorting by path orders each prefix's ADRs by number; generated listings additionally put external ADRs first, in the order of `external_adr_prefixes`.
The hand-written `architecture/decisions/index.md` lists ADRs grouped by prefix, external prefixes first.

## See also

- [behavior/status-notes.md](../behavior/status-notes.md) — statuses and status notes in plain words.
- [meta/lifecycle.md](../meta/lifecycle.md) — the method's rules this design implements.
- [docs-tooling.md](docs-tooling.md) — docspecsite's modules and how its checks report problems.
