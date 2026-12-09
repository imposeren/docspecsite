---
title: Docs format
summary: What docspecsite takes as a doc — the files and their front matter, where a doc's title is, how ADR files are named, and which docs have no build status.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
components: [checks, site]
tags: [requirements, checks]
related:
  - scenarios/docs-format.md
  - behavior/requirements.md
  - behavior/commands/check.md
  - behavior/status-notes.md
  - behavior/check-warnings.md
  - architecture/docs-tooling.md
  - architecture/statuses.md
  - meta/lifecycle.md
  - meta/front-matter.md
  - meta/authoring.md
---

# Docs format

A project's docs are plain Markdown files in `docs/`, each with a block of YAML front matter at the top, so they read well on GitHub, in an editor or to an agent without docspecsite.
This doc says what docspecsite takes as a doc: the files and how they are converted, where a doc's title is, how the files of ADRs ([architecture decision records](../meta/glossary.md#adr)) are named, and what sets the docs without a build status, scenario docs and glossaries, apart from the others.
The check reports what breaks these rules; its problem lines and hints are in [check.md](commands/check.md#what-the-check-reports).

## Requirements

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-1** Docs are Markdown files with YAML front matter ([meta/front-matter.md](../meta/front-matter.md)), in `docs/`.
- **DSR-2** Raw Markdown stays fully readable and navigable without the tooling (GitHub, editors, agents).
- **DSR-3** Markdown is converted by an established Markdown library, not a hand-written parser.
- **DSR-52** A doc's **title** is its first level-1 heading: a line that starts with a single `#`, such as `# Import`, or a line underlined with `===`; either style may be used ([meta/authoring.md](../meta/authoring.md#page-shape)).
  A heading inside a block quote or a list is not a level-1 heading.
  The title comes right after the front matter: only blank lines may come between them, and any other text there, an HTML comment included, is a problem.
  A doc has exactly one level-1 heading, its title.
  The check reports text between the front matter and the title, a doc without a title, and each level-1 heading after the title; the problems and their hints are in [check.md](commands/check.md#what-the-check-reports).
  These rules are not checked in a doc whose front matter is missing or does not load: that is already a problem of its own.
  The site shows the title as the page's heading; for a doc without a title, it shows the front matter's `title` instead.
- **DSR-33** Every doc under `docs/architecture/decisions/` other than an `index.md` is an ADR, and its file name is `<PREFIX>-NNNN-<slug>.md` ([meta/structure.md](../meta/structure.md#adr-ids)).
  `PREFIX` is the repo's own prefix (`adr-prefix`) or the prefix of an external ADR (`external-adr-prefixes`).
  An external ADR comes into the repo from somewhere else, such as the template the repo was created from or another project, and keeps the ID it has there.
  `NNNN` is four digits; the slug is lowercase words separated by `-`.
  Any other name is a problem, also when the doc's front matter does not load.
  When `docspecsite.toml` is not valid TOML, the prefixes are unknown and this rule is skipped.

### Docs without a build status

> **Changed, not built yet.** Only scenario docs are docs without a build status: a glossary is read like any other doc of its layer, also as a doc a scenario doc gives cases for, and the warning has its older text.

A doc's [build status](../meta/glossary.md#build-status) says how far the code has caught up with it: `specified`, `changed` or `implemented`.
Some docs have none: the method lists them ([meta/lifecycle.md](../meta/lifecycle.md#docs-without-a-build-status)).
They are the scenario docs, whose cases belong to rules that behavior and ui docs own, and the [glossaries](../meta/glossary.md#glossary), which define terms and ask for nothing to be built.
Which docs these are is the method's rule, not a project setting.

- **DSR-53** A doc without a build status has no build status in its `status` field, no `milestone` field, no `priority` field and no [status notes](../meta/glossary.md#status-note).
  docspecsite ignores them where they appear: the check, `list` and the site read the doc as if they were not there, in every version of the doc.
  A doc is a scenario doc when it is below `docs/scenarios/`, at any depth, and is not a glossary, whatever its `layer` field says.
  A doc is a glossary when it is named `glossary.md` or is below a directory named `glossary/`, at any depth inside `docs/`, whatever its `layer` field or its tags say ([meta/structure.md](../meta/structure.md#naming)).
  A doc such as `glossary-old.md` is not a glossary.
  A doc without a `status` field is a current, agreed doc, and so is one whose `status` field holds only build statuses; `draft`, `deprecated` and `redirect` work as in any other doc.
  What is left of the `status` field once the build statuses are ignored is checked as every doc's `status` is ([DSR-44](status-notes.md#requirements), [DSR-46](status-notes.md#requirements)): `status: [draft, specified]` reads as `draft`, while a `status` written with no value, such as `status: []`, gets the same problem as in any other doc.
  Status notes read as ordinary notes.
  The check gives one warning for a `status` that holds `implemented`.
  The value is ignored, but nobody keeps it true, so it can mislead a reader: in a scenario doc once the doc that owns its rules changes, and in a glossary once the glossary gains a term for something not built yet ([check.md](commands/check.md#docs-without-a-build-status)).
  `specified` and `changed` are ignored without a warning.
  The warning's kind is `front-matter.ignored-build-status`, and its level is in [check-warnings.md](check-warnings.md#front-matterignored-build-status).

  A current or `draft` scenario doc names in its `related` front-matter field at least one behavior or ui doc that has a build status and is neither `deprecated` nor `redirect`: the docs whose rules it gives cases for ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).
  The check reports a list that names no such doc; a missing or malformed `related` gets only its own front-matter problem, and the rule skips an `index.md`, whose children carry the links, and a doc whose `status` the check reports.
  Which section each `Feature` links to is for the author to decide, and is not checked.
  A glossary named there does not count, also one in the behavior or ui directory: the cases follow the status of the doc they belong to, and a glossary has none.
  This rule is for scenario docs only: a glossary gives no cases, so its `related` front-matter field may name any docs, or be `[]`, as in any other doc.
  So `scenarios/glossary.md` is a glossary, and this rule does not apply to it.

## See also

- [Scenarios](../scenarios/docs-format.md) — exact cases of the rule on a doc's title and of the docs without a build status.
- [status-notes.md](status-notes.md) — statuses, status notes, and how listings and the site show a doc without a status.
- [check.md](commands/check.md#requirements) — everything else the check validates.
- [Architecture](../architecture/docs-tooling.md) — how it is built.
