---
title: "PYCHK-0001: Prebuilt Python checks: a template-owned Ruff base, the rest rendered once"
summary: A Python project gets its checks from the template as prebuilt files — a template-owned Ruff base, and the other checks rendered once into files the project owns.
layer: architecture
status: implemented
milestone: foundation
priority: should
date: 2026-11-28
components: [quality-gate]
tags: [adr, quality, python, ruff, pyrefly, uv]
related:
  - architecture/quality-gate.md
---

# PYCHK-0001: Prebuilt Python checks: a template-owned Ruff base, the rest rendered once

A Python project created from the template starts with working checks instead of an empty toolchain, each of which it may leave out: Ruff (a linter and formatter), Pyrefly (a type checker) in strict mode, and a dependency cooldown for `uv` (the package manager that locks the project's dependencies).

## Context

A fresh project should have a good lint and check setup on its first day, run by the commit hooks ([quality-gate.md](../quality-gate.md)).
The Ruff part is large (more than twenty rule sets, their settings and a table describing them) and the same in every project.
The Pyrefly and `uv` parts are a few lines each, with lists and values that differ per project.
A commit in a project must not depend on the template repo being reachable, and a project must be able to change any rule or value without editing a file the template owns.

## Options considered

1. **A starter only**: everything rendered once into project-owned files.
   Simple, but the large Ruff block and its description are copied into every project, where the copies drift, and later rule changes reach no existing project.
2. **A template-owned Ruff base plus a starter**: the Ruff rules live in a base file that the template owns and that the project's settings extend, through Ruff's own way of layering settings.
   Everything else is rendered once.
   Later rule changes reach projects with a template update, but later Pyrefly, `uv` and hook changes do not.
3. **Option 2 plus a Pyrefly base and hooks published from the template repo**: also carries hook and pin changes.
   But every commit then depends on the template repo, it rewraps hooks that the tools' own repos already publish, it adds a second pin next to the tool versions, and it does not suit projects that run their hooks on the host.
   A Pyrefly base would share one line, and Pyrefly replaces lists from a base wholesale, so project paths could not build on it.

## Decision

Option 2: the template offers the checks as files, with a template-owned Ruff base that the project extends, and everything else rendered once into project-owned files.
Later changes to the large Ruff part, the same in every project, then reach the projects, and a commit does not depend on the template repo.
Option 3 stays possible later, on top of it.

- **Ruff**: one fast tool for both linting and formatting, with a large rule catalog and settings that extend a shared base natively.
- **Pyrefly in strict mode**: type errors are caught on commit, and strict mode also reports missing annotations, so the type checking does not erode as the code grows.
- **A `uv` dependency cooldown**: the lock takes no dependency release younger than 14 days, so a broken or compromised release is usually found and withdrawn before it reaches the project.
  A `uv` version floor makes sure the setting is understood.

In a fresh project this ADR also records that the project uses these tools.
It compares ways to deliver the checks, not the tools themselves.

## Consequences

- Ruff rule changes reach existing projects with a template update, as a clean merge, since projects never edit the base.
- Leaving a part costs one template update plus copying the settings the project keeps into its own files.
- Downsides:
  - The Ruff version floor in the base cannot be overridden by a project: after an update raises it, Ruff stops until the project raises its Ruff pins.
  - Later Pyrefly, `uv` and hook changes do not reach existing projects.
    They are carried over by hand from the template's release notes.
  - The Ruff base's file name and place are fixed.
  - The Pyrefly hook runs in an environment of its own that holds only the standard library, so it does not see the project's dependencies until the project switches the hook to its own Pyrefly.
- This ADR comes with the template's prebuilt Python checks: only projects that ticked at least one of them hold it.
