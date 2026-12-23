---
title: Scenarios
summary: Overview of Given/When/Then scenarios that pin down docspecsite's exact behavior, written for new behavior; the behavior docs and the tests cover the rest.
layer: scenarios
components: []
tags: [overview, gherkin]
related:
  - behavior/index.md
---

# Scenarios

Scenarios describe specific situations in Gherkin (Given / When / Then), one actor per scenario, at the same paths as the matching [behavior](../behavior/index.md) docs.
They are written to be checkable and can later become automated acceptance tests.

> Scenarios are written for new behavior; for the rest, [behavior/commands/](../behavior/commands/index.md) and the tests pin it down.
> See [meta/layers.md](../meta/layers.md#scenarios) and [meta/templates/scenarios-doc.md](../meta/templates/scenarios-doc.md).

## Actors

Scenarios use these actor phrasings consistently:

- "a docs author" — a person or agent who writes or changes docs in a project and commits them.
- "a reader" — someone who reads a project's rendered site.

## Docs in this folder

- [versioning-backends.md](versioning-backends.md) — Choosing where versions come from, building without version control, deleted and renamed docs, versions from tags only and link patterns.
- [status-notes.md](status-notes.md) — Partly built docs: status lists and status notes in the check, `list` and on the site, and how a doc without a status is listed and shown.
- [requirements.md](requirements.md) — The index of the requirements' scenarios: a doc's title and docs without a build status in docs-format.md, file names and links to a directory in commands/check.md, and roles in docstrings in code-reference.md.
- [docs-format.md](docs-format.md) — The docs check's rules on a doc's title and the heading a page without one shows, and the docs without a build status.
- [code-reference.md](code-reference.md) — Exact cases for how the code reference links docs and code and shows docstrings, on the site and in the code check.
- [check-warnings.md](check-warnings.md) — The levels of the check's warnings and the fail-on threshold, `--fail-on` over the settings, and what the text warnings measure: line length, sentences per line, parentheses in parentheses, table cells and doc size.
- [doc-symlinks.md](doc-symlinks.md) — Symlinks (files that only point to another file or directory) under `docs/`: which are a check problem and left out of the site, which are allowed, and versions and previews.
- [commands/](commands/index.md) — Exact cases for the docspecsite commands — what they share, such as input they cannot use, with the cases of single commands in docs of their own.
