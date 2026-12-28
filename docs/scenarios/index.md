---
title: Scenarios
summary: Overview of the Given/When/Then scenarios that pin down docspecsite's exact behavior, written for new behavior only.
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

- [Where versions come from — scenarios](versioning-backends.md) — Exact cases for choosing where versions come from.
- [Partly built docs — scenarios](status-notes.md) — Exact cases for how docspecsite checks, lists and shows docs by their statuses.
- [Docs system requirements — scenarios index](requirements.md) — The index of the requirements' scenarios: which scenarios doc holds the cases of each requirement.
- [Docs format — scenarios](docs-format.md) — Exact cases for the format of a doc and for the rules its place in `docs/` brings.
- [Code reference — scenarios](code-reference.md) — Exact cases for how the code reference links docs and code and shows docstrings.
- [Check warnings and their levels — scenarios](check-warnings.md) — Exact cases for the levels of the check's warnings and for what each kind measures.
- [Symlinked docs — scenarios](doc-symlinks.md) — Exact cases for symlinks under `docs/`.
- [Commands](commands/index.md) — Exact cases for the docspecsite commands, with the cases of single commands in docs of their own.
