---
title: Reference
summary: Entry point for precise lookup information about docspecsite — the code reference generated from its Python package.
layer: reference
status: implemented
components: [code-reference]
tags: [overview, reference, generated]
related:
  - architecture/docs-tooling.md
  - meta/linking.md
---

# Reference

Precise lookup information.
docspecsite has one part here, **generated** during the docs build and never edited by hand.
It has no web API and depends on no external platform's API, so the template's `web-api/` and `external/` parts are left out.

## Docs in this folder

- [code/](code/index.md) — generated from docstrings and signatures; for developers and agents working inside the code.

How hand-written docs link here: `code:` links, see [meta/linking.md](../meta/linking.md#code-links).
