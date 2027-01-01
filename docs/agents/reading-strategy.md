---
title: Reading strategy for agents
summary: How an agent finds the docs relevant to a task and reads them only as deep as the task needs.
layer: agents
status: implemented
components: [agents]
tags: [agents, navigation, context]
related:
  - meta/structure.md
  - meta/linking.md
  - meta/authoring.md
---

# Reading strategy for agents

Context is limited, and the docs are built so you can stop early.
Read **breadth-first, summaries first**, and go deeper only when the current doc does not answer your question.

## Steps

1. **Locate.**
   If you were given a doc, start there.
   Otherwise open the relevant layer's `index.md`, or list docs by a value such as their status: `docker compose run --rm docs list --status specified` ([architecture/dev-environment.md](../architecture/dev-environment.md#services)).
   `--layer`, `--component` and `--tag` filter the same way.
   Without tooling, grep front matter: `grep -rl "components: \[.*<c>" docs/`.
2. **Read the summary.**
   Front-matter `summary` plus the document brief (the first paragraph). Often enough.
   When a doc relies on terms, parts or rules it does not explain, read the index docs above it, nearest first, and stop once the context is clear.
   A doc does not repeat what its parents say ([meta/architecture-docs.md](../meta/architecture-docs.md#where-a-piece-goes)).
3. **Go across before going deep.**
   The same part lives at the same path in other layers ([mirrored paths](../meta/structure.md#mirrored-paths)): behavior says *what*, scenarios say *exactly what*, UI says *what it looks like*, architecture says *how*, and guides say *how to operate it*.
   Follow `related:` links.
4. **Go deep only for specifics** — exact rules, formats and edge cases.
5. **Check decisions** in [architecture/decisions/](../architecture/decisions/index.md) before proposing technical approaches.

## History and diffs: use git, not the site

The rendered HTML site is for humans ([docspecsite](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/index.md)).
Read raw Markdown and use Git:

- **A doc's versions**: `git log --format='%h %as %s' -- docs/<path>`.
- **What changed in each version**: `git log -p -- docs/<path>`.
- **A doc as of a commit**: `git show <sha>:docs/<path>`.
- **Changes between two versions**: `git diff <old> <new> -- docs/<path>`.
- **Which docs link here (before changing or redirecting a doc)**: `docker compose run --rm docs backlinks docs/<path>`, or, without tooling, a `grep` for the file name.

## Typical reading sets

- **Implement a feature**: behavior doc → scenarios doc (acceptance criteria) → UI doc (if it has a UI) → architecture doc → its ADRs ([architecture decision records](../meta/glossary.md#adr)).
- **Fix a bug**: the `implemented` behavior doc (or built section) it contradicts, or the scenario whose `Feature` links such a section ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)) → architecture doc.
- **Write a new spec**: [meta/layers.md](../meta/layers.md) → [meta/authoring.md](../meta/authoring.md) → for architecture, [meta/architecture-docs.md](../meta/architecture-docs.md) → template → parent `index.md` → siblings' summaries.
- **Infra / tooling change**: architecture doc for the area → its ADRs → the guides for that area.
- **Integrate an external platform**: its `reference/external/` doc → the architecture doc of the integration.

## Don't

- Don't load whole layers "for context".
- Don't treat an **old version** page or a `draft`/`parked-draft`/`deprecated`/`redirect` doc as current spec, nor a `proposed`/`rejected`/`superseded` ADR.
  A draft shows what is being considered, not what to build ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).
- Don't infer requirements from code alone, because code may lag behind a `specified` or `changed` doc or section.
