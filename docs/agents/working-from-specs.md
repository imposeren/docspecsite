---
title: Working from specs
summary: How agents and people work from the specs — designing new work, building from specified docs, and writing specs and ADRs.
layer: agents
status: implemented
components: [agents]
tags: [agents, workflow, adr, project-management]
related:
  - meta/lifecycle.md
  - architecture/decisions/index.md
---

# Working from specs

## Preparing a task brief

Work that touches two or more docs in one layer, or sections of a partly built doc first gets a **task brief**: an index into the specs that says what to build and where its rules are.
A doc together with its [mirrored](../meta/structure.md#mirrored-paths) counterparts in other layers counts as one doc: work on one whole doc and its mirrors goes straight to the plan.
A counterpart that `related:` links where the paths differ counts as a mirror too, at most one per layer.
Work that touches two or more docs of one layer still gets a task brief, also when the `related:` field links them all to one doc.

1. A fresh agent that works only over the docs (in Claude Code, the `task-collector` agent) writes the brief as the first section of the plan file, `notes/<topic>/plan.md` in the work branch's [notes folder](../meta/structure.md#outside-docs).
   It does not read the code: where the change goes in the code is for the planner and the implementer to find.
2. The brief points to the docs instead of retelling them, and adds no requirement of its own.
   It has six parts:
   - **Scope:** each doc and section to build, with its status (`specified`, `changed`, or the status notes of a partly built doc) and, for `changed` docs, the commit that changed them.
     When the work is for one milestone, only the docs and sections due in it are in the scope ([milestone notes](../meta/lifecycle.md#milestone-notes)).
     A `draft` or `parked-draft` doc is never in the scope.
     A draft whose `related` front-matter field names a doc in the scope goes on the reading list as context, and its open questions are not the brief's open questions.
     Work the user has already described as a task (a list of code-only fixes whose spec is right, say) goes below that as one line, a link to the list or its items word for word when it is only in the request, not mapped doc by doc or turned into questions.
   - **Acceptance criteria:** links to the scenario sections that decide whether the work is done: those whose `Feature` intros link the sections being built ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).
     A rule is quoted word for word only where one exact value or message decides the outcome.
   - **Decisions:** the ADRs that apply, and each decision the task needs that no ADR covers.
   - **Open questions:** each place where a builder would build something wrong without an answer and a wrong choice is costly to undo (stored data, an interface or message others rely on, a rule in another doc) — a rule the work needs that no doc gives, two docs that disagree, a needed decision without an ADR — each with a recommended answer.
   - **Defaults:** each other case in the scope's sections where the choice changes what a user sees, with the default the brief proposes; a case where any reasonable choice gives the same result, and misuse the scope's docs do not touch, is not listed.
   - **Reading list:** each doc to read, with one line on what the implementer needs from it.
     It names an index doc above an architecture doc where that doc relies on it for context, since a doc does not repeat what its parents say ([reading-strategy.md](reading-strategy.md#steps)).
3. The open questions go to the user in at most two rounds of dialog; the questions left after them, and the defaults, are shown in one message, each with why it should be answered or the default taken for it, and the user may answer any of them there.
   The user accepts or replaces each default; a replaced default is handled as an answered question.
   No new questions are prepared after that, unless one of the user's own answers opens a new point: then one follow-up question about that point, asked the same way.
   Each answer, and each accepted default, is written into the docs by its kind:
   a missing rule, or two docs that disagree, by a spec fix (a `spec:` commit, as in [changing what the system does](#changing-what-the-system-does)); a needed decision by a `proposed` ADR with the answer as its recommendation, which the user decides ([below](#decision-records-adrs)).
   These spec fixes get one **consistency review** of their diff by a fresh agent that did not write them, limited to consistency checks.
   It checks that the fix agrees with the docs around it, says each fact once, reads one way and describes the target state.
   Its findings are fixed or go to the user, and the fixes are not reviewed again.
   Then the brief is updated once, only where the fixes changed something, without a new search for gaps, and the user reviews it.
4. Only then is the rest of the plan written, citing the brief and the docs; each plan task names the docs from the brief that it needs, so an implementer starts from those links; those docs are also what the task's spec review checks its code against.
   The final review checks the code against the docs in the brief's scope ([step 6 below](#implementing-a-specified-doc)).

## Implementing a `specified` doc

1. Read the task brief, if there is one, and the docs it lists; otherwise read the doc and its counterparts ([reading-strategy.md](reading-strategy.md)).
   The scenarios whose `Feature` intros link the sections being built are the acceptance criteria ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).

2. If anything needed to build it is ambiguous or missing, **fix the spec first** (or ask) — don't encode a guess only in code.

3. Write tests from the scenarios first, then the code:

   - A change to existing logic starts with a test that fails — run it and see it fail before changing the code.
   - New code (a new function, class or module) also gets its tests first, but don't run them while they can only fail on a missing import or attribute; run them once the code exists.

   Add `Docs: <path>` lines to docstrings of the main code elements, and `code:` entries to the doc.
   If the project validates the references in its code (`Docs:` lines, and references to other code in docstrings), run the code check once the implementation is done (`docker compose run --rm docs check --optional-checks code`).

4. Set the doc's `status: implemented` (and its parents' if all their children are done).
   When only some sections are built, the doc's `status` lists the statuses that are left, and the sections not built yet keep their [status notes](../meta/lifecycle.md#status-notes).
   A built section loses its status note, and its [milestone note](../meta/lifecycle.md#milestone-notes) if it has one.
   A scenario doc gets no build status ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).

5. Write or update the [guides](../guides/index.md) for any new procedure it introduces (setup, migration, release step): whoever builds a thing writes its guide.
   From `v1.0.0` on, a change that needs an action from users who upgrade is added to its release's entry in the upgrade guide ([meta/versioning.md](../meta/versioning.md#upgrading-between-releases)).

6. Run the checks — stage the change and run `prek run` (the commit hooks, on the staged files only), and the tests — then get the change reviewed before proposing a commit ([quality-gate.md](../architecture/quality-gate.md#review-before-commit)):

   - The **spec review**: a review in a fresh context checks the change against the docs it implements (for a planned task, the docs the task names): does the code do what they say, are statuses honest, and does nothing contradict an `implemented` doc the changed code relates to (its `Docs:` lines and `code:` entries).
     It does not judge the change against the plan, the brief or code-quality rules.
     The spec review also checks each item of the [review checklist](../architecture/review-checklist.md) that the change triggers, once the checklist's status is `implemented`.
     A `draft` or `parked-draft` checklist is not checked, even when it holds items.
     The review may suggest a new item as a finding when the change brings a step no tool can detect, and the user decides whether it is added.
   - The **code review**: the code itself is reviewed separately, by the project's code review (in Claude Code, `/code-review` or an equivalent review skill).
   - A change to behavior is also checked live: run the changed command or endpoint and look at its output.
   - Fix what the review finds, and say in the summary what it found and what was left; if the review was skipped, say so and why.

## Changing what the system does

Edit the docs to describe the **new target state** in every layer concerned (behavior → scenarios → UI → architecture), set them to `changed` (for what the code already implements in an older form) or `specified` (for what is new), or mark only the sections that change ([meta/lifecycle.md](../meta/lifecycle.md#partly-built-docs)).
A scenario doc is edited in place without a build status, and the section that owns its new or changed cases is marked `changed` when it is `implemented` ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).
A change is written in the layer that owns the fact ([meta/layers.md](../meta/layers.md)).
The other layers change only where their own part changes.
Commit them together with a subject like `spec: <what changed>`.
That commit is the change request; implementing it follows the steps above.
Write and edit the doc text as [Writing and editing doc text](#writing-and-editing-doc-text) says.

## Sharing a draft or an idea

Outside the docs written from an approved design ([Designing before specifying](#designing-before-specifying)), write a draft or an idea into `docs/` only when the user asks for it ([meta/structure.md](../meta/structure.md#outside-docs)).

1. Write it from its template at the path of its part ([Writing a new doc](#writing-a-new-doc)), or as an idea draft named and placed as [meta/lifecycle.md](../meta/lifecycle.md#idea-drafts) says.
   Give it the status by the rule in [meta/lifecycle.md](../meta/lifecycle.md#drafts): `draft` when it is the work under way or the user takes it up at once, otherwise `parked-draft`.
   Its `related:` links go one way, from the draft ([meta/lifecycle.md](../meta/lifecycle.md#links-to-a-draft)).
2. Set its `milestone` to the one the user names, else `later`.
   A scenario doc or glossary gets none.
3. List it in the parent `index.md` with its entry marked as a draft, unless the project leaves drafts out of its indexes ([meta/lifecycle.md](../meta/lifecycle.md#links-to-a-draft)).
4. Give a draft with `milestone: later` a line in the `later` list of `docs/roadmap.md`.
   An item not worth a doc yet is only that line.

What a draft may hold, its moves, and where an idea for a scenario doc starts are in [meta/lifecycle.md](../meta/lifecycle.md#drafts).

A draft gets the docs check (hard rule 6 in [index.md](index.md#hard-rules)).
The plain-language review and the builder check of [Designing before specifying](#designing-before-specifying) run on its move to `specified`, not on each edit.

When the user takes a draft up, its status becomes `draft`, and the work goes through [Designing before specifying](#designing-before-specifying) with the draft as input.
The draft then makes the move that [meta/lifecycle.md](../meta/lifecycle.md#drafts) gives for its kind.
When work on it stops before it is agreed, its status becomes `parked-draft` ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).

## Designing before specifying

New design work (a feature, a component, a cross-cutting change) is first worked out with the user in a **design note**, and only then written down as specs.
A technical choice is design work too, once its discussion decides what gets built with it ([decision records](#decision-records-adrs)).
In Claude Code this is the superpowers `brainstorming` skill, then `writing-plans`; the rules below replace those skills' default locations and steps.

1. **Design note:** `notes/<topic>/design.md` in the work branch's [notes folder](../meta/structure.md#outside-docs).
   One design may cover several specs; it ends with the list of docs to create or change (path and layer; the `spec-writer` agent writes them).
   It is a working note of the branch: nothing under `docs/` links to it.
2. **Specs:** once the user approves the design, the listed docs are written as usual (the [meta rules](../meta/index.md), the agents' own rules), with the note as input, not as the spec.
   They may replace a draft, which then makes its move ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).
   They stand on their own and don't copy the note's structure; technical choices become `proposed` ADRs ([below](#decision-records-adrs)).
   The note's list of changes ("X becomes Y") describes the change, and no doc carries it as text.
   Why an option of a technical choice was not taken goes to that choice's ADR.
   The note's open points and likely changes stay in the note, and its weighed approaches go to an architecture doc's "Ways not taken" only as far as [meta/architecture-docs.md](../meta/architecture-docs.md#ways-not-taken) allows.
   Where the note conflicts with existing docs or ADRs, the conflict goes to the user instead of the note winning.
   Then a fresh subagent that has not seen the design or the code reads the behavior, scenario and UI docs the `spec-writer` lists in its report, and rewrites what a non-developer user would not understand.
   Its rewrite is checked for meaning: another fresh subagent compares the text before and after it and lists every rule, case, condition, default or message that was lost, added or changed; each one is fixed or goes to the user.
   Then comes a builder check on the specs: a fresh subagent that can read the code, and look up its symbols and their uses with the language server where the project has one, reads the new and changed specs as the planner of their implementation would, and lists every place where it would have to guess: a missing message or rule, a case two requirements answer differently, a planned code location that does not fit the code.
   Each one is fixed in the spec or goes to the user.
   A library's or tool's own effect that [meta/layers.md](../meta/layers.md#architecture) keeps out of architecture is removed instead.
   A missing rule is fixed in the layer that owns it, and the other layer gets at most a link.
   When behavior, scenario or UI specs have rules that architecture docs enforce, these steps and the user's review run layer by layer, as [Reviewing across layers](#reviewing-across-layers) says.
   The user reviews each layer after its steps, so they read its text once, in its final form; each step is its own commit on the spec branch, so its changes show as a plain diff.
3. **Plan:** only once those docs are `specified` (scenario docs: agreed, without `status`), an implementation plan in `notes/<topic>/plan.md` that cites them as its spec, starting with a [task brief](#preparing-a-task-brief) for work that touches two or more docs in one layer, or sections of a partly built doc; then [implementing](#implementing-a-specified-doc) as above.

### Thinking ahead

Every design, in a design note or written straight into specs, questions each assumption it would fix in place:

- **Future readiness.** Where the design depends on one tool, provider, format or service (a version control system, a database, a host, a file format), ask whether a second one is plausible.
  If it is, design the seam: a small interface the rest talks to, with today's choice as one implementation, and the way another one is added (built in, or registered by a separate package).
  If the seam is not worth building yet, the design must not block it, and a doc of a following milestone (or of `later`) proposes it.
- **Personal preference.** A value that another reasonable project could choose differently (a directory name, a file name, a naming pattern, a limit, a default behavior) is a setting with a sensible default, not a constant.
  Leave a value fixed only when changing it would break the method or other projects; the doc says why.
- **Names that leave room.** A generic word (backend, plugin, provider, handler, source) gets the domain it belongs to, in terms, headings, and settings or code names outside a namespace, whenever another thing of its kind is plausible.
- Group settings by what they belong to: options of one part go in its own section (for example `[versioning.git]` for the git backend), and an option that only applies with another one goes under it.

## Reviewing across layers

A spec change to behavior, scenario or UI docs whose rules architecture docs enforce is reviewed layer by layer, whether the change edits those architecture docs or not:

1. The behavior, scenario and UI docs get their reviews, and their fixes are applied: the plain-language rewrite, the meaning check and the builder check of [Designing before specifying](#designing-before-specifying), then the user's review.

2. The architecture docs that enforce their rules are brought in line with the fixed docs: each changed rule is enforced as it now reads.
   A dropped rule leaves the places that enforced it.
   Its section's entry goes only when the doc enforces no other rule of that section, and its mechanism goes unless another rule still relies on it.

3. A **traceability check** by a fresh agent that did not write the architecture docs takes each architecture doc that step 2 changed or whose `related:` field names a changed doc.
   It compares the doc with the behavior and UI docs its `related:` field names, and lists:

   - A section of those docs with a rule that the architecture doc enforces, missing from its [Requirements fulfilled](../meta/architecture-docs.md#requirements-fulfilled) list.
   - An entry whose places do not enforce the section's rules as that section now reads them, or whose link no longer leads to the section.
   - A product rule, as the thought test of [meta/layers.md](../meta/layers.md#choosing-a-layer) defines it, that the architecture doc states with no behavior or UI home.

   It does not list a rule that the doc only mentions while another architecture doc enforces and lists it.
   It lists nothing for a `parked-draft` doc, nor for a `draft` doc outside the work, which is treated as a parked draft until the user answers whether to park it.
   For a `draft` doc of the work, its draft-only content is listed like any other item, since it must be gone before the doc is agreed ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).
   Each item is fixed in the layer that owns the fact, or goes to the user.
   A library's or tool's own effect that [meta/layers.md](../meta/layers.md#architecture) keeps out of architecture is removed instead.

4. The architecture docs get their reviews: the builder check, then the user's.

When step 3 or step 4 changes a behavior, scenario or UI doc, the agent proposes one more run of steps 2 and 3 to the user, limited to the rules that changed.
The proposal names what could drift without it: an architecture doc that enforces the old form of a rule, or an entry that links a rule that is gone.
The user decides, and steps 2 and 3 run at most twice.

Reviewed together, the architecture is checked against behavior that is still changing: the same problem can be found in both layers, and an architecture fix can follow text that a behavior fix replaces.

## Writing a new doc

Use the `/new-doc` skill (Claude Code) or copy a [template](../meta/templates/index.md); place it at the mirrored path, or for an architecture doc as [meta/structure.md](../meta/structure.md#mirrored-paths) says; list it in the parent `index.md` with a one-line description; add `related:` links both ways, except to a draft ([meta/lifecycle.md](../meta/lifecycle.md#links-to-a-draft)).
Write its text as [Writing and editing doc text](#writing-and-editing-doc-text) says.

## Writing and editing doc text

Follow these steps whenever you write or edit a doc.

1. Write one sentence per line, as [authoring.md](../meta/authoring.md#line-breaks) says.
2. Split a long sentence by the patterns of [Long sentences](../meta/authoring.md#long-sentences) and [Parentheses](../meta/authoring.md#parentheses) while writing, not afterwards.
3. Give the lists you write or change, and the names in sentences you write or change, the form of [List items](../meta/authoring.md#list-items) and [Names of files, packages and products](../meta/authoring.md#names-of-files-packages-and-products).
4. Before handing over, run the docs check and read its warnings for the docs you touched.
5. Fix every warning on a line you wrote or changed.
   For a `text.line_length` warning on a line with none of the "Long sentences" forms, try a rewrite first.
   When the line stays, say in your summary why.
   Leave the warnings on other lines as they are, and name them in your summary.
6. When a doc you edited has a `doc.size` warning, review whether it should be split into a directory, and ask the user before splitting.
   The "Keep it small" item of [authoring.md](../meta/authoring.md#writing-for-agents-as-well-as-humans) says why the split is advice.

Only warnings on your own lines are fixed, so that a small spec change does not turn into a rewrite of the doc.
A fix after a review follows the same rule as a change: it goes to the layer that owns the fact, and the other layers get at most a link.

## Decision records (ADRs)

An ADR records **one technical decision**: context, options considered, what was chosen, consequences.
It holds the choice, the reasons and the consequences at the level of the choice.
Its Consequences may say in up to five sentences how the choice is used, a rule or a setting included.
A choice has become design work once its discussion decides more than that of what gets built with it:

- Rules the system follows, such as limits, retries or order.
- Data it keeps, such as records and statuses.
- Flows between parts.
- How the chosen tool or service is called: its API calls and settings.

It then continues as a design note ([designing before specifying](#designing-before-specifying)).
What gets built with the choice goes into a design doc, and the ADR keeps the choice and names that design doc in its `related:` list.

Unlike other docs it keeps its reasoning forever; when a decision changes, a **new** ADR supersedes the old one ([meta/lifecycle.md](../meta/lifecycle.md#adrs)).
Its ID uses this repo's prefix and the next number of that prefix ([meta/structure.md](../meta/structure.md#adr-ids)).

Agents:

- **Check** existing ADRs before proposing a technology or approach — don't re-litigate an `accepted` one without new information.
- When a task needs a decision no ADR covers (new library, service, data store, protocol, or infra change), **write an ADR with `decision: proposed`**, options and a recommendation, and ask the maintainer instead of deciding silently in code.
- When an accepted ADR is implemented, set its `status: implemented`.

Small, easily reversible choices inside one module do not need an ADR.

A package needs no ADR of its own when it only serves a choice that an `accepted` ADR already made, and no other package does the same job for that choice.
For example, `@types/node` (Node's type definitions) follows from the choice of TypeScript on Node.
The change that adds the package names it in that ADR's Consequences and says why it is needed.
That line does not count towards the five sentences on how the choice is used.
Being development-only is not enough: a test runner, such as `vitest` or `jest`, is a real choice and needs an ADR.
