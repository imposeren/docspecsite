---
title: Directory structure and depth
summary: How docs are laid out on disk — directories and their index docs, depth, and mirrored paths across layers.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, structure, depth, rules]
related:
  - meta/layers.md
  - meta/linking.md
  - meta/versioning.md
  - meta/architecture-docs.md
---

# Directory structure and depth

## Layout

```
docs/
  index.md               depth 0 of everything
  roadmap.md             the project's milestones, in order (root level)
  <layer>/
    index.md             depth 0 of the layer: overview of the layer
    <part>.md            depth 1: one part of the system
    <part>/
      index.md           depth 1: overview of a part that has sub-parts
      <sub-part>.md      depth 2
      ...
```

Docs are "fractal": every level has the same shape — an overview that summarizes and links to more detailed docs below it.

## Depth

**Depth** is how many directories below the layer root a doc's *topic* sits.
`<layer>/index.md` is depth 0; `<layer>/x.md` and `<layer>/x/index.md` are both depth 1; `<layer>/x/y.md` is depth 2.
Depth is never written in front matter — it follows from the path.

What each depth should contain:

- **Depth 0** — what this layer covers overall, a map of its parts, and cross-cutting rules.
  Readable in a couple of minutes.
- **Depth 1** — one part of the system: purpose, main concepts, boundaries, and links to its sub-parts.
- **Depth 2+** — specifics: rules, edge cases, exact formats and detailed flows.

