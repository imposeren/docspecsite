---
title: Roadmap
summary: docspecsite's milestones in order, each with its goal; docs refer to them in their `milestone` field.
layer: root
status: implemented
components: []
tags: [overview, roadmap]
related:
  - meta/lifecycle.md
  - architecture/versioning.md
---

# Roadmap

Milestones in the order they are reached.
A milestone is a target state, not a list of tasks: it is reached when every doc with that `milestone` and `priority: must` has the single status `implemented` ([meta/lifecycle.md](meta/lifecycle.md#using-status-as-a-task-list)).
Milestone ids (the values used in the `milestone` field) never change once used.

| Id | Goal |
| -- | -- |
| `foundation` | **Reached.** The project's machinery works: its own docs follow the template's method, the quality gate and the development environment are in place. The template's own decisions belong to this milestone. |
| `first-release` | **Reached with v0.1.0.** docspecsite checks, lists and renders a project's docs, and other repos use it, as the list below the table says. |
| `hardening` | The check and the build handle the edge cases found by the deep review of November 2026, and dependency locks take only releases at least 14 days old, as the list below the table says. |
| `web-api-reference` | The HTTP API reference: a project's committed web API schema rendered with per-version pages, and `web-api:` links resolved ([behavior/web-api-reference.md](behavior/web-api-reference.md)). |
| `later` | Wanted or maybe wanted, for after the HTTP API reference and not prioritized yet, as the list below the table says. |

The `first-release` row in detail:

- docspecsite checks, lists and renders a project's docs with per-doc history and a generated code reference.
- It reads its settings from `docspecsite.toml` and accepts prefixed ADR IDs.
- Other repos use it through its prek hook and its Docker image built from a release tag.

The `hardening` row in detail: the check and the build handle these edge cases found by the deep review of November 2026:

- docs, directories and other files that are symlinks ([behavior/doc-symlinks.md](behavior/doc-symlinks.md));
- file names with `?` ([behavior/commands/check.md](behavior/commands/check.md#what-the-check-reports));
- links whose target is not found;
- previews of the working tree on a feature branch ([behavior/commands/build.md](behavior/commands/build.md)).

Dependency locks take only releases at least 14 days old ([DSS-0008](architecture/decisions/DSS-0008-dependency-cooldown.md)).

The `later` row in detail:

- where versions come from, including versions from tags only ([behavior/versioning-backends.md](behavior/versioning-backends.md)).

What `later` means, and when an item leaves it, is in [meta/lifecycle.md](meta/lifecycle.md#the-later-milestone).
