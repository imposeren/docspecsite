---
title: The list command
summary: The `list` command (DSR-17) — its filters, its text and JSON output, its order and its exit codes.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
code: [docspecsite.cli]
components: [queries, cli]
tags: [cli]
related:
  - scenarios/commands/list.md
  - behavior/commands/index.md
  - behavior/commands/backlinks.md
  - behavior/configuration.md
  - behavior/layers-and-doc-kinds.md
  - behavior/status-notes.md
  - behavior/site.md
  - behavior/requirements.md
  - scenarios/status-notes.md
  - architecture/statuses.md
  - architecture/docs-tooling.md
---

# The list command

`docspecsite list` prints the docs that match every given filter, from the working tree, without rendering anything.
It is a query command for agents: its output is one line per doc, or JSON with `--format json`.

## Requirements

> **Changed, not built yet.** The milestone and priority filters read the front matter only.

These requirements are part of the [DSR-n](../../meta/glossary.md#dsr-n) numbering listed in [requirements.md](../requirements.md).

- **DSR-17** A query command for agents: list docs filtered by tag / component / status / layer / milestone / priority, without rendering; a partly built doc matches each of its statuses ([DSR-47](../status-notes.md#requirements)).
  The status, milestone and priority filters match a doc when one of its scheduled statuses has every value given ([DSR-58](../status-notes.md#requirements)).
  So a section with a [milestone note](../status-notes.md#milestone-notes) is found under the milestone it is due in.

## Options and output

> **Changed, not built yet.** The milestone and priority filters read the front matter only.

Without `--milestone` and `--priority`, `--status S` matches a doc that has `S` anywhere in its `status`, so a partly built doc is found under each of its statuses ([DSR-47](../status-notes.md#requirements)).
Together with them, the filters match as [DSR-17](#requirements) says.
`--status` takes a [status of the method](../../meta/lifecycle.md) or a [custom status](../layers-and-doc-kinds.md#custom-statuses) that a layer or doc kind of the project allows.
`--layer` takes a built-in layer or one of the project's own ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md)).
Any other value is a command-line error: a usage message on stderr that names the wrong value and lists the valid ones, with exit code 2.
Both are compared with the values that the settings define, so an invalid setting is reported first.
The values of the other filters are not checked: a value that no doc has gives an empty list with exit code 0.
Text output has one line per doc: path, status, title and summary, separated by tabs; a list of statuses is shown comma-separated without spaces, in the doc's order (`implemented,specified`).
`--format json` prints a JSON list with the path and the fields `title`, `summary`, `layer`, `status`, `components`, `tags`, `milestone` and `priority`; `status` is a string for a single status and a list of strings for a list.
The JSON fields `milestone` and `priority` hold the values of the doc's front matter, also when a section's milestone note made the doc match.
Docs are sorted in the same order as in listings that include ADRs ([site.md](../site.md#navigation-and-indexes)).
Input that `list` cannot use is handled as follows:

- Docs whose front matter does not load, and docs without a front-matter block, are left out.
- A `docspecsite.toml` that cannot be read, is not valid TOML or has an invalid setting stops `list` with an error and exit code 1.
  An unknown setting is a warning ([configuration.md](../configuration.md#what-an-invalid-setting-does)).
- A doc that cannot be read, or that is not valid UTF-8, stops `list` with an error naming the doc and exit code 1.

For a doc whose name is not valid UTF-8, see [Input that cannot be used](index.md#input-that-cannot-be-used).

For output into a pipe that closes early, as in `docspecsite list | head -1`, see [Output into a pipe that closes early](index.md#output-into-a-pipe-that-closes-early).

## See also

- [Scenarios](../../scenarios/commands/list.md) — exact cases for the values of the filters.
- [Commands](index.md) — what all commands share, such as input that cannot be used.
