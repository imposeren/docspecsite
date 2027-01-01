---
title: Usage by Agents
summary: Entry point for AI agents and the people using them — how agents work in this project.
layer: agents
status: implemented
components: [agents]
tags: [overview, agents, claude]
related:
  - meta/index.md
---

# Usage by Agents

The root `CLAUDE.md` is a short, always-loaded entry point, and this layer holds the details.
Agents should read this page fully, then only the deeper docs their task needs.

## Hard rules

1. **Docs are the spec.**
   Read the relevant docs before changing code, and change docs before (or together with) code.
   Never let code contradict an `implemented` doc.
2. **Delete or rename a doc only when the task says so.**
   When the task does not say whether a redirect doc stays in the doc's place, ask.
   The commit message and the links to the doc follow [meta/versioning.md](../meta/versioning.md#deleting-and-renaming).
3. **Specs, not tickets.**
   Write docs as the target state, in present tense, with no "TODO", "fix" or "will add" ([meta/lifecycle.md](../meta/lifecycle.md)).
   A `draft` or `parked-draft` doc may also hold what [meta/lifecycle.md](../meta/lifecycle.md#drafts) lists, such as open questions.
4. **Keep `status` honest.**
   When the code makes a doc true, the doc becomes `implemented`.
   A doc edited to describe new behavior becomes `changed`, or, when only some sections change, those sections get status notes ([meta/lifecycle.md](../meta/lifecycle.md#partly-built-docs)).
   Scenario docs and glossaries have no build status ([meta/lifecycle.md](../meta/lifecycle.md#docs-without-a-build-status)).
5. **Don't silently make technical decisions.**
   If a task requires a choice not covered by an existing ADR ([architecture decision record](../meta/glossary.md#adr)), write an ADR with `status: proposed` and ask.
   Check [architecture/decisions/](../architecture/decisions/index.md) first.
6. **Run the docs checks** after editing docs: `docker compose run --rm docs-check` ([architecture/dev-environment.md](../architecture/dev-environment.md#services)).
7. **Commit only when asked.**
   Every commit becomes a permanent doc version, so commit subjects for docs describe the spec change.

## Docs in this folder

- [Reading strategy for agents](reading-strategy.md) — How to find and read only the docs you need.
- [Working from specs](working-from-specs.md) — Designing new work, building from specified docs, and writing specs and ADRs.
- [Looking up code](code-lookup.md) — Looking up code through the project's language server, and the default server per language.
- [Claude Code setup](claude-code-setup.md) — Setting up and using Claude Code in this repo: project files, skills and agents.
