---
title: Architecture
summary: Technical overview of docspecsite — its solution strategy, how the tool is built and shipped, its development environment, quality gate and releases, and the recorded decisions.
layer: architecture
status: [changed, implemented]
components: []
tags: [overview, architecture]
related:
  - behavior/index.md
  - architecture/decisions/index.md
---

# Architecture

docspecsite is one Python package that reads a repo's `docs/` and its history through a versioning backend (git by default); it ships to other repos as a Docker image and a prek hook, both taken from this repo at a release tag.

## Solution strategy

> **Built.**

- **Documentation first.**
  Docs are the spec; code follows ([meta/](../meta/index.md)).
  docspecsite's own docs follow the same method as the projects it checks.
- **The method's rules are not configuration.**
  docspecsite implements the rules of the template's `docs/meta/`; only project settings (ADR prefix, source URL, code location) are configurable ([behavior/configuration.md](../behavior/configuration.md)).
- **Established libraries, each for a reason.**
  Reach for an established library before writing docspecsite's own code; every runtime dependency is listed with its reason in [docs-tooling.md](docs-tooling.md#dependencies), and a new one needs an ADR ([DSR-23](../behavior/distribution.md#requirements)).
  Development-only tools are exempt: the main ones (the test runner, the linter, the type checker) are named there, and a helper such as a pytest plugin needs neither a listing nor an ADR.
- **Static output.**
  The site is plain files that need no server-side code ([DSR-25](../behavior/site.md#building)).
- **No registry.**
  Other repos build the image and install the hook straight from this repo's git tags ([distribution.md](distribution.md#how-other-repos-use-docspecsite)).

## Docs in this folder

- [docs-tooling.md](docs-tooling.md) — How docspecsite works: repository layout, dependencies, modules, configuration and error reporting, with links to the docs of each part.
- [history.md](history.md) — History model: the versions of each doc from the backend, version-aware links, the working copy, and what a doc and a symlink under `docs/` are.
- [statuses.md](statuses.md) — Statuses, status notes and ADR IDs: one parsed status for every reader, section notes and the checks on them.
- [site/](site/index.md) — How the site is built: the build front, the renderer seam, output layout, page anatomy and caches, and the `sphinx` and temporary `internal` renderers.
- [code-reference.md](code-reference.md) — Code reference: reading the code at the built revision, links between docs and code, roles in docstrings, and the code check.
- [distribution.md](distribution.md) — Distribution: the Docker image, the prek hook and how other repos pin docspecsite.
- [check-warnings.md](check-warnings.md) — How the check's warnings are built: the registry of warning kinds, the `[check]` settings, the one step that resolves levels and fail-on, and the text checks on the parsed Markdown.
- [versioning-backends.md](versioning-backends.md) — Pluggable versioning backends: the history-level contract, finding a backend, the git and none backends.
- [components.md](components.md) — The list of components (front-matter values and path segments).
- [dev-environment.md](dev-environment.md) — docker compose as the entry point for working on docspecsite; the dev and runtime images.
- [quality-gate.md](quality-gate.md) — Review before commit and the prek hooks; tests before releases.
- [ruff-rules.md](ruff-rules.md) — The Ruff rules every Python file is checked against, from the template's Ruff base, and what the project may change in its own `pyproject.toml`.
- [versioning.md](versioning.md) — Release tags, what counts as an incompatible change, and how to release.
- [decisions/](decisions/index.md) — Architecture decision records ([ADRs](../meta/glossary.md#adr)), the template's and docspecsite's own.
- [glossary.md](glossary.md) — Technical terms and tools.
