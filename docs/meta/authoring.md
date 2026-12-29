---
title: Writing docs
summary: How to write a doc that works for both humans and AI agents — page shape, style per layer, size limits, and the templates to start from.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, writing, style, templates]
related:
  - meta/layers.md
  - meta/templates/index.md
  - agents/reading-strategy.md
---

# Writing docs

## Page shape

Docs follow this shape where it fits, so readers (and agents) know where to stop.
The front matter and the title are required, and `docspecsite check` enforces them; the rest is guidance:

1. **Front matter** ([front-matter.md](front-matter.md)).
2. **Title**: the doc's first level-1 heading, right after the front matter; only blank lines may come between them.
   Either Markdown style works (`# Import`, or a line underlined with `===`); none is enforced.
   It is the doc's only level-1 heading; every other heading is level 2 or deeper.
   The check reports text before the title, a doc without one, and a second level-1 heading.
   No "Up" link: the parent is implied by the path and rendered as a breadcrumb.
   An `index.md` title also names its folder: the site shows it above the folder's docs in the sidebar and the breadcrumb.
   So it is the section's name, short and plain, that reads well as their parent, such as "Architecture" rather than "Architecture overview".
3. **Document brief** — the paragraph right after the title: the whole doc in 2–5 sentences.
   It is not the front-matter `summary`, which is one sentence for listings and indexes.
   Someone who reads only this should come away with a correct picture.
   Tables, lists and code read better in the body's sections than here: a rendered page may insert a generated contents list right after this paragraph, before the first section.
   The title and the brief carry no [status note](lifecycle.md#status-notes): the doc's whole `status` describes them, so in a partly built doc the brief may mention built and unbuilt parts alike.
4. **Body** — the details, in sections.
5. **See also** — links across layers and to deeper docs, each with a few words on what the reader will find there.

## Writing for agents as well as humans

- **Self-contained at its depth.**
  Define terms or link to where they are defined; do not rely on the reader having read sibling docs.
  A link with a one-clause gist counts as self-contained for a fact that another layer owns.
  A doc does not repeat what the index docs above it say: a reader who misses context finds it there ([architecture-docs.md](architecture-docs.md#where-a-piece-goes)).
- **Point, don't paste.**
  Mention what another doc says only where this doc's own statements or choices need it to be right.
  Then never copy it: summarize it in one line and link it.
  Duplicated details drift apart.
  A sentence that links a section does not repeat that section's cases or rules.
  It keeps at most the link, a gist of one clause, and what this doc adds.
  The same holds for a detail that a third party owns, such as a tool or a standard: name the owner, or link its page under `docs/reference/external/`.
  A scenario doc's Feature introduction links the rule it has cases for and does not restate it.
  Between layers the same holds: each fact has one owning layer, and another layer names it in one clause with a link and adds only its own part ([layers.md](layers.md)).
- **Two columns are a list.**
  A table is for three or more columns compared down the rows.
  Content with two columns is a list, `- **Item**: text`.
  A table that tooling reads stays a table, such as the component list in `architecture/components.md`, the vocabularies in [vocabulary.md](vocabulary.md) and the milestones in `roadmap.md`.
  A glossary with a heading per term keeps its headings, because other docs link their anchors.
- **Cases, not wording.**
  A doc says when a message appears, what it means for the person, and what they can do next.
  The exact wording of messages, labels and dialogs belongs to the code.
  Exact text stays in a doc in two cases:
  - A code name that tools rely on, such as a warning kind, an exit code or a field name, and text that a parser recognizes, which a doc names as a setting with its default when it is configurable.
  - Words a person must accept, type or rely on legally, such as consent text or a phrase typed to confirm a deletion.
- **Say what is *not* covered** and where it lives, when a reader is likely to look here for it: a parent or sibling doc, another part or layer, or a design not written yet.
  An `index.md` does not list its own child docs there: its folder covers them, and "Docs in this folder" maps them.
- **Be concrete.**
  Exact names, values, limits and examples beat adjectives.
- **Keep it small.**
  A doc stays under 30,000 characters; lines say little when each holds one sentence.
  Past that, review whether to split it into a directory ([structure.md](structure.md#growing-a-doc-into-a-directory)).
  The check reports an oversized doc as the `doc.size` warning kind, at a level below the template's `fail_on`, so a split is advised, not required, and is decided doc by doc.
  Scenario docs have no size limit: each is a list of cases read one scenario at a time, so its total length says little.
  The template's `docspecsite.toml` turns `doc.size` off for `docs/scenarios/`.
- **Present tense, target state.**
  "The system does X", never "we will add X" or "X was changed".
  A spec says what the system does, for a reader who knows no earlier version of it.
  It does not compare the system with an earlier state ("no longer prepared", "is no enum", "stays as it was") or list what the system does not do.
  A problem or a limit that a user meets stays, such as "the file is not valid TOML".
  Only the upgrade guide and ADRs describe earlier releases.
  Any other doc mentions one in at most one short sentence that links to the guide ([versioning.md](versioning.md#upgrading-between-releases)).
  Why another way was not taken goes to the ADR of the decision, or briefly to an architecture doc's "Ways not taken" ([architecture-docs.md](architecture-docs.md#ways-not-taken)), and the spec links the ADR.
  A statement of what is not covered, with where it lives, stays allowed.
  A draft may also hold what [lifecycle.md](lifecycle.md#drafts) lists, such as open questions.

## Terms and abbreviations

The **first use** of an abbreviation or project-specific term in each doc is either spelled out — "ADR (architecture decision record)" — or linked to where the term is defined: its home, or its glossary entry.
A doc may be the first one someone (or an agent) reads, so never assume terms were introduced elsewhere.
IDs defined in another doc (e.g. requirement numbers like DSR-3, or ADR IDs like BASE-0004) are always **links** to where they are defined, at every mention, not only the first.
A term has one **home**, where it is defined in full: the "Terms" section of the part that uses it, or the section of the thing it names.

- A term used in one part only (one doc, or one folder) is defined at its home and is not in a glossary.
- A term used in more than one part or layer may also have a glossary entry: one clause and a link to its home.
- A term without a home, such as a tool's name, is defined in the glossary itself.

Glossary entries go to the right glossary in the same change: [meta/glossary.md](glossary.md) (documentation terms), [behavior/glossary.md](../behavior/glossary.md) (product terms), [architecture/glossary.md](../architecture/glossary.md) (technical terms and tools).

## Line breaks

Each sentence goes on its own line.
There is still no hard wrap: a paragraph is never wrapped at a fixed width, because re-wrapping turns a one-word edit into a multi-line diff.
Readers use soft wrap, and one sentence per line makes diffs and `git blame` work per sentence.
Sentences may share a line only while the line stays at or under 120 characters of visible text, which is the text without link targets or Markdown markers, with code spans counted.
The rule holds inside list items, with continuation lines indented, and inside block quotes, with continued `>` lines.
A bold label that starts a line may be followed by the sentence it labels.
A table cell is exempt, since a cell cannot hold a line break.
A line over 800 characters is a signal, not a must-split: handle it as [Long sentences](#long-sentences) says.
The check reports these as the `text.sentences_per_line` and `text.line_length` warning kinds.
Formatters must preserve line breaks as written.

## List items

Each item of a list starts with a capital letter and ends with a dot, not with a semicolon.
An item that says what a file holds is a sentence with the file's name in it: "`orders.md` says how an order is placed.", not "orders.md: how an order is placed".

Exceptions:

- A first word that is code or a name written in small letters keeps its small letter.
- An item that is only a link needs no dot.
- An index entry has the form that [structure.md](structure.md#every-directory-has-an-indexmd) gives, and needs no dot.

The form holds for the lists you write or change.
Older lists need no cleanup of their own.

## Names of files, packages and products

- **A file, package, module or command,** as it is typed in code or on a command line, is written as code, in any letter case: `authoring.md`, `aiohttp`, `Newtonsoft.Json`.
- **A product** is plain text in its own spelling, also when the name is a regular word: Docker, Sphinx, and Procrastinate.
  A name that the product itself writes in small letters is always code, such as `uv`.

When a product and its package have the same spelling, the sentence decides which one is meant.
The rule does not cover link texts, titles and headings.

The rule holds for the sentences you write or change.
Older text needs no cleanup of its own.

## Long sentences

The forms below apply only to a sentence over 120 characters of visible text.
A sentence at or under that limit stays as it is, such as one that lists five or six short items.

- **A list inside a sentence or a paragraph.**
  Trigger in a sentence: four or more items, of which two or more carry their own detail.
  Trigger in a paragraph: three or more sentences that each state a separate case, such as a variant, a condition or one more place where the rule holds, so that their order could change without changing the meaning.
  Not a trigger: a chain of reasoning in which each sentence builds on the one before, steps in order (a numbered list), or two cases.
  Fix: a lead sentence that ends with a colon, then a list, or a pointer to the place that already lists the items.
  A sentence that holds for every case stays below the list.
- **Facts joined by `;`.**
  Trigger: clauses joined by `;` that have different subjects, or a sentence that announces a count of three or more.
  Fix: the clauses become sentences, and a counted sentence becomes a list.
- **A rule with its exceptions and examples.**
  Trigger: the rule's only statement has two or more of: branches that each carry an example, an exception clause, a consequence after a colon.
  Fix: the lightest one that reads in one pass, usually the rule in one sentence and its exception or example in the next.
  A list is for three or more branches, and a subsection only for branches that each need paragraphs of their own.

Restated detail and nested parentheses stay banned at any length: see "Point, don't paste" above and [Parentheses](#parentheses).
A table cell over 200 characters moves its detail below the table or into a list; the check reports it as the `text.table_cell_length` warning kind.
A sentence without these forms may stay long, such as one causal argument that needs its parts.
Over 800 characters it is read again for clarity.
When a reader would need to read it twice, it is rephrased or split.
It stays only when a split would lose the link between its parts.

## Parentheses

A parenthesis stays short.
One of about 12 words or fewer that serves the sentence's point stays, even one with its own verb that explains.
An example is "don't call `make smart-run` (it sometimes triggers a full build, which is slow)".

A parenthesis may hold:

- A short clarification or remark.
- A few short examples, "etc." included.
- A link.
- An evidence stamp in an architecture doc, such as the tool versions and date of a trial.

These move out of a parenthesis:

- **A detail a third party owns.**
  Name the owner instead of restating a tool's or a standard's rules, as in "one that pip accepts" or "not a valid Python identifier".
- **A term definition.**
  It becomes a link to where the term is defined, its home or its glossary entry: "ADR (architecture decision record)" becomes a link to the glossary's ADR entry.
- **Our own system's details.**
  A few short examples are fine, as in "letters, digits and underscores, etc.".
  The full rule spelled out goes to its own sentence or to the section that owns it.

A parenthesis never holds another parenthesis, whatever its length: reword so that none does.
The check reports a nested parenthesis as the `text.nested_parentheses` warning kind.

## Style per layer

- **Behavior** — plain language, no jargon.
  Concepts, capabilities, rules, limits.
  Test: could a non-developer user review it?
  Exact encodings go to a list, a table or scenario cases, not into running prose.
- **Scenarios** — Gherkin in ```` ```gherkin ```` blocks.
  One `Feature` per doc (or per section), one behavior per `Scenario`, actor stated in each.
  Each `Feature`'s intro, the text before its block, links the section of the behavior or UI doc whose rule it gives cases for ([lifecycle.md](lifecycle.md#scenario-docs)).
  Use `Background` for shared setup and `Scenario Outline` + `Examples` for variations.
  Steps describe *what*, not *how* ("When I place the order", not "When I click the blue button").
  A step checks what a message tells, not its words ("Then I am told that the order costs more than is left"), apart from the exact text that "Cases, not wording" keeps.
- **Architecture** — technical, with reasoning.
  It names the parts that carry a design decision and leaves a full catalogue of classes or modules to the code reference.
  It holds what stays true across a rewrite of the code: which part owns what, what is written in one database transaction, the lock and its order, what a failure leaves and who repairs it, and where a setting is read.
  It holds each capability of an interface with its purpose and limits, at the place that uses it, and leaves the names, types and defaults of arguments to the docstring.
  Its headings come from [architecture-docs.md](architecture-docs.md).
  Diagrams as Mermaid code blocks.
  Decisions as ADRs ([architecture decision records](glossary.md#adr)); design docs link to the ADRs that justify them.
- **UI** — what the user sees: screens, flows, layout; diagrams as Mermaid or committed images. No implementation details.
- **Guides** — imperative, numbered steps with exact commands, what success looks like, and how to undo.
  Link to architecture for the *why*.
- **Agents** — imperative and short.
  Rules first, explanations after.
- **Docstrings** (shown in the reference layer) — the contract of the code element: what, inputs, outputs, errors, and `Docs:` links to the spec it implements.

## Templates

Start every new doc from a template in [templates/](templates/index.md).
