---
title: Statuses, status notes and ADR IDs
summary: How docspecsite reads, checks and uses the statuses and section notes of docs, and how it checks ADR file names.
layer: architecture
status: implemented
code: [docspecsite.docs, docspecsite.schema, docspecsite.check, docspecsite.markdown, docspecsite.section_notes]
milestone: first-release
priority: must
components: [docs-system, checks, queries, site]
tags: [status, status-notes, adr, checks]
related:
  - behavior/status-notes.md
  - behavior/commands/list.md
  - behavior/site.md
  - behavior/docs-format.md
  - behavior/layers-and-doc-kinds.md
  - behavior/check-warnings.md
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
`list` and the status board work out from both which status a doc has in which milestone.
ADR (architecture decision record) file names are checked against the repo's own prefix and the external ones.
Requirements are cited as `DSR-N` (docs system requirement), defined in [behavior/status-notes.md](../behavior/status-notes.md) and [behavior/docs-format.md](../behavior/docs-format.md).

## Requirements fulfilled

- [Requirements](../behavior/status-notes.md#requirements) (DSR-44 to DSR-49, DSR-58): the parsed status, the front-matter check, the status note check, the milestone note check, the scheduled statuses and the rendering, in [Statuses and status notes](#statuses-and-status-notes).
- [The title in its place, and ADR file names](../behavior/docs-format.md#requirements) (DSR-52, DSR-33): the title check, in [Statuses and status notes](#statuses-and-status-notes), and [ADR IDs](#adr-ids).
- [Docs without a build status](../behavior/docs-format.md#docs-without-a-build-status) (DSR-53): the parsed status, the scheduled statuses, the front-matter check, the milestone note check and the related check, in [Statuses and status notes](#statuses-and-status-notes).
- [The rule options](../behavior/layers-and-doc-kinds.md#the-rule-options): the parsed status, the front-matter check, the related check and the title check, in [Statuses and status notes](#statuses-and-status-notes).
- [Custom statuses](../behavior/layers-and-doc-kinds.md#custom-statuses): the parsed status, the front-matter check, the related check and the rendering, in [Statuses and status notes](#statuses-and-status-notes).
- [The fields of ADRs](../behavior/layers-and-doc-kinds.md#rules-that-stay-fixed) and [the warning about the old `decision` field](../behavior/check-warnings.md#front_matterold_decision_field): the front-matter check, in [Statuses and status notes](#statuses-and-status-notes).
- [Requirements (DSR-56)](../behavior/layers-and-doc-kinds.md#requirements): [Statuses and status notes](#statuses-and-status-notes), and the resolver in [docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options).
- [Milestone notes](../behavior/status-notes.md#milestone-notes): the section notes and the note kinds, in [Statuses and status notes](#statuses-and-status-notes).
- [Requirements](../behavior/commands/list.md#requirements) of `list` (DSR-17) and its [Options and output](../behavior/commands/list.md#options-and-output): the parsed status and the scheduled statuses, in [Statuses and status notes](#statuses-and-status-notes).
- [Navigation and indexes](../behavior/site.md#navigation-and-indexes) (DSR-15): the scheduled statuses, in [Statuses and status notes](#statuses-and-status-notes).

## Building blocks

### Statuses and status notes

A doc's `status` is one value or, for a partly built doc, a list ([behavior/status-notes.md](../behavior/status-notes.md), DSR-44 to DSR-49 and DSR-58).
The status is parsed once into one type that every reader uses.
The section notes are read from the Markdown parser's block structure.
The checks compare them with the rules:

- the front-matter check;
- the status note check;
- the milestone note check;
- the check of the `related` list that a rule set's `related_owners` asks for (with the built-in definitions, a scenario doc's);
- the title check that keeps each doc's title in its place (DSR-52).

Whether a doc has a build status, and which rules apply to its status, fields and related list, is decided by its rule set, which the resolver works out from the doc's path ([the resolver](docs-tooling.md#layers-doc-kinds-and-rule-options)).

- **Vocabulary.** The closed vocabularies are enums: `docspecsite.statuses` holds the statuses (`Status`, in the status board's order, with the build statuses as a named subset), and `docspecsite.docs` the priorities (`Priority`, also the status board's order) and the roadmap fields (`RoadmapField`).
  `Status` holds every status of the method, also the three that only ADRs have, so the status board, the badges and `list --status` treat those like the others.
  The layers are definitions that the resolver holds, with the method's own as built-in ones ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
  A doc's `status` may also hold a custom status that its rule set's `statuses` option allows ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md#custom-statuses)).
  A custom status is an opaque text outside `Status`.
  `docspecsite.schema` builds on it and holds the default status note texts by status and the one rule for a valid `status` front-matter field.
  The project's `status_notes` setting, held by `ProjectConfig`, replaces default texts.
- **Docs without a build status.** `DocStatus` gives the `build_tracked` option of the doc's rule set as `is_build_tracked`, which every other reader uses.
  The scenarios layer and the `glossary` kind are [built-in definitions](../behavior/layers-and-doc-kinds.md#built-in-definitions), so another layer or kind without a build status is one more table in `docspecsite.toml`.
- **Statuses of ADRs.** The [built-in kind `adr`](../behavior/layers-and-doc-kinds.md#built-in-definitions) is the one place that allows the ADR statuses, with its `statuses` option.
  The method default of that option is a list of its own that leaves the ADR statuses out, so a new member of `Status` is allowed in no doc until a definition names it.
  The status check has no rule for ADRs: it compares an ADR's status with its rule set, as for every doc.
- **Parsed status.** `docspecsite.docs.DocStatus` is the parsed `status` with the `milestone` and `priority` fields, built once per doc from its front matter and its rule set (by `Doc`, and once per version for the site's pages), and every reader of them goes through it instead of reading the front matter: the front-matter check, the `list` filters and output, `llms.txt`, index entries, the status board and the page badges (parse, don't validate).
  This is the one place where the ignoring of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) happens: for a doc that is not build-tracked, `DocStatus` first leaves out the build statuses, the milestone and the priority, so every reader sees the doc as if they were not written, in every version.
  For an old version, the rule set is the one of the path the doc had in that version ([docs-tooling.md](docs-tooling.md#layers-doc-kinds-and-rule-options)).
  It keeps the build statuses it left out apart from its values, for the warning only, and it holds the statuses the rule set allows, for the front-matter check and its hints.
  A single value and a one-value list give the same `DocStatus`; its values stay in the doc's order with duplicates kept, so the check can report them.
  It formats itself for listings, for JSON and for hints.
  A `status` of the wrong shape gives no values, so the doc is left off the status board like one with an unknown status, and every reader shows it as a doc without a `status` ([DSR-47](../behavior/status-notes.md#requirements), [DSR-49](../behavior/status-notes.md#requirements)).
- **Front-matter check.** `FrontMatterCheck` checks the `status`, the milestone and the priority from the doc's `DocStatus` ([DSR-44, DSR-46](../behavior/status-notes.md#requirements), [DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
  The rule set's `statuses`, `required_fields` and `front_matter` options give the allowed statuses, the required fields and whether a front-matter block is required.
  A `status` whose values were all left out counts as not written.
  The warning for an ignored `implemented` value reads the values that `DocStatus` left out, and is a `Problem` with the warning kind `front_matter.ignored_build_status`, whose level is applied as for every kind ([check-warnings.md](check-warnings.md)).
  It also checks the fields that only ADRs have ([Rules that stay fixed](../behavior/layers-and-doc-kinds.md#rules-that-stay-fixed)), and decides by the doc's path whether the doc is an ADR.
  Whether `superseded_by` is required follows from the `DocStatus`.
  The old `decision` field is read only for its warning, of the kind `front_matter.old_decision_field`, for the edit that its message names, and to accept `superseded_by` next to `decision: superseded` ([behavior/check-warnings.md](../behavior/check-warnings.md#front_matterold_decision_field)).
- **Title and sections.** `docspecsite.markdown.MarkdownText` is the one place that decides which heading is the doc's title: the first level-1 heading at the top level, in either style.
  The title check and the section notes both take the title from it, so they never disagree.
  It takes only the headings at the top level of the Markdown parser's block structure.
  Sections form no tree: nothing is compared between a heading and the headings above or below it.
  What a section is and which status it has is [DSR-45](../behavior/status-notes.md#requirements).
- **Section notes.** `MarkdownText` reads each note line with a bold label from the block quotes right after a heading and gives it as a `SectionNote`, with its heading as written in the file (`#` marks included, so problems quote it as it is).
  It reads the tokens of markdown-it, which docspecsite already uses for links and headings, so code blocks and notes after other content are left out without rules of their own ([DSR-45](../behavior/status-notes.md#requirements)).
  It does not filter labels.
  A `SectionNote` also carries the values written as code after its label, from which `MilestoneNoteKind` takes its milestone and priority ([DSR-58](../behavior/status-notes.md#requirements)).
- **Note kinds.** `docspecsite.section_notes.SectionNoteKinds` holds the one registry of note kinds, from label to kind, built from the project's status note texts.
  The kinds are `StatusNoteKind` (a label and its status) and `MilestoneNoteKind` (the fixed label `Milestone:`), and a later kind (such as a warning) is a new entry.
  It ignores a label that is not in the registry, and nothing relies on the order of notes of different kinds in a block.
- **Scheduled statuses.** `SectionNoteKinds` also works out a doc's scheduled statuses ([DSR-58](../behavior/status-notes.md#requirements)) from its `DocStatus` and its section notes, each as a `ScheduledStatus` (status, milestone, priority).
  - A section without notes adds nothing to what the title gives, so the section notes are all it reads of the body.
  - For a doc that is not build-tracked, it reads no notes ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
  - The `list` filters and the status board's entries use the scheduled statuses.
  - `list` parses a doc's body only when `--milestone` or `--priority` is given, since `DocStatus` alone answers `--status`.
- **Status note check.** `StatusNoteCheck`, a `DocCheck`, compares a doc's `DocStatus` with its status notes, which it recognizes through `SectionNoteKinds`, and reports the cases of [DSR-46](../behavior/status-notes.md#requirements), except a value listed twice and a value that cannot be combined with others, which `FrontMatterCheck` reports.
  It skips a doc whose `status` the front-matter check rejects, so one mistake gives one problem, and a doc that is not build-tracked ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
  Its hints are built from the `DocStatus` with a value added or removed, and offer adding a value only when the result is a valid `status`.
- **Milestone note check.** `MilestoneNoteCheck`, a `DocCheck` in `docspecsite.check`, takes a doc's milestone notes from `SectionNoteKinds` and reports the unknown values of [DSR-58](../behavior/status-notes.md#requirements).
  `SectionNoteKinds` gives it only the milestone notes that count for the scheduled statuses, so none for a doc that is not build-tracked ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
  It uses the roadmap's milestones, which the class `docspecsite.vocabulary.Vocabulary` holds, the `Priority` values and the messages of the front-matter check, so a value is judged the same way in both places.
  Unlike the status note check, it does not skip a doc whose `status` the front-matter check rejects ([DSR-58](../behavior/status-notes.md#requirements)).
- **Related check.** `RelatedOwnersCheck`, a `DocCheck` in `docspecsite.check` built by `Checker` with the loaded `DocSet`, enforces the `related_owners` rule of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status).
  It takes the layers of the `related_owners` option from the doc's rule set and the statuses of the named docs from the `DocSet`, so it needs no second read of any file.
  It reads the `related` entries as `DocLinks` reads every front-matter link (anchor removed, path normalized), so an entry names the same doc for it as for the link check.
- **Title check.** `TitleCheck` in `docspecsite.check` enforces [DSR-52](../behavior/docs-format.md#requirements).
  As a `DocCheck`, it skips a doc whose front matter did not load or whose rule set has `body_checks` false.
  It is also a [`FileCheck`](check-warnings.md#the-text-checks), and as one it runs on a [listed outside file](check-warnings.md#listed-outside-files) whatever the file's front matter.
  It takes the headings from `MarkdownText`.
- **Rendering** does not touch status notes: they are ordinary block quotes in the body.
  The badges and the statuses that index entries show ([DSR-48](../behavior/status-notes.md#requirements), [DSR-49](../behavior/status-notes.md#requirements)) are drawn from the values of `DocStatus`.
  The status board's groups come from the scheduled statuses.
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
