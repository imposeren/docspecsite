---
title: Usage by Agents
summary: Entry point for AI agents (and people using them) — the hard rules, how to read docs economically, how to turn specs into work, and Claude Code setup.
layer: agents
status: [implemented, changed]
components: [agents]
tags: [overview, agents, claude]
related:
  - meta/index.md
---

# Usage by Agents

The root `CLAUDE.md` is a short, always-loaded entry point; this layer holds the details.
Agents should read this page fully, then only the deeper docs their task needs.

## Hard rules

> **Changed, not built yet.** docspecsite `v0.4.0` and older reject a commit that deletes or renames a file under `docs/`; a project that pins one of them skips the docs check for such a commit ([meta/versioning.md](../meta/versioning.md#deleting-and-renaming)).

1. **Docs are the spec.**
   Read the relevant docs before changing code; change docs before (or together with) code.
   Never let code contradict an `implemented` doc.
2. **Delete or rename a doc only when the task says so.**
   When the task does not say whether a redirect doc stays in the doc's place, ask.
   The commit message and the links to the doc follow [meta/versioning.md](../meta/versioning.md#deleting-and-renaming).
3. **Specs, not tickets.**
   Write docs as the target state, in present tense; no "TODO", "fix", "will add" ([meta/lifecycle.md](../meta/lifecycle.md)).
4. **Keep `status` honest.**
   Code that makes a doc true → `implemented`; a doc edited to describe new behavior → `changed`, or, when only some sections change, those sections given status notes ([meta/lifecycle.md](../meta/lifecycle.md#partly-built-docs)).
   Scenario docs have no build status ([meta/lifecycle.md](../meta/lifecycle.md#layers-without-a-build-status)).
5. **Don't silently make technical decisions.**
   If a task requires a choice not covered by an existing ADR ([architecture decision record](../meta/glossary.md#adr)), write a `decision: proposed` ADR and ask; check [architecture/decisions/](../architecture/decisions/index.md) first.
6. **Run the docs checks** after editing docs (the command is in [architecture/docs-tooling.md](../architecture/docs-tooling.md)).
7. **Commit only when asked.**
   Every commit becomes a permanent doc version; commit subjects for docs describe the spec change.

## Children

- [reading-strategy.md](reading-strategy.md) — How to find and read only the docs you need.
- [working-from-specs.md](working-from-specs.md) — Preparing task briefs and turning `specified` docs into code; writing new specs and ADRs.
- [code-lookup.md](code-lookup.md) — Looking up code through the project's language server, and the default server per language.
- [claude-code-setup.md](claude-code-setup.md) — Setting up and using Claude Code in this repo: project files, skills, agents.
