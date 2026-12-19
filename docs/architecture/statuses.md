---
title: Statuses, status notes and ADR IDs
summary: How docspecsite reads a doc's status and status notes into one type, checks them against the method's rules, and names ADR files.
layer: architecture
status: [implemented, changed]
code: [docspecsite.docs, docspecsite.schema, docspecsite.check, docspecsite.markdown]
milestone: first-release
priority: must
components: [docs-system, checks, queries, site]
tags: [status, status-notes, adr, checks]
related:
  - behavior/status-notes.md
  - behavior/docs-format.md
  - behavior/layers-and-doc-kinds.md
  - scenarios/status-notes.md
  - scenarios/docs-format.md
  - meta/lifecycle.md
  - meta/structure.md
  - architecture/docs-tooling.md
  - architecture/check-warnings.md
---

# Statuses, status notes and ADR IDs

A doc's `status` is parsed once, from its front matter and its rule set, into one type that every reader uses (the checks, `list`, `llms.txt`, index entries, the status board and the page badges).
Its section notes are read from the Markdown parser's block structure, and the checks compare both with the rules of [meta/lifecycle.md](../meta/lifecycle.md).
ADR (architecture decision record) file names are checked against the repo's own prefix and the external ones.
Requirements are cited as `DSR-N` (docs system requirement), defined in [behavior/status-notes.md](../behavior/status-notes.md) and [behavior/docs-format.md](../behavior/docs-format.md).

## Requirements fulfilled

