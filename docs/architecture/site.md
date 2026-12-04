---
title: How the site is built — the build front and its site renderers (split)
summary: Split into the site/ directory (the build front, the renderer seam, the `sphinx` renderer, its archive pages and cache, and the `internal` renderer) and code-reference.md (the `sphinx` renderer's code reference).
layer: architecture
status: redirect
components: []
tags: []
related: []
redirect_kind: split
redirect_to:
  - architecture/site/index.md
  - architecture/code-reference.md
reason: The doc grew too large for one page, so the site's design became a directory with one doc per renderer, and the code reference got one doc for both renderers, mirroring behavior/code-reference.md.
---

# How the site is built — the build front and its site renderers (split)

Split — the build front, the renderer seam and what both renderers share are in [site/index.md](site/index.md), with [site/sphinx.md](site/sphinx.md) (the `sphinx` renderer), [site/archive-pages.md](site/archive-pages.md) (its version and diff pages and its cache) and [site/internal.md](site/internal.md) (the `internal` renderer); the `sphinx` renderer's code reference is in [code-reference.md](code-reference.md).
The doc grew too large for one page.
