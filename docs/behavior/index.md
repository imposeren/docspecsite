---
title: Behavior
summary: Plain-language overview of docspecsite — a tool that checks a repo's docs against the docs-driven method and renders every version of every doc as a static site — and where its requirements, commands and settings are described.
layer: behavior
status: [changed, implemented]
components: [docs-system]
tags: [overview]
related:
  - architecture/index.md
  - guides/using-docspecsite.md
---

# Behavior

docspecsite is the tool behind the [docs-driven template](https://github.com/imposeren/docs-driven-template): projects keep their spec as Markdown docs with front matter in `docs/`, and docspecsite keeps those docs consistent and readable.

- It **checks** the docs on every commit: front matter, links, indexes and file names.
- It **renders** a static site in which every doc has its own history: every commit that changed a doc is a version with its own page, a diff and a loud warning when it is not the latest.
  The history comes from the project's version control, git by default; a project without one gets a site with only the current version of each doc.
- It **answers questions** about the docs without rendering: which docs match given values, such as a status or a milestone, and which docs link to a given doc.
- It **generates a code reference** from a project's Python code and links docs and code both ways.

It implements the rules of the method's `docs/meta/` layer ([meta/](../meta/index.md)) as built-in definitions of layers and doc kinds.
A project adds or changes layers and doc kinds in the `[layers.<name>]` and `[doc_kinds.<name>]` tables of `docspecsite.toml`, which set a fixed list of rule options ([layers-and-doc-kinds.md](layers-and-doc-kinds.md)).
A project chooses which rules apply to which docs and with what values.
What each rule checks is built into docspecsite.
Other project settings, such as the repo's ADR prefix, are configuration too.

## Docs in this folder

> **Built.**

- [requirements.md](requirements.md) — The index of the numbered docs system requirements (`DSR-n`): every ID and the doc that holds it.
- [docs-format.md](docs-format.md) — What docspecsite takes as a doc: its files, its title, ADR file names, and the docs without a build status.
- [site.md](site.md) — The rendered site: version pages, pickers, old-version warnings, diffs, redirect pages, build parts, navigation, index pages and the machine listing, and the two renderers that draw it.
- [code-reference.md](code-reference.md) — The code reference generated from the code and its docstrings, and the links between docs and code.
- [distribution.md](distribution.md) — How projects run docspecsite: the `docs-check` prek hook and the Docker image, pinned to a release tag.
- [commands/](commands/index.md) — The `check`, `list`, `backlinks` and `build` commands: options, output and exit codes.
- [check-warnings.md](check-warnings.md) — The kinds of the check's warnings, what each one reports, their levels and limits, how a kind is turned off for some paths, and the threshold that makes a warning fail the check.
- [layers-and-doc-kinds.md](layers-and-doc-kinds.md) — How a project chooses which of docspecsite's rules apply to the docs of a folder or of a kind of doc, in `docspecsite.toml`.
- [configuration.md](configuration.md) — The `docspecsite.toml` settings file at the root of a checked repo.
- [web-api-reference.md](web-api-reference.md) — The HTTP API reference rendered from a committed web API schema.
- [versioning-backends.md](versioning-backends.md) — The choice of where versions come from: git, no version control, or another version control from a separate package; versions from tags only.
- [doc-symlinks.md](doc-symlinks.md) — Which symlinks (files that only point to another file or directory) are allowed under `docs/`, and what the check and the site do with the others.
- [status-notes.md](status-notes.md) — Partly built docs: a list of statuses with status notes, checked, listed and shown on the site; and how a doc without a status is listed and shown.
- [limits.md](limits.md) — What docspecsite deliberately does not handle: text that is not UTF-8 beyond the listed cases, and a few other limits.
- [glossary.md](glossary.md) — docspecsite's terms in plain language.
