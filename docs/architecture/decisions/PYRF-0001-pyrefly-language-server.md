---
title: "PYRF-0001: Pyrefly language server for agents"
summary: Agents in Python projects look up code through Pyrefly's language server, so they see the same type errors as the project's type check.
layer: architecture
status: implemented
milestone: foundation
priority: should
date: 2026-11-19
components: [agents]
tags: [adr, agents, python, language-server]
related:
  - agents/code-lookup.md
---

# PYRF-0001: Pyrefly language server for agents

Agents look up Python code through Pyrefly's own language server, at the project's pinned Pyrefly version, so the type errors they see while editing are the ones the project's type check reports.

## Context

Agents look up code through a language server that a Claude Code plugin starts ([agents/code-lookup.md](../../agents/code-lookup.md)).
The template's default for Python is Anthropic's `pyright-lsp`.
A project that type-checks with Pyrefly would then see Pyright's type errors while editing and Pyrefly's in its checks, and the two disagree in places.

## Options considered

1. **Anthropic's `pyright-lsp`** (the default): mature, but a second type checker whose errors differ from the project's.
2. **A community Pyrefly plugin**: the existing ones are small single-author projects with little use.
3. **`pyrefly-lsp` from [imposeren/claude-pyrefly-lsp](https://github.com/imposeren/claude-pyrefly-lsp)**: built like Anthropic's language-server plugins.
   It only names the server (`pyrefly lsp`), and Pyrefly comes from the `PATH`.
   It is also a small project with little use, kept by one maintainer, who maintains the template too.

## Decision

Option 3: agents use the `pyrefly-lsp` plugin, enabled in the project's `.claude/settings.json`, with the Pyrefly version the project pins.
It is preferred to the community plugins because the template's maintainer also maintains it, so a fix that the template needs does not wait for a third party.

## Consequences

- The type errors that agents see after an edit are those of the project's own type check.
- Contributors who work with agents need the pinned Pyrefly on their `PATH`.
  The setup is in [the setup guide](../../guides/contributor-setup.md#steps) and in [the plugin's README](https://github.com/imposeren/claude-pyrefly-lsp).
- This ADR comes with the template's Pyrefly option: only projects that chose Pyrefly as their Python language server hold it.
