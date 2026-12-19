---
title: "DSS-0011: pydantic-settings reads the settings of docspecsite.toml into models"
summary: docspecsite reads the settings of `docspecsite.toml` into typed models through pydantic-settings, in place of its hand-written parser.
layer: architecture
status: implemented
decision: accepted
date: 2026-12-17
milestone: hardening
priority: should
components: [cli, docs-system]
tags: [adr, configuration, python]
related:
  - architecture/docs-tooling.md
  - architecture/check-warnings.md
  - architecture/decisions/DSS-0008-dependency-cooldown.md
  - behavior/configuration.md
---

# DSS-0011: pydantic-settings reads the settings of docspecsite.toml into models

## Context

`docspecsite.toml` is read by a hand-written parser, `ProjectConfigParser`, with its own read step and its own check of every key and value.
Each new setting is more of that code, and an invalid setting gives that key its default while the command goes on, so the docs are checked against settings the project did not write ([behavior/configuration.md](../../behavior/configuration.md#what-an-invalid-setting-does)).
The next settings to come, the `[layers.<name>]` and `[doc_kinds.<name>]` tables of layers and doc kinds, are nested tables with rules that span values, which the parser would grow a second time to check.

The settings need what a typed model gives: a declared type per key, limits as constraints, unknown keys refused, and one list of errors with the path of each.
docspecsite is also a runtime dependency of every project that uses it, so each new dependency needs a recorded decision ([DSR-23](../../behavior/distribution.md#requirements)).

## Options considered

1. **Keep the hand-written parser.**
   No new dependency.
   Lost because each setting and each table is more code to write and test by hand, and its errors have no common form.
2. **pydantic alone, with docspecsite's own read of the file.**
   Typed models and their errors, and docspecsite keeps the read step: the file's bytes, the error cases, and where the values come from.
   Lost because the read step is the hand-written read again, with a source of settings that the library already has.
3. **pydantic-settings.** (chosen)
   The root model is a `BaseSettings` that reads the file through the library's TOML source, with pydantic's models and errors under it.
   It brings pydantic v2, with its compiled core, and python-dotenv, which the library requires.
   Its sources are a list, so a later source, such as the command line, is one more entry.

## Decision

Option 3: pydantic-settings, at exact pins like the other runtime dependencies, which the lock takes under the cooldown of [DSS-0008](DSS-0008-dependency-cooldown.md).
It replaces the parser and the file read with models, and moves the validation that pydantic does (types, limits, unknown keys, errors with a path) out of docspecsite's code.
Option 2 would have kept a read step of docspecsite's own for little gain.

## Consequences

- An invalid setting is an error, never a default: `check` reports every one and stops before it checks a doc, and `list`, `build` and `backlinks` stop.
  An unknown setting is a warning for those three.
  They validate the file without the `[check]` table, which they do not use, so a bad value there does not stop them.
  An unknown key makes that validation fail, so they validate the file a second time with unknown keys ignored, and the other settings stay in force.
  A file that cannot be read behaves like one that is not valid TOML.
- Every key and warning kind is written with an underscore, since a key is its field's name.
- A file with a byte-order mark or lone carriage returns is not valid TOML, since the file is parsed as it is.
- python-dotenv is installed because pydantic-settings requires it.
- `backlinks` reads the settings, and the image holds a compiled dependency.

How the models read the file and validate: [docs-tooling.md](../docs-tooling.md#configuration).
