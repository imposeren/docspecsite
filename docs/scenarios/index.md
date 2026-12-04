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

## Children

- [versioning-backends.md](versioning-backends.md) — Choosing where versions come from, building without version control, versions from tags only, link patterns and versioning backend checks.
- [status-notes.md](status-notes.md) — Partly built docs: status lists and status notes in the check, `list` and on the site, and how a doc without a status is listed and shown.
- [requirements.md](requirements.md) — The index of the requirements' scenarios: a doc's title and docs without a build status in docs-format.md, file names and links to a directory in commands/check.md, and roles in docstrings in code-reference.md.
- [docs-format.md](docs-format.md) — The docs check's rules on a doc's title, and the heading a page without one shows; scenario docs, whose build status is ignored, and the docs they name in `related`.
- [code-reference.md](code-reference.md) — How a Sphinx role in a docstring finds its target (by the end of a dotted path, the kinds after "or else", modules, a class's `__init__`, inherited members, several matches) and how it reads; the inherited members a class's entry lists and the `inherited-members` setting; names in signatures, `code:` links in docs and in docstrings, docstrings as Markdown with their Google-style sections, `Docs:` lines and "described in" lists; on the site and in the code check.
- [check-warnings.md](check-warnings.md) — The levels of the check's warnings and the fail-on threshold, `--fail-on` over the settings, and what the text warnings measure: line length, sentences per line, parentheses in parentheses, table cells and doc size.
- [doc-symlinks.md](doc-symlinks.md) — Symlinks (files that only point to another file or directory) under `docs/`, judged by what they lead to: the check problem and its hints, how listings and the site leave symlinked docs out, and symlinked images on the site.
- [commands/](commands/index.md) — The revision a build shows by default, source links of a preview and of a symlinked code directory, body links whose target is found or not found, unknown components in `code-components`, input that docspecsite cannot use, the backlinks of a doc template, output into a pipe that closes early, the characters that file names may not contain, the anchors of links to a directory, warnings in the check with `check --strict`, choosing the renderer that draws the site, and docs at the address of a generated page.
