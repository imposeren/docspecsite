---
title: "DSS-0012: Layers and doc kinds are declarative tables with a fixed set of rule options"
summary: A project defines layers and doc kinds as tables in `docspecsite.toml` that choose values for rule options docspecsite implements, with the method's own layers shipped as built-in tables, in place of plugins or named presets.
layer: architecture
status: specified
decision: proposed
date: 2026-12-18
milestone: hardening
priority: should
components: [checks, docs-system]
tags: [adr, configuration, checks]
related:
  - behavior/layers-and-doc-kinds.md
  - behavior/configuration.md
  - architecture/docs-tooling.md
  - architecture/statuses.md
  - architecture/decisions/DSS-0005-entry-points-for-backends.md
  - architecture/decisions/DSS-0010-warning-levels-in-check.md
  - architecture/decisions/DSS-0011-pydantic-settings-for-settings.md
---

# DSS-0012: Layers and doc kinds are declarative tables with a fixed set of rule options

## Context

docspecsite hard-wires the method's layers: the layer list is an enum, the docs without a build status are a table in code and a file-name test, and every doc gets the same front-matter, title and code-link checks.
A project that wants one more layer, such as a folder of experiments with statuses of its own and no build status, fails the check on that layer's `layer` field, its statuses, its missing fields, its folders without an `index.md` and its links to code that was removed.
Hard-coding each new layer in docspecsite would repeat the problem with the next one.
The method says the same: its rules are the template's, and docspecsite used to treat them as no configuration ([architecture/index.md](../index.md#solution-strategy)).
The settings are now typed models ([DSS-0011](DSS-0011-pydantic-settings-for-settings.md)), so a table of rule options is one more model.

## Options considered

1. **Tables in `docspecsite.toml` that set a fixed set of rule options.** (chosen)
   A new layer needs no code, and nothing runs but docspecsite.
   All a project's rules sit in one place.
   A need that no rule option covers waits for a docspecsite release.
2. **Python plugins in the checked repo.**
   Any rule a project can write.
   The check would run the repo's code in the commit hook and in the docs container, so the check no longer runs only docspecsite's own code, and a plugin interface would have to stay stable across releases.
   Lost as too heavy for one new layer.
3. **Named presets on top of the tables.**
   Several projects could share a layer set by name.
   A second way to define layers, with its own versioning, pays only once projects share layer sets beyond the template's.
   Lost for now.

## Decision

Option 1: tables in `docspecsite.toml` that set a fixed list of rule options, with the method's layers as built-in tables.
A rule is chosen by what a table says and never by a layer's name.

## Consequences

- A project adds a layer or a doc kind with a few lines of TOML, and an existing project's results do not change.
- A need no option covers is a new option and a release of docspecsite, never code in the checked repo.
- Two kinds that give one doc different values with the same priority are a problem that `check` reports.
- A table chooses which rules apply to a doc, so `code_links`, `front_matter`, `index_entry` and `body_checks` remove those problems for the docs it matches.
  A problem still has no level, and no warning level turns a problem of a rule that applies into a pass ([DSS-0010](DSS-0010-warning-levels-in-check.md)).
- A field name in `required_fields` is not checked against a list, so a misspelled name shows at once as a missing field in every doc.
- A declared date field accepts what the calendar-date test of `FrontMatterValidator` accepts, which a plain date type in strict mode would not.
- Separately installed plugins could add options later, through entry points as for versioning backends ([DSS-0005](DSS-0005-entry-points-for-backends.md)).
  None is built now.
- The build fingerprint holds the definitions, so a changed table never leaves a stale page.

How the choice is built and used is in [docs-tooling.md](../docs-tooling.md#layers-doc-kinds-and-rule-options) and [behavior/layers-and-doc-kinds.md](../../behavior/layers-and-doc-kinds.md).
