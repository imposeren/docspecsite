---
title: Documentation method
summary: Overview of the documentation system and the rules every doc follows.
layer: meta
status: implemented
components: [docs-system]
tags: [overview, meta, rules]
related:
  - architecture/docs-tooling.md
  - agents/reading-strategy.md
---

# Documentation method

This project is **documentation-driven**.
The agreed docs are a finished, current specification of the system.
They double as the project's task list: anything an agreed doc describes that the code does not yet do is work to be done.
Nothing is built from a [draft](lifecycle.md#drafts).

This meta layer defines *how* docs are written, organized, linked and versioned.
The rules hold for any docs tooling.
Where a rule has a setting or a command, the docs name the one of `docspecsite`, the tool this project uses ([BASE-0001](../architecture/decisions/BASE-0001-docs-checked-and-rendered-by-docspecsite.md)).
What any docs tooling must provide is specified in [docspecsite's docs](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/index.md), the tool that checks and renders these docs.
This project's tooling choices live in [architecture/docs-tooling.md](../architecture/docs-tooling.md).

## The rules in one screen

1. **Markdown only**, each file starting with YAML front matter → [front-matter.md](front-matter.md).
2. **Layers** are parallel views of the same system, and **depth** is how detailed a doc is → [layers.md](layers.md), [structure.md](structure.md).
3. **Every directory has an `index.md`** that summarizes what is below it.
4. **Same part of the system ⇒ same relative path** in every layer that covers it → [structure.md](structure.md#mirrored-paths).
5. **Link down and across** (up is implied by the path), and links must work in raw Markdown → [linking.md](linking.md).
6. **A commit is a version** (in the project's version control, usually Git).
   Edit freely, commit deliberately → [versioning.md](versioning.md).
7. **A doc may be deleted or renamed**, with the reason in the commit message, or kept as a redirect doc → [versioning.md](versioning.md#deleting-and-renaming).
8. **Docs describe the target state**, not changes or bugs, and the `status` field tracks how far the code has caught up → [lifecycle.md](lifecycle.md).
9. **Brief first.**
   A reader (human or agent) should be able to stop after the document brief, the first paragraph → [authoring.md](authoring.md).

## Docs in this folder

- [Documentation layers](layers.md) — What each layer is for and what does *not* belong in it.
- [Architecture docs](architecture-docs.md) — The headings an architecture doc picks from, and how it links the rules it enforces.
- [Directory structure and depth](structure.md) — How docs are arranged in directories, from a layer's overview down to its details.
- [Front matter](front-matter.md) — Required and optional fields and their meaning.
- [Linking and cross-references](linking.md) — How docs link to each other and to code.
- [Versioning, redirects and history](versioning.md) — How versions of the docs and upgrades between releases of the system are handled.
- [Doc lifecycle and docs as a task list](lifecycle.md) — `status` values and how docs act as a task list.
- [Writing docs](authoring.md) — Writing style per layer and the doc [templates](templates/index.md).
- [Doc templates](templates/index.md) — Copy-and-fill starting points for each kind of doc.
- [Vocabulary — components and tags](vocabulary.md) — How `components` and `tags` work, and the ones every project shares.
- [Glossary — documentation terms](glossary.md) — Documentation terms and abbreviations, and where the product and technical glossaries are.

## Forking only this layer

If you copy this layer into another project, keep or edit the rules above, replace [vocabulary.md](vocabulary.md), and record your tooling choice in your own architecture layer.
The requirements for the tooling are part of [docspecsite's docs](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/index.md), so check them against your own constraints.
