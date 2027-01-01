---
title: Components
summary: The list of docspecsite's components — the allowed values of the `components` front-matter field and the path segments used across layers.
layer: architecture
status: [implemented, changed]
components: []
tags: [overview, components]
related:
  - meta/vocabulary.md
  - architecture/index.md
---

# Components

This doc lists the parts of docspecsite, which are used in docs' `components` field and as [mirrored path](../meta/structure.md#mirrored-paths) segments in every layer.
How components work in general, and the components every project has (`docs-system`, `agents`): [meta/vocabulary.md](../meta/vocabulary.md).
Add a component here in the same change that first uses it.
`docspecsite.toml` maps the package's modules to these components for the code reference ([behavior/configuration.md](../behavior/configuration.md)).

## Product

> **Changed, not built yet.** There are no versioning backends yet: the build reads history from git directly.
> **Milestone:** `later`, `should`

| Component | Meaning |
| -- | -- |
| `cli` | The `docspecsite` command line, its settings file (`docspecsite.toml`) and how it reports errors. |
| `checks` | `docspecsite check`: front matter, ADR file names, links, indexes, names, and the optional checks. |
| `queries` | `docspecsite list` and `docspecsite backlinks`: answers about the docs without rendering. |
| `site` | `docspecsite build`: the build and what it renders, listed below the table. |
| `versioning` | Versioning backends: choosing one, the `git` and `none` backends, and the contract other backends implement. |
| `code-reference` | Loading a project's Python code, its reference pages, and links between docs and code. |
| `distribution` | How other repos get docspecsite: the Docker image, the prek hook and release tags. |

The `site` component covers:

- the build front and its site renderers (`sphinx`, and the temporary `internal` one);
- per-doc history from the versioning backend;
- rendered pages, diffs and index pages;
- search, the machine listing and the build cache.

## Project infrastructure

| Component | Meaning |
| -- | -- |
| `quality-gate` | Review, commit hooks and checks on docspecsite's own changes. |
| `dev-environment` | Setting up and running docspecsite from its source. |
| `deploy` | Releasing docspecsite: release tags. It runs nowhere itself; other repos build it from a tag. |
