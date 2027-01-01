---
title: Architecture
summary: Technical overview of docspecsite — its solution strategy and the entry point to its technical design.
layer: architecture
status: implemented
components: []
tags: [overview, architecture]
related:
  - behavior/index.md
  - architecture/decisions/index.md
---

# Architecture

docspecsite is one Python package that reads a repo's `docs/` and its history through a versioning backend (git by default); it ships to other repos as a Docker image and a prek hook, both taken from this repo at a release tag.

## Solution strategy

- **Documentation first.**
  Docs are the spec, and code follows them ([meta/](../meta/index.md)).
  docspecsite's own docs follow the same method as the projects it checks.
- **The method's rules ship as built-in definitions.**
  A project adds or changes layers and doc kinds in the `[layers.<name>]` and `[doc_kinds.<name>]` tables of `docspecsite.toml`, which set a fixed list of rule options.
  A project chooses which rules apply to which docs and with what values.
  What each rule checks is built into docspecsite ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md), [DSS-0012](decisions/DSS-0012-layers-and-doc-kinds-as-tables.md)).
  The other settings (ADR prefix, source URL, code location) are in [behavior/configuration.md](../behavior/configuration.md).
- **Established libraries, each for a reason.**
  Reach for an established library before writing docspecsite's own code; every runtime dependency is listed with its reason in [docs-tooling.md](docs-tooling.md#dependencies), and a new one needs an ADR ([DSR-23](../behavior/distribution.md#requirements)).
  Development-only tools are exempt: the main ones (the test runner, the linter, the type checker) are named there, and a helper such as a pytest plugin needs neither a listing nor an ADR.
- **Static output.**
  The site is plain files that need no server-side code ([DSR-25](../behavior/site.md#building)).
- **No registry.**
  Other repos build the image and install the hook straight from this repo's git tags ([distribution.md](distribution.md#how-other-repos-use-docspecsite)).

## Docs in this folder

- [How docspecsite works](docs-tooling.md) — Overview of how docspecsite is built, with links to the docs of each part.
- [History model](history.md) — How docspecsite models the docs and their versions from a backend's history.
- [Statuses, status notes and ADR IDs](statuses.md) — How docspecsite reads, checks and uses the statuses of docs and the IDs of ADRs.
- [Site build](site/index.md) — How the site is built: the build front, the renderer seam and the site renderers.
- [Code reference](code-reference.md) — How the code reference is built from a project's code, and how docs and code link to each other.
- [Distribution — the Docker image and the prek hook](distribution.md) — How other repos get and pin docspecsite.
- [Check warnings and their levels — design](check-warnings.md) — How the check reads the text of the files it checks, and turns what it finds into warnings and a result.
- [Versioning backends](versioning-backends.md) — How docspecsite reads versions through a pluggable backend.
- [Components](components.md) — The list of components (front-matter values and path segments).
- [Development environment](dev-environment.md) — How work on docspecsite runs on a developer's machine, with Docker Compose as the entry point.
- [Quality gate](quality-gate.md) — How changes to docspecsite are checked on their way in.
- [Ruff rules](ruff-rules.md) — The Ruff rules every Python file is checked against, and how the project adapts them.
- [Versioning and releases](versioning.md) — How docspecsite's releases are versioned and made.
- [Architecture decision records](decisions/index.md) — Architecture decision records ([ADRs](../meta/glossary.md#adr)), the template's and docspecsite's own.
- [Review checklist](review-checklist.md) — draft: kinds of change that need a step no tool can detect, with what each requires.
- [Glossary — technical terms and tools](glossary.md) — Technical terms and tools.
