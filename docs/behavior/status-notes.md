---
title: Partly built docs
summary: How a doc says that its sections differ in build status or milestone, and how docspecsite checks, lists and shows such a doc.
layer: behavior
status: implemented
code: [docspecsite.docs.DocStatus, docspecsite.check.StatusNoteCheck, docspecsite.check.MilestoneNoteCheck, docspecsite.markdown.MarkdownText.get_section_notes, docspecsite.problems.Problem, docspecsite.section_notes]
milestone: later
priority: should
components: [checks, queries, site]
tags: [requirements, status, checks]
related:
  - scenarios/status-notes.md
  - behavior/requirements.md
  - behavior/docs-format.md
  - behavior/commands/check.md
  - behavior/commands/list.md
  - behavior/site.md
  - behavior/layers-and-doc-kinds.md
  - architecture/statuses.md
  - meta/lifecycle.md
---

# Partly built docs

A doc can be partly built: some of its sections are true in the code, others are not yet ([meta/lifecycle.md](../meta/lifecycle.md#partly-built-docs)).
Its [status](../meta/glossary.md#status) in the [front matter](../meta/glossary.md#front-matter) is then a list, such as `status: [implemented, specified]`, and each section that differs from the first value carries a [status note](../meta/glossary.md#status-note) such as `> **Not built yet.**` among its [section notes](../meta/glossary.md#section-note).
A section that is due in another milestone than its doc says so in a [milestone note](#milestone-notes).
`docspecsite check` checks that the list and the status notes agree, `docspecsite list` finds the doc under each of its statuses and milestones, and the site shows all its statuses.
On the site, as on GitHub and in an editor, a status note reads like any other note.
[Docs without a build status](../meta/lifecycle.md#docs-without-a-build-status) are never partly built: docspecsite ignores their [build status](../meta/glossary.md#build-status), status notes and milestone notes ([docs-format.md](docs-format.md#docs-without-a-build-status), which also says which docs these are).

## Statuses

The method has these statuses, in the order in which the site lists them: `draft`, `parked-draft`, `proposed`, `specified`, `changed`, `implemented`, `deprecated`, `rejected`, `superseded` and `redirect`.
Which of them a doc may have depends on whether it is an ADR ([architecture decision record](../meta/glossary.md#adr)):

- **An ADR** is `draft`, `parked-draft`, `proposed`, `specified`, `implemented`, `rejected`, `superseded` or `redirect`.
- **Any other doc** is `draft`, `parked-draft`, `specified`, `changed`, `implemented`, `deprecated` or `redirect`.

A project's layer or doc kind may set other values with the `statuses` option ([custom statuses](layers-and-doc-kinds.md#custom-statuses)).
A project without such settings reads statuses as listed here.
A status the method does not define, such as `running`, is a custom status: the check accepts it where the doc's layer or kind allows it ([DSR-44](#requirements)).
`changed` means the doc now describes a new form of something and the code still does an older form of it.
`draft` and `parked-draft` both mark a draft, an active one and a set-aside one ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).
docspecsite checks and lists a `parked-draft` doc as it does a `draft` one, and gives its status badge a color of its own.
A `draft` ADR is still being written, and a `proposed` one is complete and waits for the user's decision.
Once the user agrees, the ADR is `specified` and waits to be built.
A `rejected` ADR was turned down, and a `superseded` one was replaced by a newer ADR.
None of the three statuses `proposed`, `rejected` and `superseded` marks a draft or is a [build status](../meta/glossary.md#build-status), and each has a badge color of its own.
These are the default status note texts, each with the status it gives its section ([DSR-45](#requirements)):

- `> **Not built yet.**`: `specified`
- `> **Changed, not built yet.**`: `changed`
- `> **Built.**`: `implemented`

A project can set its own texts in its settings file, `docspecsite.toml`, for example to write its docs in another language ([configuration.md](configuration.md)).

Text may follow the status note on the same line, such as what still works the old way.

## Milestone notes

A section has the values of its doc's `milestone` and `priority` fields, except for what its own milestone note gives.
A **milestone note** is a section note that names the [milestone](../meta/glossary.md#milestone) its section is due in, such as `` > **Milestone:** `hardening` ``.
It may also give the section's [priority](../meta/glossary.md#priority): `` > **Milestone:** `hardening`, `should` ``.
Like a status note, it covers its own section only, not the sections under deeper headings.
A section may have a milestone note with or without a status note.
How docspecsite reads it is [DSR-58](#requirements).

## Requirements

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-44** `status` is a single value that the doc's `statuses` option allows, or `redirect`, or, in a build-tracked doc, a list of distinct values from `implemented`, `specified` and `changed`.
  Each item of a list must also be in the doc's `statuses` option, so a list in an ADR holds only `implemented` and `specified`.
  A list with one value, such as `status: [specified]`, means the same as that single value and is not a problem.
  Only build statuses combine.
  Every other status, such as `draft`, `proposed`, `redirect` or a custom status, is written as a single value or as a one-value list (`status: [draft]`, `status: [proposed]`).
  Any other `status`, such as one with an unknown value (`[implemented, done]`), a number (`5`) or an empty list (`[]`), is a problem on the doc's first line.
  The problem names the statuses the doc allows.
  It has no hint, and the doc's status notes are then not checked.
  In a build-tracked doc, a list item that the doc does not allow gets a problem of its own ([check.md](commands/check.md#problems-from-layers-and-doc-kinds)).

  In a doc that is not build-tracked, the build statuses are left out first, and [DSR-53](docs-format.md#docs-without-a-build-status) says what may be left.

- **DSR-45** A section's notes are the note lines (lines starting with `>`) that come right after its heading, before any other content: a paragraph, list, table, code block or subheading.
  Each note line is one note, also when several follow each other without a blank line between them.
  The order of notes of different kinds does not matter.
  A status note is a section note that starts with one of the project's status note texts in bold, exactly as written: the [defaults](#statuses), or the ones the project sets.

  Every heading but the doc's title ([DSR-52](docs-format.md#requirements)) starts a section of its own, whatever its level, also a heading before the title and a later level-1 heading.
  A heading inside a block quote or a list starts no section.
  A section is the heading and its text up to the next heading of any level, so a `##` section does not include the `###` sections below it.
  A section with a status note has that note's status, the first one's when it has several.
  Every other section has the doc's first status, whatever the status of any heading above it.

  The title and its text up to the next heading, the doc's [document brief](../meta/glossary.md#document-brief), belong to no section and carry no status note.
  The doc's whole `status` describes them, so the brief may mention built and unbuilt parts alike.

  A milestone note is a section note too ([DSR-58](#requirements)).
  A section note with any other bold label, or with none, is ordinary text, not a problem, so new kinds of section notes do not break existing docs.

- **DSR-46** In a build-tracked doc, the check reports a problem in each case below.
  Each problem names the statuses involved and carries a hint ([DSR-51](commands/check.md#requirements)).
  A problem about a status note is reported on the status note's line, a problem about the `status` list on the doc's first line, where the front matter starts.
  Problems and hints name a section by its heading quoted with its `#` marks, exactly as written in the file (`"## Import"`), so a heading with the same words at another level is not mistaken for it, and the quoted text can be searched for in the file.
  A heading written without `#` marks, underlined with `===` or `---` on the next line, is quoted by its first line as written.
  A hint that changes `status` names the change and the whole field as it then reads: a list, or the single value when one is left (`"status: implemented"`).
  Each case below says what the problem names and what its hint offers:

  - A status that is not a build status, such as `draft` or `proposed`, combined with other statuses: the problem names that value, and the hint offers to keep it as the only status, or to remove it from `status`.
  - A value that appears twice in the `status` list: the problem names the value, and the hint offers to remove the duplicate.
  - Each value after the first that no section's status note gives: the problem names the value and the status note that would give it.
    The hint offers to add that status note to a section, or to remove the value from `status`.
  - Each status note after the first in one section, which may have at most one: the problem names the section and both status notes with their statuses, and the hint offers to keep one status note in the section.
    This is the only problem reported for that status note, and its status still counts as given by a status note, so the problem above is not reported for it.
  - A status note whose status is not in the doc's `status`: the problem names the status note, its status and the doc's `status`.
    The hint offers to add the status to `status`, or to remove the status note from its section.
    When the doc may not have that status, such as `changed` in an ADR, the hint only offers removing the status note.
  - A status note that gives the doc's first status, which its section already has without it: the problem names the section and the `status` it takes that status from, and the hint offers to remove the status note.
  - Any status note in a doc with a single status: the problem names the status note, its status and the doc's single status.
    The hint offers to add the status note's status to `status`, or to remove the status note from its section.
    When adding the status note's status would not give a valid `status`, the hint only offers removing the status note.
    This is so when the doc's single status is that same status or is not a build status, and when the doc may not have the added status.
  - A status note right under the doc's title, which is not a section: the problem says so, and the hint offers to set the doc's `status` instead.
    This is the only problem reported for that status note.

- **DSR-47** `list --status S` lists a doc whose `status` has `S` anywhere in it.
  Together with `--milestone` or `--priority`, it asks for `S` in that milestone or with that priority ([DSR-17](commands/list.md#requirements)).
  A doc without a `status`, also one whose `status` [DSR-53](docs-format.md#docs-without-a-build-status) ignores as a whole, matches no `--status`.
  The text output shows a list of statuses comma-separated, in the doc's order and without spaces (`implemented,specified`), and so does `llms.txt`, the plain-text listing of all docs for agents ([DSR-16](site.md#navigation-and-indexes)).
  In `--format json` (JSON, a data format for scripts), `status` stays a string (`"implemented"`) for a single status and is a list of strings (`["implemented", "specified"]`) for a list; a list with one value is shown as that single value, as a string.
  For a doc without a `status`, the text output leaves the status column empty (two tabs follow its path), `--format json` gives `"status": null` (`null` is JSON's word for no value), and `llms.txt` leaves out the doc's `status:` part ([DSR-16](site.md#navigation-and-indexes)).

- **DSR-48** The status board ([DSR-15](site.md#navigation-and-indexes)) lists a doc once for each of its scheduled statuses ([DSR-58](#requirements)) that has a method status: under that status, in the group of its milestone and of its priority.
  Its status groups come in the order of the list in [Statuses](#statuses), so `parked-draft` comes right after `draft`.
  A `proposed` ADR is listed under `proposed`, before the groups `specified` and `changed`, so an open decision shows apart from the work to build.
  Entries on the index pages (the status board, tag and component pages) show all of a doc's statuses.
  A doc without a `status` is not on the status board, and its entries on the tag and component pages show no status.
  A doc whose statuses are all custom is not on the board either, and its entries show those statuses as text.

- **DSR-49** A doc's page shows one status badge (a label with the status name) for each of its statuses, in the doc's order.
  The status notes in its body are shown as written, like any other note.
  A doc without a `status` has no status badge.
  A custom status has a badge in a neutral color, in both site renderers.

- **DSR-50** A project can replace the default text of each status note in `docspecsite.toml`; the texts must differ from each other, and the default text of a status the project replaced no longer counts as a status note, while the defaults of the other statuses still do.

- **DSR-58** A milestone note is a section note with the bold label `Milestone:` and, right after it, a milestone written as code (between backticks).
  The label is the same in every project.
  When exactly a comma and a space follow the milestone, and then another text written as code, that text is the section's priority.
  Anything else after the milestone is free text.

  These lines are ordinary text:

  - A line with the label `Milestone:` and no code right after it.
  - Each milestone note after the first in one section.
  - A milestone note right under the doc's title, since the doc's `milestone` covers the title and the brief.
  - Any milestone note in a doc that is not build-tracked ([DSR-53](docs-format.md#docs-without-a-build-status)).

  The check reports an unknown value in a milestone note as it reports the same value in the front matter, on the note's line and without a hint:

  - A milestone that the roadmap does not list.
  - A priority that is not one of the [priority values](../meta/front-matter.md#fields).

  It does so also when the doc's `status` is itself a problem.
  It reports nothing about the lines above that are ordinary text.
  Where the status board shows an unknown value is in [DSR-15](site.md#navigation-and-indexes).

  A **scheduled status** is a milestone and a priority together with the status that a part of the doc has there, or with no status when the doc has none.
  A doc's scheduled statuses are:

  - For the title and the brief, the doc's first status with the doc's `milestone` and `priority`.
  - For each section, its status ([DSR-45](#requirements)) with the milestone and the priority of its milestone note.
    Where no note gives one, the doc's `milestone` or `priority` counts.
    When the doc's `status` does not list the section's status, the doc's first status counts.
  - For each status in the doc's `status` that no section has, that status with the doc's `milestone` and `priority`.

  Equal ones count once.

A milestone is reached when nothing due in it with priority `must` is left to agree or to build ([meta/lifecycle.md](../meta/lifecycle.md#using-status-as-a-task-list)).
docspecsite does not compute it.

## See also

- [scenarios/status-notes.md](../scenarios/status-notes.md) — exact cases for the check, `list` and the site.
- [commands/check.md](commands/check.md) and [commands/list.md](commands/list.md) — the `check` and `list` output.
- [architecture/statuses.md](../architecture/statuses.md#statuses-and-status-notes) — how docspecsite reads statuses and status notes.
