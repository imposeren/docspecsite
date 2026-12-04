---
title: "DSS-0010: Numeric warning levels with one fail-on, resolved in one place on the parsed Markdown"
summary: Every warning of `docspecsite check` names a kind with one numeric level, the check resolves levels and applies one fail-on threshold in one step, and the text kinds measure the docs on the markdown-it-py tokens that docspecsite already reads.
layer: architecture
status: implemented
decision: accepted
date: 2026-12-04
milestone: hardening
priority: must
components: [checks, cli]
tags: [adr, checks, configuration, markdown]
related:
  - architecture/check-warnings.md
  - behavior/check-warnings.md
---

# DSS-0010: Numeric warning levels with one fail-on, resolved in one place on the parsed Markdown

## Context

`docspecsite check` gains five warning kinds that measure the text of a doc: a line too long, a long line with several sentences, a parenthesis inside another, a table cell too long and a doc too big ([behavior/check-warnings.md](../../behavior/check-warnings.md)).
Before, the check had one warning, and `--strict` made every warning fail.
The new kinds differ in how sure they are: a nested parenthesis is certain, while a sentence end is a guess.
A project therefore needs to fail on some kinds and only see others, and to choose that per kind.

The measures of the four `text.*` kinds must agree with what a reader of the rendered doc sees: code blocks, front matter and link targets do not count, and code spans do; `doc.size` is the exception and counts the whole file.
docspecsite already parses every doc with markdown-it-py, whose tokens separate those parts and carry source lines.
The version in use is markdown-it-py 4.3.0 (`uv.lock`).
The source line of each line inside a paragraph comes from `MarkdownText`'s existing line-break marking ([statuses.md](../statuses.md#statuses-and-status-notes)); table cells with their row's line were confirmed by a probe on 2026-12-04.

The options were judged by four criteria:

- one reader of Markdown;
- level handling in one place;
- no new dependency;
- low coupling to the parser's token shapes.

One reader of Markdown, so that the measures agree with the rendered doc, outranks low coupling to the parser's token shapes, since a measure that disagrees with the parse misleads the writer.

## Options considered

1. **A. Raw lines.**
   Each check reads the file's lines and strips Markdown with regular expressions.
   It is small at first, but it rebuilds what the parser already knows: code blocks, tables, link targets and code spans.
   Its measures disagree with the parse at the edges, and it is a second reader of Markdown.
2. **B. Checks own their levels.**
   Each check reads its kind's level from the settings and decides itself what to report.
   It needs no shared step, but the level rule is repeated in every check, and every new kind copies it again.
3. **C. Tokens, levels in one place.**
   The checks read a doc through docspecsite's Markdown reader, `MarkdownText`, and report a warning that names only its kind.
   One step in the check then gives each warning its kind's level, drops level 0 and applies the fail-on threshold.
   It costs one more step in the check, and `MarkdownText` depends on the parser's token shapes.

Levels as names, such as "info" and "error", were not taken: whole numbers give an open scale with one threshold.

## Decision

Option C: every warning names a kind from one registry, each kind has one numeric level, and the check resolves the levels and applies one fail-on in one place.
The text kinds measure the docs on the markdown-it-py tokens, read through `MarkdownText`.

It reuses the one reader of Markdown, so the measures agree with the parse, and it reads levels in one place, so a new kind is one registry entry and one check.
Option A was a clear no-go: it hand-writes what markdown-it-py already gives, and it is a second reader of Markdown.
Option B was the close second: smaller, and it lost only because it repeats one rule in every check.
The design: [architecture/check-warnings.md](../check-warnings.md).

## Consequences

- A kind's level, its limit and the run's fail-on are settings, and `--strict` becomes the same as `--fail-on 1`.
- A project that runs `check --strict` fails on every new text kind after upgrading, since each has a default level of 1 or more, until it lowers the kinds' levels, sets `fail-on`, or switches to `--fail-on <n>`.
- A problem has no level, so no setting can turn a broken rule into a pass.
- The printed warning names its level and kind, so a script that matched the old `warning: ` prefix must change.
- Kind names are part of the settings file and of the output, so renaming a kind is an incompatible change.
- A change of token shapes in a later markdown-it-py touches `MarkdownText` only; the tests of the text kinds catch it.
- No sentence-splitting library is added: sentence ends are found by a regular expression with two project settings.
