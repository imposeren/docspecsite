---
title: Documentation layers
summary: The parallel layers of documentation, who each is for, what belongs in each, and what does not.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, layers, rules]
related:
  - meta/structure.md
  - meta/authoring.md
  - meta/architecture-docs.md
---

# Documentation layers

A **layer** is one parallel view of the whole system, written for a particular reader and purpose.
Layers are not sequential steps: the same feature typically appears in several layers at once, at mirrored paths (see [structure.md](structure.md#mirrored-paths)).

**Each fact has one owning layer.**
Another layer may name the fact in one clause with a link, and it then adds only what its own reader needs and the owner does not say.
Each layer below says what it owns and what it leaves to which layer.
[Choosing a layer](#choosing-a-layer) gives the tests for a sentence.

## Overview

| Layer | Directory | Reader | Answers |
| -- | -- | -- | -- |
| root | `docs/index.md` | everyone | Where do I start? |
| meta | `docs/meta/` | doc authors, agents | How do docs work here? |
| behavior | `docs/behavior/` | anyone, incl. non-developers | What does the system do, and why? |
| scenarios | `docs/scenarios/` | product, QA, developers | Exactly what happens in situation X? |
| architecture | `docs/architecture/` | developers, operators | How is it built, and why this way? |
| ui | `docs/ui/` | designers, frontend developers, product | What does the user see, and how do they move between screens? |
| guides | `docs/guides/` | developers, operators, agents | How do I do task X, step by step? |
| agents | `docs/agents/` | AI agents and their users | How should an agent work here? |
| reference | `docs/reference/` (partly generated) | developers, agents | What exactly does this module, endpoint or external platform offer? |

## meta

Rules of the documentation system itself.
They hold for any docs tooling.
Changes here change how every other doc is written, so they should be rare and deliberate.

## behavior

Plain-language requirements: concepts, capabilities, rules and constraints the way a non-developer would explain them.
Behavior owns the rules of the product: what a person or an operator can do, see and rely on, and why.
It leaves exact cases to scenarios, the look of screens to UI, how a rule is kept to architecture, and the wording of messages to the code ([authoring.md](authoring.md#writing-for-agents-as-well-as-humans), "Cases, not wording").
**Not here:** class names, endpoints, database tables and library names.
If a sentence would only make sense to a developer, it belongs in architecture.

## scenarios

Concrete, checkable situations in **Gherkin** (Feature / Scenario / Given / When / Then), embedded in Markdown so docs keep front matter and prose.
Each scenario names its actor ("As an anonymous visitor", "As a signed-in customer with a saved payment method").
Scenarios are precise enough to become automated acceptance tests later.
They own the exact cases: concrete values in, a concrete outcome out.
They leave the rule in general words to behavior or UI, whose section each `Feature` links ([authoring.md](authoring.md#style-per-layer)), and add no rule of their own.
A scenario doc has no build status ([lifecycle.md](lifecycle.md#scenario-docs)).
**Not here:** implementation details, or UI pixel specifics unless they *are* the behavior.

## architecture

Technical design: services, data model, integrations, infrastructure, tooling, and **decisions** recorded as ADRs ([architecture decision records](glossary.md#adr)) in `architecture/decisions/`.
Architecture owns how the system keeps the rules: the parts, their data and relations, flows, what is written in one database transaction, locks and leases, timeouts and recovery, and where each limit and setting is read and checked.
It also owns the rules that only the system has, such as a lock order, and the guarantees the system itself keeps, such as what a crash leaves.
It names each of them, and the place where each product rule is enforced, by their exact names.
It says why this way, links the ADRs, and names the ways not taken that a builder would likely try ([architecture-docs.md](architecture-docs.md#ways-not-taken)).
Its headings and how a doc is cut are in [architecture-docs.md](architecture-docs.md).
An ADR owns one technology choice: the options, the pick, the reasons, and a short note on its use ([agents/working-from-specs.md](../agents/working-from-specs.md#decision-records-adrs)).
What is built with the choice belongs to architecture.
**Not here:**

- The product's rules: an architecture doc links the rule in behavior and says where and how it is enforced.
- Per-function or per-endpoint reference (that is the reference layer).
- A library's internals or line-level mechanics: those belong in the code's docstrings and, for an algorithm that is not obvious, in a comment where it is implemented.
- A library's or tool's own effect, unless something here is built or chosen because of it, or it is a cost of a choice the doc states.
  Such an effect is stated with what is built or chosen, or with the choice.

## ui

The user interface: screens, user flows between them, layout and wireframes, and design-system rules (components, colors and typography).
Describes what users *see*, while the behavior layer says what the system *does* and scenarios say exactly what happens.
UI owns what is on a screen and how a person moves: screens, controls and their states.
The words a UI doc shows on a screen are placeholders that make the screen readable, and the build may word them differently.
It leaves whether something is allowed, and when, to behavior.
**Not here:** frontend implementation (that is architecture).
Wireframes and flows are kept as text-based diagrams (Mermaid) or images committed next to the doc.

## guides

Step-by-step procedures for tasks people and agents perform on the project: "add an API endpoint", "add a database migration", "release and roll back", and "rotate a secret".
A guide describes the **current** way to do something (target state, like every doc), not a one-off change.
Guides link to the architecture docs that explain *why*, and architecture docs link to the guides that say *how to*.
The upgrade guide is current in the same way: it says how to reach the current release from an earlier one ([versioning.md](versioning.md#upgrading-between-releases)).
**Not here:** explanations of design (architecture) or one-time instructions.

## agents

Guidance for AI agents: reading strategy, how to turn specs into work, conventions an agent must not break, and setup for people using Claude Code.
Complements the short root `CLAUDE.md`, which points here.

## reference

Precise lookup information. Three parts:

- `reference/code/` is **generated** from the code and its docstrings (the programming interface of the code).
  It is never edited by hand.
- `reference/web-api/` is **generated** from the committed, machine-readable schema of the web (HTTP) API.
  It is never edited by hand.
- `reference/external/` holds **hand-written** facts about third-party platforms the project depends on: what their APIs offer, limits and quotas, terms of use and quirks.
  Each platform has one doc (or directory), with links to the platform's own documentation and the date on which the facts were checked.
  Hand-written docs link *into* it with `code:` and `web-api:` links, and code docstrings link *back* to hand-written docs (see [linking.md](linking.md#code-links)).

## Choosing a layer

Ask who needs the sentence you are writing:

- A non-developer needs it → **behavior**.
- A tester needs to verify it → **scenarios**.
- It explains one function's contract → **docstring** (appears in **reference**).
- It defines a web API endpoint → the endpoint's code and schema (appears in **reference**).
- It says how to perform a task, step by step → **guides**.
- It describes what a screen looks like or how users move between screens → **ui**.
- It is a fact about a third-party platform (API capabilities, limits, terms) → **reference** (`reference/external/`).
- It tells an agent how to behave → **agents**.

For a sentence that states a rule or a limit, two tests decide between behavior, scenarios, UI, architecture and an ADR.
They are tests for a writer and a reviewer.
Nobody goes through a doc sentence by sentence with them.

**The thought test.**
Imagine the system were built another way (nothing is rebuilt).
Is the sentence still true?

- Still true, and a person could check it in the running app: a product rule.
  It belongs to **behavior**, and elsewhere it is a link.
- Still true only for these concrete values: a **scenario**.
- True only while this screen looks this way: **ui**.
- No longer true: **architecture**, unless it is a library's or tool's own effect that architecture's "Not here" leaves out.
- It compares this way with another: the **ADR**, or "Ways not taken" of the architecture doc.

**The tie-breaker**, for a sentence in an architecture doc that the thought test leaves in doubt: take the sentence out.
Does a builder lose where or how something is done, or only what is done?
Losing only "what" means the link already carried it.

```mermaid
flowchart TD
    S["A sentence that states a rule or a limit"] --> A{"Still true if the system were built another way?"}
    A -- no --> X{"A library's or tool's own effect that architecture's Not here leaves out?"}
    X -- yes --> N["left out"]
    X -- no --> ARCH["architecture"]
    A -- yes --> B{"Compares this way with another?"}
    B -- yes --> ADR["the ADR, or Ways not taken"]
    B -- no --> C{"True only for these concrete values?"}
    C -- yes --> SC["scenarios"]
    C -- no --> D{"True only while a screen looks this way?"}
    D -- yes --> UI["ui"]
    D -- no --> E{"Can a person check it in the running app?"}
    E -- yes --> BEH["behavior, and a link elsewhere"]
    E -- no --> SYS["architecture, as a rule only the system has"]
    ARCH -. in doubt .-> T{"Taken out, does a builder lose where or how?"}
    T -- no --> L["a link to behavior"]
```

**A rule that has no behavior home.**
A product rule that a person or an operator can observe gets its behavior home before the architecture that enforces it is written.
An effect that holds only because of a tool, or of how a part is built, is no product rule, even when a person can observe it.
When the area has no behavior doc, the writer adds the section or the doc first.
A behavior doc is named after what the person knows, so its path may differ from the path of the architecture part that enforces its rules, and the `related` field links the two both ways, except to a draft ([lifecycle.md](lifecycle.md#links-to-a-draft)).
A rule that only the system has needs no behavior home.

A layer that names a fact another layer owns links it ([linking.md](linking.md)).