- [A `status` of one value or a list, and its status notes](../behavior/status-notes.md#requirements) (DSR-44 to DSR-46): the parsed status, the front-matter check and the status note check, in [Statuses and status notes](#statuses-and-status-notes).
- [`list --status`, the listing's status column and `llms.txt`](../behavior/status-notes.md#requirements) (DSR-47): the parsed status, in [Statuses and status notes](#statuses-and-status-notes).
- [The status board, index entries and page badges](../behavior/status-notes.md#requirements) (DSR-48, DSR-49): the parsed status and rendering, in [Statuses and status notes](#statuses-and-status-notes).
- [The title in its place](../behavior/docs-format.md#requirements) (DSR-52): the title check, in [Statuses and status notes](#statuses-and-status-notes).
- [Docs without a build status](../behavior/docs-format.md#docs-without-a-build-status) (DSR-53): the parsed status, the front-matter check and the related check, in [Statuses and status notes](#statuses-and-status-notes).
- [The rule options](../behavior/layers-and-doc-kinds.md#the-rule-options): the parsed status, the front-matter check, the related check and the title check, in [Statuses and status notes](#statuses-and-status-notes).
- [Custom statuses](../behavior/layers-and-doc-kinds.md#custom-statuses): the parsed status, the front-matter check and the rendering, in [Statuses and status notes](#statuses-and-status-notes).
- [Layers and doc kinds in the project's tables (DSR-56)](../behavior/layers-and-doc-kinds.md#requirements): [Statuses and status notes](#statuses-and-status-notes), and the resolver in [docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options).
- [ADR file names](../behavior/docs-format.md#requirements) (DSR-33): [ADR IDs](#adr-ids).

## Building blocks

### Statuses and status notes

> **Changed, not built yet.** The code still decides from the doc's path whether a doc has a build status, and reads the allowed statuses, the required fields and the related rule from fixed vocabularies and one table: the parts below that name the rule set are the target.

A doc's `status` is one value or, for a partly built doc, a list ([behavior/status-notes.md](../behavior/status-notes.md), DSR-44 to DSR-49).
In a doc that is not [build-tracked](../behavior/glossary.md), docspecsite ignores the build statuses, the `milestone` and `priority` fields and status notes ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
The status is parsed once into one type that every reader uses.
The section notes are read from the Markdown parser's block structure.
The checks compare them with the rules:

- the front-matter check;
- the status note check;
- the check of the `related` list that a rule set's `related_owners` asks for (with the built-in definitions, a scenario doc's);
- the title check that keeps each doc's title in its place (DSR-52).

```mermaid
flowchart TD
  H["A heading at the top level of the doc<br/>(not inside a block quote or list)"] --> T{"The doc's first level-1 heading<br/>(# or underlined with ===)?"}
  T -- yes --> Title["The title: no section.<br/>It and the brief under it carry no status note;<br/>the doc's whole status describes them"]
  T -- no --> N{"A status note right after it?"}
  N -- no --> First["A section with the first value of status"]
  N -- yes --> Own["A section with the status note's status"]
```

Whether a doc has a build status, and which rules apply to its status, fields and related list, is decided by its rule set, which the resolver works out from the doc's path ([the resolver](docs-tooling.md#layers-doc-kinds-and-rule-options)):

```mermaid
flowchart TD
  P["doc path"] --> R["resolver: the layer, the matching doc kinds, the rule set"]
  R --> B{"build_tracked?"}
  B -- yes --> BS["build status as in every doc"]
  B -- no --> NB["no build status;<br/>build statuses, milestone and priority left out"]
  R --> O{"related_owners empty?"}
  O -- no --> RC["related check runs, against those layers"]
  O -- yes --> RS["related check skipped"]
```

- **Vocabulary.** `docspecsite.docs` holds the closed vocabularies as enums: the statuses (`Status`, in the status board's order, with the build statuses and the draft statuses, `draft` and `parked-draft`, as named subsets), the priorities (`Priority`, also the status board's order) and the roadmap fields (`RoadmapField`).
  The layers are no enum: they are definitions that the resolver holds, with the method's own as built-in ones ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
  A doc's `status` may also hold a custom status that its rule set's `statuses` option allows ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md#custom-statuses)).
  A custom status is an opaque text, never a member of `Status`.
  No reader gives it a meaning.
  `docspecsite.schema` builds on it and holds the default status note texts by status and the one rule for a valid `status` front-matter field.
  The project's `status_notes` setting, held by `ProjectConfig`, replaces default texts.
- **Docs without a build status.** The rule set of a doc says whether it is build-tracked, with its `build_tracked` option, and which layers' docs it must name in `related`, with `related_owners`.
  Neither is a method rule in code: the scenarios layer and the `glossary` kind are built-in definitions that set them ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md#built-in-definitions)), so another layer or kind without a build status is one more table.
  `DocStatus` and the related check read the rule set, never a layer name or a path.
  `DocStatus` decides this once per doc, when it is built from the front matter and the rule set, and keeps the answer as `is_build_tracked`, which every other reader uses.
  A doc's rule set follows its path alone: a wrong `layer` field gets its own problem, and neither it nor the tags change which rules apply.
- **Parsed status.** `docspecsite.docs.DocStatus` is the parsed `status` with the `milestone` and `priority` fields, built once per doc from its front matter and its rule set (by `Doc`, and once per version for the site's pages), and every reader of them goes through it instead of reading the front matter: the front-matter check, the `list` filters and output, `llms.txt`, index entries, the status board and the page badges (parse, don't validate).
  This is the one place where the ignoring of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) happens: for a doc that is not build-tracked, `DocStatus` first leaves out the build statuses, the milestone and the priority, so every reader sees the doc as if they were not written, in every version.
  For an old version, the rule set is the one of the path the doc had in that version ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
  What is left is checked against the rule set's `statuses` option, so `status: [running, specified]` in such a doc reads as `running`.
  A `status` of build statuses only reads as no status.
  It keeps the build statuses it left out apart from its values, for the warning only, and it holds the statuses the rule set allows, for the front-matter check and its hints.
  A single value and a one-value list give the same `DocStatus`; its values stay in the doc's order with duplicates kept, so the check can report them.
  It formats itself for listings, for JSON and for hints.
  A `status` of the wrong shape gives no values, so the doc is left off the status board like one with an unknown status, and every reader shows it as a doc without a `status` ([DSR-47](../behavior/status-notes.md#requirements), [DSR-49](../behavior/status-notes.md#requirements)).
- **Front-matter check.** `FrontMatterCheck` reports an invalid `status` (DSR-44), a value in a list that is not a build status (a custom status included), which is single-only, and a value listed twice, with hints (DSR-46), and checks the milestone and the priority, all from the doc's `DocStatus`.
  The allowed values come from the rule set's `statuses` option, `redirect` always among them, and each item of a list must be one of them too.
  In a doc that is not build-tracked, exactly one allowed value must be left once the build statuses are left out.
  The problem for a wrong value lists the allowed ones, as [behavior/commands/check.md](../behavior/commands/check.md#problems-from-layers-and-doc-kinds) says.
  The required fields come from `required_fields`: a doc without a build status has no `status` there, and a `status` whose values were all left out counts as not written.
  A doc without a front-matter block is a problem or not by the rule set's `front_matter` option.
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
  It skips a doc that is not build-tracked, so its status notes stay ordinary text (DSR-53).
- **Related check.** `RelatedOwnersCheck`, a `DocCheck` in `docspecsite.check` built by `Checker` with the loaded `DocSet`, reports a doc whose rule set's `related_owners` is not empty, whose `DocStatus` is neither `deprecated` nor `redirect`, and whose `related` front-matter field names no doc of those layers whose `DocStatus` has a build status and is neither `deprecated` nor `redirect` (DSR-53).
  It reads `is_build_tracked` from the `DocStatus` of each named doc, so a named glossary does not count.
  It reads the other docs' statuses from the `DocSet`, so it needs no second read of any file; an entry that is not a doc of the `DocSet` does not count, and the link check reports it.
  It reads the entries as `DocLinks` reads every front-matter link (anchor removed, path normalized), so an entry names the same doc for it as for the link check.
  Its hint offers `status: deprecated` when one of the named docs of those layers is `deprecated`.
  It skips:
  - a doc whose `related_owners` is empty, such as a glossary;
  - an `index.md`;
  - a doc whose `status` the front-matter check rejects;
  - a missing `related`, which is already the missing-field problem;
  - a `related` that is not a list of strings, which the front-matter check already reports as a problem.
- **Title check.** `TitleCheck`, a `DocCheck` in `docspecsite.check`, reports a doc whose text does not start with its title and each level-1 heading after the title (DSR-52).
  It skips a doc whose front matter is missing or does not load, and a doc whose rule set has `body_checks` false.
  It compares lines, not blocks, since markdown-it leaves link reference definitions out of its blocks: any line that is not blank before the title's line is text before the title.
  Its hints quote the heading as written and, for a doc without a title, offer the front matter's `title`.
- **Rendering** does not touch status notes: they are ordinary block quotes in the body.
  The badges, index entries and status board entries of [DSR-48](../behavior/status-notes.md#requirements) and [DSR-49](../behavior/status-notes.md#requirements) are drawn from the values of `DocStatus`.
  The status board groups only members of `Status`, so a doc whose statuses are all custom is not on it.
  A badge for a value outside `Status` takes the neutral colour, which the renderers' style sheets give ([Page anatomy](site/index.md#page-anatomy)).

### ADR IDs

An ADR's file name carries its ID: `architecture/decisions/<PREFIX>-NNNN-<slug>.md` ([meta/structure.md](../meta/structure.md#adr-ids)).
`check` enforces [DSR-33](../behavior/docs-format.md#requirements) on the names under `architecture/decisions/`, with the repo's own `adr_prefix` and the prefixes in `external_adr_prefixes` from `ProjectConfig`.
Each prefix's numbers are zero-padded, so sorting by path orders each prefix's ADRs by number; generated listings additionally put external ADRs first, in the order of `external_adr_prefixes`.
The hand-written `architecture/decisions/index.md` lists ADRs grouped by prefix, external prefixes first.

## See also

- [behavior/status-notes.md](../behavior/status-notes.md) — statuses and status notes in plain words.
- [meta/lifecycle.md](../meta/lifecycle.md) — the method's rules this design implements.
- [docs-tooling.md](docs-tooling.md) — docspecsite's modules and how its checks report problems.
