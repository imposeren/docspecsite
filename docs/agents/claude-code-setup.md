---
title: Claude Code setup
summary: How Claude Code is set up and used in this repo — the project files it loads, its skills and its agents.
layer: agents
status: implemented
components: [agents]
tags: [agents, claude, setup]
related:
  - agents/working-from-specs.md
  - agents/code-lookup.md
---

# Claude Code setup

## Setup

1. Install [Claude Code](https://claude.com/claude-code) and start it in the repo root.
   It loads `CLAUDE.md`, which points to this layer.
2. Set up your machine as [the contributor guide](../guides/contributor-setup.md) says.
3. Install the language server the project enables as a Claude Code plugin, so agents can look up code ([code-lookup.md](code-lookup.md)).

## Daily use

- Hand Claude a doc as the task: "implement docs/behavior/<area>/<capability>.md".
  For work that touches two or more docs in one layer, or sections of a partly built doc, the `task-collector` agent first writes a task brief ([working-from-specs.md](working-from-specs.md#preparing-a-task-brief)).
- Run `/new-doc` to scaffold a new doc at the right path with correct front matter.
- Use the specialized agents below for spec, design and task-brief work, so each runs with a focused context and limited edit rights.

## Project Claude files

- `CLAUDE.md` is the always-loaded entry point: project, hard rules, commands, pointers.
- `.claude/skills/new-doc/SKILL.md` holds the `/new-doc` skill.
- `.claude/agents/spec-writer.md` defines the subagent for the spec in every layer: behavior, scenarios, UI and architecture docs, `proposed` ADRs (architecture decision records) and external platform facts.
  It doesn't touch code.
- `.claude/agents/task-collector.md` defines the subagent for the task brief that starts a plan: the docs and sections to build, acceptance criteria, ADRs, open questions, proposed defaults and a reading list.
  It reads only the docs.
- `.claude/design-rules/where.md` holds the where-to-look note of the `design-review` skill, only in a project that chose it (the Copier answer `has_design_review_note`).
  The project's own lines go under its heading "This project".
- `.claude/settings.json` holds the shared settings, which enable the language server plugins, only in a project that has one ([code-lookup.md](code-lookup.md#which-server)).
- `.claude/settings.local.json` holds personal settings (gitignored).

The `spec-writer` agent's model and effort come from the project's Copier answers `spec_writer_model` and `spec_writer_effort` (empty: the session's).

Guides are written by whoever builds the thing they describe ([working-from-specs.md](working-from-specs.md)), not by a dedicated agent.