A reader should get a correct (if coarse) picture from any depth without reading deeper.
Deeper agreed docs refine their parent and never contradict it.
If they would, fix the parent.
A [draft](lifecycle.md#drafts) may propose a change to its parent.

## Every directory has an `index.md`

An `index.md` must:

1. Summarize the area in its document brief.
2. List every direct child doc and child directory in a `## Docs in this folder` section, one list item each with a one-line description: `- [Checkout](checkout.md) — …`, or `- [Orders](orders/index.md) — …` for a directory.
   The link text is the child's `title` from its [front matter](front-matter.md#fields), for a directory the `title` of its `index.md`.
   The index may have other sections before or after this one, but links to children elsewhere do not count as listing them.

Special cases of an entry:

- A redirect doc may be left out.
- A child whose title is a placeholder, such as a doc template, is linked by a name for what it is.
- The ADR index links each ADR by its ID instead of its title, in the form that [lifecycle.md](lifecycle.md#adrs) gives.
- A project that sets `index_must_list_drafts = false` in the `[check]` table of `docspecsite.toml` may leave out its draft child docs too ([lifecycle.md](lifecycle.md#links-to-a-draft)).
- A child directory is listed even when its own `index.md` is a draft, since the entry stands for the whole directory.

An entry states the child's role or main purpose, as its general idea, like the child's [summary](front-matter.md#fields).
It does not describe how the child's subject works: its rules, cases, steps, conditions or values.
Naming a few of the child's topics is fine.
The entry does not copy a long `summary` front-matter field either.
A redirect doc that must name all its targets is exempt.

No doc links up to its parent by hand, because the parent always follows from the path ([linking.md](linking.md#link-kinds)).
Editors and GitHub show the directory tree, and rendered pages show a generated breadcrumb.

## Mirrored paths

The same part of the system uses **the same relative path** in every layer that covers it:

```
behavior/orders/checkout.md       what checkout means for a customer
scenarios/orders/checkout.md      Given/When/Then cases for it
architecture/orders/checkout.md   how it is implemented
```

This lets humans and agents guess where the counterpart lives, and lets tooling flag missing counterparts.
Not every part needs a doc in every layer — e.g. most infrastructure topics exist only in architecture.
An architecture doc takes the mirrored path when its part implements that one capability.
The architecture doc of a part that serves several capabilities, or none directly, such as a job queue, is named after the part, and its `related` field links it with the behavior docs whose rules the part enforces, both ways, except to a draft ([lifecycle.md](lifecycle.md#links-to-a-draft)).
A doc mirrors the path, never the headings: an architecture doc's sections come from [architecture-docs.md](architecture-docs.md), not from the behavior doc's outline.
A part's path segments should come from the project's components (see [vocabulary.md](vocabulary.md)) where possible.

## Growing a doc into a directory

A part starts as a single file `x.md`.
When it needs sub-docs:

1. Create `x/index.md` with the content of `x.md` (adjusted to be an overview).
2. Add the sub-docs under `x/`.
3. Delete `x.md`, or keep it as a **redirect doc** (`redirect_kind: became-directory`) pointing to `x/index.md` ([versioning.md](versioning.md#deleting-and-renaming)).

## Naming

- Lowercase, words separated by `-`: `order-sync.md`.
- No `#`, `%` or `?` in file or directory names: they have a meaning in URLs and break links to the rendered page.
- Name the *thing*, not an action: `checkout.md`, not `add-checkout.md`.
- A glossary is named `glossary.md`, in any directory.
  One that grows into a directory becomes `glossary/` ([growing a doc into a directory](#growing-a-doc-into-a-directory)).
  Every doc named `glossary.md`, and every doc below a directory named `glossary/` at any depth, is a glossary: a doc that defines terms and has no build status ([lifecycle.md](lifecycle.md#docs-without-a-build-status)).
- ADRs ([architecture decision records](glossary.md#adr)): `architecture/decisions/<PREFIX>-NNNN-<slug>.md`, see [ADR IDs](#adr-ids).

## ADR IDs

Every ADR has an ID `<PREFIX>-NNNN`, e.g. `BASE-0002`, used in its file name (`architecture/decisions/BASE-0002-<slug>.md`), its title and every citation.

- **Prefix:** each repo has its own, set by `adr_prefix` in `docspecsite.toml` at the repo root.
  A repo can also hold **external ADRs**: ADRs that come from elsewhere and keep the ID they have there.
  `external_adr_prefixes` in `docspecsite.toml` lists their prefixes.
  `BASE` is the prefix of the template's own ADRs, which every project created from the template holds.
  A template option can bring ADRs under a prefix of its own, such as `PYRF` for the Pyrefly language server, and only projects that chose the option hold them.
- **Number:** each prefix has its own gap-free sequence, starting at `0001`.
  The number of an ADR that reached the default branch is never reused, not even after the ADR is superseded or rejected.
  When two branches take the same number, the ADR that reaches the default branch first keeps it.
  The other branch renumbers its ADR and fixes the links to it before it merges.
  A repo has one sequence for all its ADRs, whatever layer or part of the system they are about.
- **Across repos:** IDs are unique across all repos that share the template, so a doc cites an ADR of another repo by its ID, linked to that ADR in its repo.
- **In text:** cite an ADR by its ID ("BASE-0002"), not by "ADR 0002".

## Outside `docs/`

`README.md` (humans) and `CLAUDE.md` (Claude Code) at the repo root are short entry points that link into `docs/`.
From `v1.0.0` on, `CHANGELOG.md` is there too ([versioning.md](versioning.md#upgrading-between-releases)).
Working notes of a branch (its design note, its decisions log, and its plan) live in `notes/<topic>/`, where `<topic>` is the branch's name with every `/` replaced by `--` (`spec/login` → `spec--login`).
They are committed on that branch only and never reach the default branch.
They are not part of the spec and do not follow these rules.
Outside the docs written from an approved design ([Designing before specifying](../agents/working-from-specs.md#designing-before-specifying)), what a note describes becomes a [draft doc](lifecycle.md#drafts) only when the user asks for it.
An agent may propose it once, when the conversation suggests that the user wants co-authors to see something, and never writes a draft doc on its own.
The note file is not moved, and nothing under `docs/` links to it.
Design notes, implementation plans and review output stay notes.

Doc templates live inside `docs/`, in `meta/templates/`, but they are not docs either: their placeholders are not valid front matter or links, so checks, listings and backlinks skip them.
Only `meta/templates/index.md` is a doc, and it lists every template.
