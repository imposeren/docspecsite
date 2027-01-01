---
title: Doc lifecycle and docs as a task list
summary: What each status of a doc means, how a doc moves between the statuses, and how the statuses turn the docs into the project's task list.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, status, lifecycle, project-management, rules]
related:
  - meta/front-matter.md
  - agents/working-from-specs.md
---

# Doc lifecycle and docs as a task list

## Specs, not tickets

Docs describe **the target state** of the system, written as if it were already true: "Checkout keeps the items in the order they were added to the cart", not "Make checkout keep item order" or "Bug: items are reordered".
There are no change requests or bug reports in `docs/`.

Work arises from the **gap between docs and code**.
To ask for a change, edit the spec to describe the desired state and set its `status` field accordingly.
The diff of that commit *is* the change request.
A bug is code that contradicts an `implemented` doc.
[Scenario docs](#scenario-docs) says which failing cases of a scenario doc are bugs.

## Status values

| `status` | Meaning | Is it work? |
| -- | -- | -- |
| `draft` | Being worked on: explorative, partial or an idea, and not agreed. Do not build from it ([Drafts](#drafts)). | Spec work |
| `parked-draft` | Set aside and not agreed: an idea, or a partial description nobody is working on. Do not build from it ([Drafts](#drafts)). | No, until taken up |
| `specified` | Agreed target state, not built yet. | **Yes — to do** |
| `changed` | Agreed target state that differs from what is built, because the code still does an older form of it. | **Yes — to do** |
| `implemented` | The code (or practice) matches the doc. | No |
| `deprecated` | Still true, but scheduled to go away. The doc says what replaces it. | Removal work |
| `redirect` | The doc's content now lives elsewhere, or is gone. Its `redirect_kind` field says which ([versioning.md](versioning.md#deleting-and-renaming)). | No |

[ADRs](glossary.md#adr) have statuses of their own, listed under [ADRs](#adrs).

A doc moves between statuses in these ways:

- `draft` → `specified`, when the doc is agreed.
- `specified` → `implemented`, when the doc is built.
- `implemented` → `changed`, when the doc is edited to describe new behavior, and back to `implemented` when the code catches up, or when the change is called off and the text goes back to what is built.
- `parked-draft` → `draft`, when the doc is taken up, and back to `parked-draft` when work on it stops.
- `draft` or `parked-draft` → `redirect`, when the draft is dropped.
- `draft` → `redirect`, when the draft is merged into other docs.
- `specified`, `changed` or `implemented` → `redirect`, when the doc is renamed, moved, merged, split or grown into a directory, or when its content is replaced or removed.
- `specified` → `redirect`, when the plan is dropped.
- `implemented`, `changed` or a list of statuses → `deprecated`, when what the doc describes is scheduled to go away.
- `deprecated` → `redirect`, when it is gone, or back to the earlier status when the removal is called off.

A `parked-draft` doc is never agreed directly: it is taken up first.
A doc's life ends as a `redirect`, or with the doc's deletion ([versioning.md](versioning.md#deleting-and-renaming)).
When only some of a doc's sections change, or a doc is built in parts, it lists several statuses and marks its sections ([below](#partly-built-docs)).
For docs that describe practices rather than code (meta, agents), `implemented` means "in effect".

A parent doc's status summarizes its children: if any child is `specified` or `changed`, the parent must not claim `implemented` for that part.
Its section about the child gets a [status note](#status-notes), or the parent's whole `status` changes.

## Drafts

A draft is a doc whose `status` is `draft` or `parked-draft`: it is not agreed.
`draft` marks an **active draft**: work on it is under way.
`parked-draft` marks a **parked draft**: it is set aside, and stays until it is taken up or dropped.

The agent that does the work sets the status:

- A doc is `draft` when the user takes it up (asks to bring it to agreed), or when it is created as the work under way and the user did not say that it is set aside.
  A starter placeholder, such as a layer `index.md` or glossary that waits for the project's scope or a list that waits for its first entry, is `draft` too.
  A layer `index.md` or glossary is the first work of a new project, and a list stays `draft` until its first entry is added.
- A doc is `parked-draft` otherwise: an idea written down on the side during other work, and an active draft whose work stopped.
- Work on an active draft stops when the user says the draft is done for now or set aside, or when the branch that holds it is handed over for merge while the doc is not agreed.
  Its status then becomes `parked-draft`.
- A side request in the session (an edit to another doc, or "add this to the auth draft" for another draft) leaves an active draft `draft`.
  It changes the draft it names and leaves that draft's status as it is.
- A `draft` doc that the agent meets outside its own work was left behind (a session closed, or a branch merged, with no agent to park it).
  The agent asks the user whether to park it, and treats it as a parked draft until the user answers.

A parked draft is set to `draft` before it is agreed, also when that takes one session.

A draft is the place for an explorative or partial description of a part of the system, and for an idea: a feature or a change of direction that may be kept or dropped.
A draft of a part lives at the path that its part has or will have, and an idea draft sits where [Idea drafts](#idea-drafts) says.
A parked draft may stay on the default branch with no time limit: it stays until it is taken up or dropped.
An **agreed doc** is a `specified`, `changed` or `implemented` doc, or a scenario doc or glossary without `status`.
A `proposed`, `rejected` or `superseded` ADR is neither a draft nor an agreed doc ([ADRs](#adrs)).

Nothing is built from a draft, and its open questions are not spec gaps for an implementer to fix.

### What a draft may hold

A draft may describe only some aspects of its part.
An example is one requirement of a sign-in that is otherwise not designed: "the web API's sign-in also serves clients that are not browsers".

A draft may also hold what an agreed doc may not:

- Open questions.
- Options being weighed.
- The reasoning for a requirement, and what it costs to miss it.
- Text that does not yet follow the [layer rules](layers.md) or the [writing rules](authoring.md) for agreed text.

What a draft does state as the target is still written in present tense.
Its draft-only content sits in sections of its own where it can, such as "Open questions" or "Options".

All draft-only content is gone before the doc is agreed: before it becomes `specified`, in an ADR before it becomes `proposed`, and in a scenario doc or glossary before its `status` is removed.
While any remains, the doc stays a draft.
An ADR keeps its options and the reasoning for them, because they are part of it ([ADRs](#adrs)): they are not draft-only content there.
Where each kind goes:

- An open question is answered and becomes a rule, and one that the writer cannot answer goes to the user.
- A weighed option goes to an ADR or to "Ways not taken" ([architecture-docs.md](architecture-docs.md#ways-not-taken)).
- The reasoning stays only as far as the doc's layer owns the why ([layers.md](layers.md)).

A draft scenario doc still names an agreed behavior or UI doc in its `related` front-matter field ([below](#scenario-docs)).
So an idea for a part without an agreed behavior or UI doc starts as a behavior or UI draft.

### Active and parked drafts

The rules for drafts in this doc hold for both statuses, except these:

- An agent does not change another doc on its own because of a parked draft: its related docs are not brought in line with it, and a review of other docs reports no mismatch with it.
- An active draft's related docs are in the scope of the work on it.
  Edits made to them for the draft are part of that work.
- What the traceability check lists for each status is in [agents/working-from-specs.md](../agents/working-from-specs.md#reviewing-across-layers).

### Idea drafts

An idea that changes agreed docs is one idea draft, in one place even when it touches several layers.
It sits beside the behavior doc it changes, or in the architecture layer when it has no behavior part.
An idea that changes two or more behavior docs sits beside the one it changes most and is named after it, and its `related` field names the others.
Until it is merged, it may hold the architecture constraints that go with it.

An idea draft is named `<doc>-idea-<name>.md` and sits beside `<doc>.md`.
An idea draft for an `index.md` is named `idea-<name>.md` and sits inside that folder.
Its `related` front-matter field names every agreed doc it would change.
One agreed doc may have several idea drafts, and each is merged on its own.
The agreed doc does not wait for them: it changes as usual, and an idea draft is brought up to date when it is merged.

An idea that is a technical choice is an ADR, with the status that [ADRs](#adrs) gives, and not an idea draft.

### Links to a draft

The links go one way: a doc that is not a draft never links to a draft, in its text or in its `related` field, and a draft may link to any doc.
The rule covers drafts that propose content: explorative or partial drafts and idea drafts.
A [starter placeholder](#drafts) shipped as a draft may be linked like any doc.

Two places list a draft as navigation and not as a spec link:

- The parent `index.md`, under "Docs in this folder" like any child, with the entry marked as a draft: `- [Checkout](checkout.md) — draft: …` (a project may let its indexes [leave drafts out](structure.md#every-directory-has-an-indexmd)).
- The roadmap's [`later` list](#the-later-milestone).

A reader finds the drafts that would change a doc with the [`backlinks` command](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/commands/backlinks.md) of `docspecsite`, on the status board, or in the roadmap's [`later` list](#the-later-milestone).

### A draft's moves

- A one-line item of the roadmap's `later` list becomes a draft doc, and its list line becomes a link to the doc.
  The doc is `parked-draft` unless the user takes it up at once.
- A parked draft's status becomes `draft` when the user takes it up, and an active draft's status becomes `parked-draft` when work on it stops ([Drafts](#drafts)).
- A one-line item that gets another milestone is first written as a doc with that milestone.
- A dropped one-line item loses its line in the list.
- An active draft at its own part's path is rewritten in place into the agreed doc.
  Its index entry loses the `draft:` mark, or is added when the index left the draft out, and its counterparts add their `related` links to it.
- An active idea draft is merged into the agreed docs it names, each part into the doc of its own layer.
  An `implemented` agreed doc then becomes `changed` or gets [status notes](#status-notes), and a `specified` one stays `specified`.
  The idea draft is deleted or becomes a redirect with `redirect_kind: merged`.
  The agreed docs it was merged into, and their counterparts, add the `related` links that the merged content needs.
- A dropped draft is deleted or becomes a redirect, like any doc ([versioning.md](versioning.md#deleting-and-renaming)).
  A dropped draft ADR has [rules of its own](#adrs).
- A draft's line in the `later` list is also removed when the draft is merged or dropped ([The `later` milestone](#the-later-milestone)).

```mermaid
stateDiagram-v2
  state "later item" as item
  state "agreed doc" as agreed
  state "parked-draft" as parked_draft
  [*] --> item
  [*] --> draft: made as the work under way, or a starter placeholder
  [*] --> parked_draft: idea kept
  item --> parked_draft: written as a doc
  item --> draft: written as a doc and taken up, or given a milestone
  item --> [*]: dropped
  parked_draft --> draft: taken up
  draft --> parked_draft: work stops
  draft --> agreed: rewritten in place, or an idea draft merged
  draft --> redirect: merged or dropped
  parked_draft --> redirect: dropped
  draft --> [*]: merged or dropped, and deleted
  parked_draft --> [*]: dropped and deleted
```

## Docs without a build status

`specified`, `changed` and `implemented` are the **build status** values: they say how far the code has caught up with a doc.
These docs have no build status:

- Scenario docs, the docs of the `scenarios` layer: their cases belong to rules that behavior and UI docs own, and those docs say whether the rules are built ([below](#scenario-docs)).
- Glossaries ([structure.md](structure.md#naming) says which docs they are): they define terms and ask for nothing to be built.

Such a doc carries no build status in its `status`, no `milestone` or `priority` field, and no [status notes](#status-notes) or [milestone notes](#milestone-notes).
The rules for [partly built docs](#partly-built-docs) do not apply to it.
A doc without a build status may have `status: draft`, `parked-draft`, `deprecated` or `redirect`, also as a one-value list such as `status: [draft]` or `status: [parked-draft]`.
These are about the doc itself, not about the code.
Without `status`, it is a current, agreed doc.

Such a doc moves between statuses in these ways:

- `draft` → no `status`: the field is removed when the user agrees to the doc.
- `parked-draft` → `draft` and back, as in [Drafts](#drafts).
- `draft` or `parked-draft` → `redirect`, when the draft is dropped, or a `draft` is merged.
- No `status` → `redirect`, when the doc is renamed, moved, merged, split or grown into a directory, or when its content is replaced or removed.
- No `status` → `deprecated`, when the doc is scheduled to go away.
- `deprecated` → `redirect`, when it is gone, or back to no `status` when the removal is called off.

Such a doc's life, too, ends as a `redirect` or with its deletion.

```mermaid
stateDiagram-v2
  state "parked-draft" as parked_draft
  [*] --> draft
  [*] --> parked_draft
  parked_draft --> draft: taken up
  draft --> parked_draft: work stops
  draft --> current: the user agrees (status removed)
  current --> deprecated
  current --> redirect: renamed, moved, merged, split or grown into a directory, or content replaced or removed
  deprecated --> current: the removal is called off
  deprecated --> redirect
  draft --> redirect
  parked_draft --> redirect
```

Such a doc does not return to `draft` or `parked-draft` when it is revised: for a scenario doc, the doc that owns the rules tracks the work ([below](#scenario-docs)), and a revised glossary asks for no work.

Nobody would keep the value `implemented` true in such a doc, so it could mislead a reader: in a scenario doc, once the doc that owns its rules changes, and in a glossary, once it gains a term for something not built yet.
What `docspecsite` does with a build status, field or note that such a doc holds anyway is in [its docs](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/docs-format.md#docs-without-a-build-status).
The status views of the docs tooling (`list --status`, the status board, and the status badge of a page) leave such docs out, except those with `draft`, `parked-draft`, `deprecated` or `redirect`.

### Scenario docs

A scenario doc's `related` front-matter field names the behavior and UI docs it gives cases for, and may also name other docs, such as architecture docs, glossaries or other scenario docs.
Only a doc with a build status can be one that a scenario doc gives cases for, since the cases follow its status: a glossary does not count, not even one in the behavior or UI directory.
A scenario doc without `status` or with `status: draft` or `parked-draft` names at least one such doc there: a behavior or UI doc with a build status that is neither `deprecated` nor `redirect`.
This does not apply to an `index.md`, whose children carry the links.
The **owning section** of a `Feature` is the section that its intro links ([authoring.md](authoring.md#style-per-layer)).
Its status, the first value of its doc's `status` or its status note, says whether the cases of the `Feature` should already hold: a failing case is a bug when that section is `implemented`.
Which section owns a rule is the author's call, which a check cannot tell, so the docs check does not cover these links.

When cases are added to or changed in an agreed scenario doc, it stays without `status` and is edited in place.
What happens to the owning section depends on its status:

- An `implemented` section gets `> **Changed, not built yet.**` (or its doc becomes `changed`) until the code and the tests catch up, so `docspecsite list --status changed` and the status board list the work.
- A `specified` or `changed` section keeps its status, since its cases already count as work.

A deprecated behavior or UI doc affects the scenario docs that give cases for it:

- When every behavior and UI doc that a scenario doc gives cases for is deprecated, the scenario doc is deprecated too.
- While only some of them are, the scenario doc stays as it is, and each `Feature` that links a deprecated doc is removed when that doc becomes a redirect.

## Partly built docs

A doc can be partly built, unless it is a [doc without a build status](#docs-without-a-build-status): some of its sections are true in the code, others are not yet.
Its `status` is then a list of distinct values from `implemented`, `specified` and `changed`, such as `status: [implemented, specified]`.
The doc's title is its level-1 heading, right after the front matter ([authoring.md](authoring.md#page-shape)).
The title and the [document brief](authoring.md#page-shape) under it carry no status note: the doc's whole `status` describes them, so the brief may mention built and unbuilt parts alike.
Every other heading, at any level, starts a section of its own: the heading and its text up to the next heading of any level, so a `##` section does not include the `###` sections below it.
The first value is the status of every section without a status note, and each further value is the status note of at least one section.
`draft`, `parked-draft`, `deprecated` and `redirect` are never combined with other statuses, but each may still be written as a one-value list, such as `status: [draft]`.

### Section notes

A section's notes are the Markdown note lines that come right after its heading, before any other content (a paragraph, list, table, code block or subheading).
Each kind of section note is recognized by the bold label at its start.
There are two kinds: [status notes](#status-notes) and [milestone notes](#milestone-notes).
The order of the notes in that block does not matter.
A note line with a label that is not a known kind is ordinary text, so new kinds can be added later without breaking existing docs.

### Status notes

A status note is a section note that starts with one of these exact texts.
They are the docs tooling's defaults, and a project may set its own, for example to write its docs in another language.

- `> **Not built yet.**`: the section is `specified`, not built at all.
- `> **Changed, not built yet.**`: the section is `changed`, and the code implements an older form of it.
- `> **Built.**`: the section is `implemented`, in a doc whose first value is `specified` or `changed`.

Text may follow on the same line, such as what still works the old way: `> **Changed, not built yet.** Exports still use the old file name.`
A status note is plain text: it reads as an ordinary note on GitHub, in editors and on the rendered site.

These rules hold for every status note:

- A section has at most one status note.
- A status note gives the status of its own section only: the sections under deeper headings below it have the first value unless they have a status note of their own.
- A status note's status is in the doc's `status` list, and is not its first value.
- A doc with a single status has no status notes.
- The title and the brief carry none ([Partly built docs](#partly-built-docs)).

Which of these rules the docs check enforces is in [`docspecsite`'s docs](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/status-notes.md#requirements).

```markdown
---
status: [implemented, changed]
---

# Export

## Choosing the format

Exports are CSV or JSON.

## File name

> **Changed, not built yet.** Exports still use the old file name.

The file is named after the project and the date.
```

When a section with a status note is built, its status note is removed, and a value whose last status note is gone leaves the list.
A list with one value left may stay a list, and means the same as that single value.
The first value may change as the work goes on, such as from `[specified, implemented]` to `[implemented, specified]` once most sections are built.
The doc's status notes are then redone: every section whose state differs from the new first value gets its status note, and the status notes of the new first value are removed.
The docs check reports a status note left with the new first value, but it cannot tell a section without one that should now carry one, so redoing the status notes goes section by section.

### Milestone notes

A milestone note is a section note that gives the milestone its section is due in: `` > **Milestone:** `hardening` ``.
A section without a milestone note is due in the milestone of the doc's `milestone` field.
The milestone ID is a code span right after the label `Milestone:`, which is the same in every project.

A priority may follow the milestone, after a comma and as a code span too: `` > **Milestone:** `hardening`, `should` ``.
It is the section's priority within that milestone.
Without it, the section has the priority of the doc's `priority` field.

These rules hold for every milestone note:

- It is written only on a section that is not built, and only when the section's milestone or priority differs from the doc's.
- A note for another priority alone repeats the doc's milestone.
- It is written whether the section has a status note or not.
- Like a status note, it covers its own section only, not the sections under deeper headings, and the title and the brief carry none.
- When the section is built, its milestone note is removed, and its status note changes as [Status notes](#status-notes) says.
- A section has at most one milestone note, and of two, the first counts.
- A `Milestone:` line without a code span right after the label is ordinary text.
- The roadmap lists its milestone, and its priority is `must`, `should` or `could`, as for the `milestone` and `priority` fields.

```markdown
---
status: [implemented, specified]
milestone: first-release
priority: must
---

# Export

## Choosing the format

Exports are CSV or JSON.

## Scheduled exports

> **Not built yet.**
> **Milestone:** `hardening`, `should`

An export can run every night.
```

In this doc, "Scheduled exports" is due in `hardening`, and it does not hold back `first-release`.

New work that is due in another milestone than its doc, or has another priority, changes the doc's `milestone` and `priority` fields or adds a milestone note:

- A doc that gets a new or changed section for another milestone, or with another priority, keeps both fields, and the section gets a milestone note.
- A doc that is `changed` as a whole for another milestone gets that milestone, and the priority the change has there.
- A partly built doc whose first status becomes `specified` or `changed` gets the milestone and the priority of that unfinished work.

When a doc's `milestone` or `priority` field changes, its milestone notes are redone: each unbuilt section that keeps the old milestone or priority gets a note that says so, and a note that now equals the doc's values is removed.

## ADRs

An architecture decision record ([ADR](glossary.md#adr)) has statuses of its own:

- `draft` and `parked-draft`: waits for its writer.
  Options are still being researched, or the recommendation is missing.
  The rules for [drafts](#drafts) hold for it, so an agreed doc does not link to it.
- `proposed`: waits for the user's decision.
  The ADR is complete, with its options and a recommendation.
  Nothing is built from it.
  An agreed doc may link to it, to name the decision it waits for.
- `specified`: waits to be built.
  The user agreed to the decision.
- `implemented`: waits for nobody.
  The decision is agreed and built.
  An ADR that is built in parts lists both and marks its sections, as any [partly built doc](#partly-built-docs).
- `rejected`: the user turned the proposal down as a whole, or the ADR was dropped as a draft that was already on the default branch.
  The ADR stays, with its number and its text, and its "Decision" section gains a statement that the proposal was turned down or dropped, and why.
- `superseded`: replaced by a newer ADR, which `superseded_by` points to.
  The old ADR becomes `superseded` when the user agrees to the newer one, and keeps its status while the newer one is `proposed`.

An ADR has no other status, except `redirect` for a file that was renamed.

These rules hold for the statuses of an ADR:

- An ADR that is complete when it is first written starts as `proposed`.
  A draft ADR becomes `proposed` once it is complete.
- A draft ADR that is dropped becomes `rejected` when it is on the default branch.
  One that is only on its own branch is deleted, and its number is free again ([ADR IDs](structure.md#adr-ids)).
- A `proposed` ADR whose user picks another of its options is not rejected: it is rewritten to that option and becomes `specified`.
- An agreed ADR whose decision is dropped with nothing in its place is superseded too: a new ADR records that the decision no longer holds and why.
- A `rejected` or `superseded` ADR is closed: it never leaves that status, except for `redirect` when its file is renamed.
  Once it is closed, its text is not rewritten, and it has no `milestone` or `priority` field.
- When a rejected question comes up again, a new ADR is written, and its `related` field names the rejected one.

The ADR index (`architecture/decisions/index.md`) lists each ADR as `- [<PREFIX>-NNNN](<PREFIX>-NNNN-<slug>.md) — <status> — <title>`, with the values of a status list separated by commas.
A draft ADR is always listed, and in this form too: what [Links to a draft](#links-to-a-draft) says about index entries does not hold for it.
It groups ADRs by prefix ([structure.md](structure.md#adr-ids)).

ADRs are the one place where history is part of the content: a superseded or rejected ADR keeps its original reasoning.
All other docs only ever describe the current target.

## Using status as a task list

- "What is left to do?" → the items below, without the `parked-draft` docs, which are not listed until they are taken up:
  - Build work: the docs with `specified` or `changed` anywhere in their `status` field.
    In a partly built doc, it is the sections that are `specified` or `changed` by their status note or by the doc's first value.
  - Spec work under way: the docs with `status: draft`.
  - Removal work: the docs with `status: deprecated`.
  - Decisions that wait for the user, and are no work to build: the ADRs with `status: proposed`.
- "What is left for part X?" → the same, filtered by `components: [X]`.
- "What is next?" → `specified` docs and sections of the earliest unfinished milestone (the project's `roadmap.md`), `must` first, then `should`, then `could`.
  Which milestone a section is due in is in [Milestone notes](#milestone-notes).
- A [doc without a build status](#docs-without-a-build-status) shows here only as `draft` spec work or `deprecated` removal work (a `parked-draft` one does not show): the work of building a scenario doc's cases shows in the docs that own their rules, and a glossary asks for nothing to be built.
- Tooling provides a status board and filtered listings ([docspecsite](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/index.md)).
- The `milestone` field says *when* a target state is due, and the `priority` field how important it is within that milestone ([front-matter.md](front-matter.md)).
- A milestone is reached when no doc or section that is due in it with the priority `must` is `draft`, `parked-draft`, `proposed`, `specified` or `changed`.
  A partly built doc counts with the first value of its `status`, and each of its sections with its own status, milestone and priority.
  So a section that is due in another milestone, or is not `must`, does not hold it back.
  A `deprecated` doc does not either, since it is still true in the code.
  A `rejected` or `superseded` ADR never does.
- Granularity comes for free from depth: a depth-1 doc is an epic, and its depth-2 children are stories.

### The `later` milestone

`later` is the last milestone of the roadmap by convention: what the project wants or maybe wants and has not prioritized.
It is an ordinary milestone, and no label marks it.
Its ID is fixed because the agents and the `new-doc` skill find the milestone by this name, and renaming it means editing each of them.
The list below the roadmap table names its items: for each, a link to its doc, or one line for an item without a doc.
A draft scenario doc or glossary is not on the list: it has no milestone, and a reader finds it from its `related` docs.
A single section due in the `later` milestone gets no line there: its milestone note says it, and `docspecsite list --milestone later` finds its doc.
An item leaves the `later` milestone when the user gives it another milestone, and its list line is then removed.
