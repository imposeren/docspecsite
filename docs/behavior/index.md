---
title: Behavior
summary: Plain-language overview of docspecsite, a tool that checks a repo's docs and renders every version of every doc as a static site, and where its behavior is described.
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

- [Docs system requirements — index](requirements.md) — The index of the numbered docs system requirements (`DSR-n`).
- [Docs format](docs-format.md) — What docspecsite takes as a doc, and the format a doc follows.
- [The docs site](site.md) — The static site docspecsite builds for people, with every version of every doc.
- [Code reference](code-reference.md) — The code reference generated from the code and its docstrings, and the links between docs and code.
- [How projects run docspecsite](distribution.md) — How projects run the docs check and build their site, pinned to a release.
- [Commands](commands/index.md) — The docspecsite commands, what they share, and a doc for each one.
- [Check warnings and their levels](check-warnings.md) — The warnings of the check, and how they decide whether the check fails.
- [Layers and doc kinds](layers-and-doc-kinds.md) — How a project chooses which of docspecsite's rules apply to the docs of a folder or of a kind of doc.
- [Configuration — docspecsite.toml](configuration.md) — The `docspecsite.toml` settings file at the root of a checked repo.
- [HTTP API reference](web-api-reference.md) — The HTTP API reference rendered from a committed web API schema.
- [Where versions come from](versioning-backends.md) — Where docspecsite reads the versions of a project's docs from.
- [Symlinked docs](doc-symlinks.md) — Which symlinks (files that only point to another file or directory) are allowed under `docs/`, and what docspecsite does with the others.
- [Partly built docs](status-notes.md) — How a doc says that its sections differ in build status, and how docspecsite treats such a doc.
- [Limits](limits.md) — What docspecsite deliberately does not handle.
- [Glossary — docspecsite terms](glossary.md) — docspecsite's terms in plain language.
