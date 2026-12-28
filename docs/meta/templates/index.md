---
title: Doc templates
summary: Copy-and-fill starting points for each kind of doc.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, templates]
related:
  - meta/authoring.md
---

# Doc templates

Copy a template to its target path, then replace every `<placeholder>`.
Template files are excluded from indexes and checks for placeholder values (their `status` is `implemented` because the *template* is in use, not because its content is true).

## Docs in this folder

- [Index doc template](index-doc.md) — An `index.md` overview of any directory.
- [Behavior doc template](behavior-doc.md) — A behavior-layer doc.
- [Scenarios doc template](scenarios-doc.md) — A scenarios-layer doc with Gherkin.
- [Architecture doc template](architecture-doc.md) — An architecture design doc.
- [ADR template](adr.md) — An architecture decision record ([ADR IDs](../structure.md#adr-ids)).
- [Guide template](guide-doc.md) — A step-by-step guide.
- [Redirect doc template](redirect-doc.md) — Replacing a moved or removed doc.
