---
title: Architecture docs
summary: How architecture docs are shaped — the headings they pick from, how they are cut, and how they link the rules they enforce.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, architecture, rules]
related:
  - meta/layers.md
  - meta/structure.md
  - meta/templates/architecture-doc.md
---

# Architecture docs

An architecture doc says how the system keeps the product's rules, and leaves the rules themselves to behavior ([layers.md](layers.md#architecture)).
It picks its headings from one list, in which each heading stands for a question that the behavior doc cannot answer.
The list holds at every depth: for the layer's `index.md`, for a folder's `index.md` and for a doc of one part.

## The list of headings

A doc uses the headings it has an answer for, in this order, and leaves the others out.
The [architecture-doc template](templates/architecture-doc.md) has all of them except "Docs in this folder", which only an `index.md` has ([index-doc template](templates/index-doc.md)).

| Heading | The question it answers | Comes from |
| -- | -- | -- |
| Context and scope | What does this part own? What does it rely on and offer? What does it leave to whom? | this method; `arc42`'s context and scope; the non-goals of Google's design docs |
| Requirements fulfilled | Which behavior and UI sections does this doc enforce, and where? | `arc42`'s field of a building block; the correspondences of ISO/IEC/IEEE 42010 |
| Solution strategy | How does it work, in a few lines, and why this way? | `arc42`, section 4 |
| Terms | Which words does this part use in a meaning of its own? | this method |
| Building blocks | Which things does it consist of, and what does each own, read, write and guarantee? | `arc42`, section 5 |
| Runtime | What happens, in which order, in the flows that matter: the normal one, a failure, a recovery? | `arc42`, section 6 |
| Concurrency and failure | What holds across several things or flows: what is written in one database transaction, the lock order, leases, timeouts, what a crash leaves and who repairs it? | the process view of Kruchten's 4+1 |
| Settings and limits | Which values can be set? Where does each default come from, and where is it read and checked? | this method |
| Fixed in place and seams | What is hard-wired, and why? What stays open, and how is something added? | this method |
| Ways not taken | Which other ways would a builder likely try, and why are they not taken? | the alternatives of Google's design docs; the rationale of ISO/IEC/IEEE 42010 |
| Crosscutting concepts | Which mechanisms does this part share with other parts? | `arc42`, section 8 |
| Interfaces | Through which calls, events or files does this part offer what it offers, and use what it relies on? | this method |
| Operational notes | What does an operator need to know? | this method |
| Docs in this folder | Which docs does this folder hold? Only in an `index.md` ([structure.md](structure.md#every-directory-has-an-indexmd)). | this method |
| Decisions | Which ADRs apply? | this method |
| See also | Where are the counterparts in other layers? | this method |

In the layer's `index.md`, "Solution strategy" holds the approaches that everything follows, and "Crosscutting concepts" lists the docs of mechanisms that several parts use.

## Where a piece goes

- A statement sits at the level where it fits.
  What holds for everything below a folder goes to the folder's `index.md`.
  What holds for the whole system goes to the layer's `index.md`.
- A doc does not repeat what a doc above it says.
  A reader who misses context in a doc finds it in the index docs above it, nearest first.
- A doc describes what its own part does.
  It says what another part does only where that is a constraint its choices need ([authoring.md](authoring.md#writing-for-agents-as-well-as-humans)).
  When a choice would be right even if the other part did not exist, the doc gives as its reason the part's own job or an approach of the layer's "Solution strategy", not the other part, even when the other part prompted the choice.
- The aim: for each heading of the list, the doc or a doc above it answers the question, or the question does not arise for this part.
  It is an aim for the writer and a question a reviewer may ask.
  A missing heading is never a finding by itself.
- An `index.md` has "Building blocks" only when the things differ from the files.
  When each thing has a doc of its own, the list of the folder's docs is the map.

## How a doc is cut

- The headings of the list are the top level.
  Under "Building blocks" and "Runtime", each section is named after a thing or a flow of the system: a record, a component, a lookup, a check, a lock, or a scheduled run.
- No section is named after a situation that the person meets, such as "A card that is declined".
  A situation is a behavior topic.
  In architecture it appears as an entry of "Requirements fulfilled", and as a step or a case inside the thing that handles it, such as the payment check.
- A variant or a step of a flow is a subsection of that flow. A flow with another trigger is a section of its own.
- What belongs to one thing stays in that thing's section, its guarantees included: one sentence with the mechanism, such as "a checkout that is killed halfway never charges twice, because the payment attempt is written to the database before the charge is sent".
- "Concurrency and failure" holds only what spans several things or flows.
- "Settings and limits" is one list or table for the whole doc, and each entry links the section that reads the setting.
- In a partly built doc, a section has at most one status note ([lifecycle.md](lifecycle.md#partly-built-docs)).
  Entries of "Requirements fulfilled" or "Settings and limits" whose build status differs from the doc's first status value stand under a subheading of their own, which carries the status note.
- A doc mirrors the path of the behavior it implements, never its headings ([structure.md](structure.md#mirrored-paths)).

## Requirements fulfilled

- A list, one entry per behavior or UI section whose rules the doc enforces: `- [The section's heading](link to the section): [the section here](#anchor)`.
  The entries follow the order of the behavior and UI docs.
- The link text is the heading of the behavior or UI section, word for word.
  The entry does not restate the rule, nor say how it is enforced: the linked section here says that.
- An entry names every place in this doc that enforces rules of that section, in one entry, and always names at least one.
  A place is a section here.
  In a long section, the place may name a step or a case after the link, such as "the stock check step".
  A link to a rule without a place of enforcement is not written.
- The writer fills the list before writing the rest of the doc.
- The section that enforces a rule may link the rule again where it says so.
- A doc that enforces no product rule has no such heading.
- A folder's `index.md` carries a list for the whole folder only for behavior and UI sections whose rules several docs of the folder enforce.
  Its entries name the places that enforce the section: the docs of the folder, and the index's own sections.
  Each of those docs' own lists names its sections.
  A section enforced by one doc of the folder appears only in that doc's list.

Example, in `architecture/orders/checkout.md`:

```markdown
## Requirements fulfilled

- [Paying for an order](../../behavior/orders/checkout.md#paying-for-an-order): [The payment attempt](#the-payment-attempt).
- [Rules and limits](../../behavior/orders/checkout.md#rules-and-limits): [The payment attempt](#the-payment-attempt), and [Placing an order](#placing-an-order), the stock check step.
```

## Forms of a section

The content picks the form:

- A flow of one or two parties: numbered steps, with what is written to the database at which step.
- A flow of three or more parties: a sequence diagram (Mermaid) and a few notes.
- A decision with several inputs: a table of the inputs, the answer and what is written.
- A guarantee: one sentence with its mechanism.
- A check that enforces a rule: optionally the lead-ins **Enforces**, **Where**, **Reads**, **Decides / writes**, and **Fails how**.

## Ways not taken

- An ADR holds the rejected options of a technology choice, in detail ([layers.md](layers.md#architecture)).
- An architecture doc's "Ways not taken" holds the ways that a builder would likely try on the chosen technology: those that the design note weighed, and those that the technology's own docs present as the usual approach.
  Each takes one or two lines with its reason.
- When an ADR already describes a rejected way, the architecture doc mentions it in a clause and links the ADR.
- The full list of approaches that were weighed stays in the design note ([agents/working-from-specs.md](../agents/working-from-specs.md#designing-before-specifying)).
- A design note's open points and likely changes do not become sections of a spec.

## References

The list borrows from these conventions, each read on 2026-12-10:

- **`arc42`**, template version 9.1.3: <https://arc42.org/download> and <https://docs.arc42.org/home/>.
  Requirements are referred to and not restated (section 1.1).
  Building blocks, runtime and crosscutting concepts come from sections 5, 6 and 8.
- **The C4 model**: <https://c4model.com/>.
  From it come the zoom levels, and the advice to leave the code level out of long-lived docs.
- **Philippe Kruchten, "Architectural Blueprints — The 4+1 View Model of Software Architecture"**, IEEE Software 12(6), 1995: <https://www.cs.ubc.ca/~gregor/teaching/papers/4+1view-architecture.pdf>.
  From it comes the process view, which covers concurrency, integrity and fault tolerance.
- **ISO/IEC/IEEE 42010**: <http://www.iso-architecture.org/42010/>.
  From it come the concerns, the views and the correspondences between them.
  The 2022 text was not read, so the points come from the site's pages on the 2011 requirements and the 2022 changes.
- **Malte Ubl, "Design Docs at Google"**, 2020: <https://www.industrialempathy.com/posts/design-docs-at-google/>.
  These points come from this post:
  - A design doc is not a requirements doc (section "Context and scope").
  - It names its non-goals (section "Goals and non-goals").
  - It describes the alternatives that were considered (section "Alternatives considered").
