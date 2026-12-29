---
title: Docs system requirements — index
summary: The index of docspecsite's numbered requirements (DSR-n) — every ID, the doc that holds it, and the rule for numbering new ones.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
components: [docs-system]
tags: [requirements]
related:
  - scenarios/requirements.md
  - behavior/docs-format.md
  - behavior/site.md
  - behavior/code-reference.md
  - behavior/commands/check.md
  - behavior/commands/list.md
  - behavior/commands/backlinks.md
  - behavior/distribution.md
  - behavior/configuration.md
  - behavior/versioning-backends.md
  - behavior/web-api-reference.md
  - behavior/doc-symlinks.md
  - behavior/layers-and-doc-kinds.md
  - behavior/status-notes.md
  - behavior/check-warnings.md
  - architecture/docs-tooling.md
---

# Docs system requirements — index

docspecsite's requirements are the **contract** it fulfils for the docs of a repo that follows the docs-driven method: *what* the tool does; how it does it is in [architecture/docs-tooling.md](../architecture/docs-tooling.md).
Each requirement lives in the behavior doc whose subject it is, in that doc's `## Requirements` section; this page lists every one of them and where it is.

Each requirement has an id (`DSR-n`, see [DSR-n](../meta/glossary.md#dsr-n)) so that architecture docs and ADRs ([architecture decision records](../meta/glossary.md#adr)) can refer to it.
Ids are never renumbered or reused: a new requirement gets the next free number, even if it belongs in an earlier section, and is also listed here.
A new DSR-n is listed under the section whose subject it matches, or under Other subjects when it matches none.

## Source

- **DSR-1**, **DSR-2**, **DSR-3** Docs are Markdown files with front matter, readable without the tooling, converted by an established library: [docs-format.md](docs-format.md#requirements).

## Versioning

- **DSR-4**, **DSR-5**, **DSR-6** Versions come from the version control, history is per doc, and a doc may be deleted or renamed: [versioning-backends.md](versioning-backends.md#versions-of-a-doc).

## Rendering

- **DSR-7** to **DSR-12**, **DSR-35** Version pages, the version picker, the old-version warning, diffs, links in old versions, redirect pages, and building in parts: [site.md](site.md#rendering).
- **DSR-13**, **DSR-34** `code:` links, `Docs:` lines and Sphinx roles in docstrings: [code-reference.md](code-reference.md#requirements).

## Navigation and indexes

- **DSR-14**, **DSR-15**, **DSR-16**, **DSR-29** Page navigation, the index pages and the status board, the machine listing, and the site being for humans: [site.md](site.md#navigation-and-indexes).
- **DSR-17**, **DSR-28** The `list` and `backlinks` query commands: [list.md](commands/list.md#requirements), [backlinks.md](commands/backlinks.md#requirements).
- **DSR-30** The web API schema lookup a project provides: [web-api-reference.md](web-api-reference.md#looking-up-the-schema).
- **DSR-31** The code lookup a project provides: [code-reference.md](code-reference.md#requirements).

## Generated reference layer

- **DSR-18**, **DSR-19** The code reference, for the latest code only, with backlinks to the docs that describe the code: [code-reference.md](code-reference.md#requirements).
- **DSR-26**, **DSR-27** The HTTP API reference and the check that its schema is up to date: [web-api-reference.md](web-api-reference.md#requirements).

## Checks

> **Changed, not built yet.** DSR-55 and DSR-59 are reworded for the title and the text of files outside `docs/`: [check.md](commands/check.md#files-outside-docs).

- **DSR-20**, **DSR-51**, **DSR-36** What the check validates, hints under problems, and the code check: [check.md](commands/check.md#requirements).
- **DSR-57** Links to files of sibling repos: [check.md](commands/check.md#requirements).
- **DSR-59** The links, the title and the text warnings of the Markdown files outside `docs/` that a project lists: [check.md](commands/check.md#requirements).
- **DSR-52**, **DSR-33** A doc's title, and how ADR files are named: [docs-format.md](docs-format.md#requirements).
- **DSR-53** Docs that are not build-tracked: their build status, milestone, priority, status notes and milestone notes ignored, a warning for `implemented`, and the docs that a doc with `related_owners` must name in `related`: [docs-format.md](docs-format.md#docs-without-a-build-status).
- **DSR-54**, **DSR-55** The kinds and levels of the check's warnings, the threshold that fails the check, and the warnings on the text of the docs and of the listed outside files, and on the length of a doc's summary: [check-warnings.md](check-warnings.md#requirements).
- **DSR-21** The `docs-check` prek hook: [distribution.md](distribution.md#requirements).

## Settings

- **DSR-32** Project settings in `docspecsite.toml`: [configuration.md](configuration.md#requirements).

## Layers and doc kinds

- **DSR-56** Layers and doc kinds a project defines in `docspecsite.toml`, the rule options they set, how the rules of one doc are worked out, and the built-in definitions: [layers-and-doc-kinds.md](layers-and-doc-kinds.md#requirements).

## Running

> **Changed, not built yet.** DSR-24 is reworded: [site.md](site.md#building).
> **Milestone:** `later`, `should`

- **DSR-22**, **DSR-23** The Docker image, what the host needs, and dependencies chosen for a reason: [distribution.md](distribution.md#requirements).
- **DSR-24**, **DSR-25** Pages that are never stale, and static output: [site.md](site.md#building).

## Other subjects

- **DSR-37** Retired and not reused: docspecsite works only on a repo's top level ([commands/](commands/index.md#running-a-command)).
- **DSR-38**, **DSR-40** to **DSR-42** Where versions come from, versions from tags only and link patterns: [versioning-backends.md](versioning-backends.md).
- **DSR-43** Retired and not reused: a versioning backend offers no checks of its own ([versioning-backends.md](versioning-backends.md#rules-and-limits)).
- **DSR-39** Symlinks under `docs/`: [doc-symlinks.md](doc-symlinks.md#requirements).
- **DSR-44** to **DSR-50**, **DSR-58** Partly built docs, and sections due in another milestone than their doc: [status-notes.md](status-notes.md#requirements).
