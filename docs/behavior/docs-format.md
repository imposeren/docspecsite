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
  - behavior/layers-and-doc-kinds.md
  - meta/lifecycle.md
  - meta/front-matter.md
  - meta/authoring.md
---

# Docs format

A project's docs are plain Markdown files in `docs/`, each with a block of YAML front matter at the top, so they read well on GitHub, in an editor or to an agent without docspecsite.
This doc says what docspecsite takes as a doc: the files and how they are converted, where a doc's title is, how the files of ADRs ([architecture decision records](../meta/glossary.md#adr)) are named, and what sets the docs without a build status, scenario docs and glossaries, apart from the others.
The check reports what breaks these rules; its problem lines and hints are in [check.md](commands/check.md#what-the-check-reports).

## Requirements

> **Changed, not built yet.** DSR-52 is not applied to a doc whose layer or doc kind sets `body_checks = false`, and a doc without front matter gets its heading from its text or file name, as DSR-52 says.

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
  They are not checked either in a doc whose rule set has `body_checks = false` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)).
  The site shows the page's heading by the first case that fits:

  - a doc with front matter shows its front matter's `title`, also when `body_checks = false` and the doc has a level-1 heading;
  - a doc without front matter, which `front_matter = "optional"` allows, shows its first level-1 heading, else its file name without `.md`;
  - a doc with front matter and no title heading shows the front matter's `title`.

- **DSR-33** Every doc under `docs/architecture/decisions/` other than an `index.md` is an ADR, and its file name is `<PREFIX>-NNNN-<slug>.md` ([meta/structure.md](../meta/structure.md#adr-ids)).
  `PREFIX` is the repo's own prefix (`adr_prefix`) or the prefix of an external ADR (`external_adr_prefixes`).
  An external ADR comes into the repo from somewhere else, such as the template the repo was created from or another project, and keeps the ID it has there.
  `NNNN` is four digits; the slug is lowercase words separated by `-`.
  Any other name is a problem, also when the doc's front matter does not load.

### Docs without a build status

> **Changed, not built yet.** The docs without a build status are the docs of the layers and doc kinds with `build_tracked = false`, not a fixed pair.

A doc's [build status](../meta/glossary.md#build-status) says how far the code has caught up with it: `specified`, `changed` or `implemented`.
Some docs have none: the method lists them ([meta/lifecycle.md](../meta/lifecycle.md#docs-without-a-build-status)).
With the built-in definitions, they are the scenario docs, whose cases belong to rules that behavior and ui docs own, and the [glossaries](../meta/glossary.md#glossary), which define terms and ask for nothing to be built.
Which docs these are is set by the `build_tracked` option of the doc's layer and doc kinds ([layers-and-doc-kinds.md](layers-and-doc-kinds.md)): docspecsite's built-in definitions turn it off for the scenarios layer and for the glossary kind, and a project may turn it off for its own layers and kinds.
A doc that has none is a [doc that is not build-tracked](glossary.md).

- **DSR-53** A doc that is not build-tracked has no build status in its `status` field, no `milestone` field, no `priority` field and no [status notes](../meta/glossary.md#status-note).
  docspecsite ignores them where they appear: the check, `list` and the site read the doc as if they were not there, in every version of the doc.
  With the built-in definitions, a doc is a scenario doc when it is below `docs/scenarios/`, at any depth, and is not a glossary, whatever its `layer` field says.
  With the built-in definitions, a doc is a glossary when it is named `glossary.md` or is below a directory named `glossary/`, at any depth inside `docs/`, whatever its `layer` field or its tags say ([meta/structure.md](../meta/structure.md#naming)).
  A doc such as `glossary-old.md` is not a glossary.
  A project may change these globs with `match` on `[doc_kinds.glossary]` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#built-in-definitions)).
  The same holds for a project's own layer or doc kind with `build_tracked = false`: the doc's path decides, not its `layer` field.
  A doc without a `status` field is a current, agreed doc, and so is one whose `status` field holds only build statuses.
  `draft`, `parked-draft`, `deprecated` and `redirect` work as in any other doc.
  When nothing is left, the doc is read as having no status.
  Otherwise what is left is checked as every doc's `status` is ([DSR-44](status-notes.md#requirements), [DSR-46](status-notes.md#requirements)), and it must be exactly one status that the doc's `statuses` option allows: `status: [draft, specified]` reads as `draft`, `status: [running, specified]` and `status: [running]` read as `running`, `status: [running, paused]` is a problem, and a `status` written with no value, such as `status: []`, gets the same problem as in any other doc.
  Status notes read as ordinary notes.
  The check gives one warning for a `status` that holds `implemented`.
  The value is ignored, but nobody keeps it true, so it can mislead a reader: in a scenario doc once the doc that owns its rules changes, and in a glossary once the glossary gains a term for something not built yet ([check.md](commands/check.md#docs-without-a-build-status)).
  `specified` and `changed` are ignored without a warning.
  The warning's kind is `front_matter.ignored_build_status`, and its level is in [check-warnings.md](check-warnings.md#front_matterignored_build_status).

  A doc whose rule set's `related_owners` list is not empty, such as a scenario doc with the built-in definitions, names in its `related` front-matter field at least one doc of those layers that has a build status and is neither `deprecated` nor `redirect`.
  With the built-in definitions, `related_owners` is `behavior` and `ui` for the scenarios layer: a current, `draft` or `parked-draft` scenario doc names the docs whose rules it gives cases for ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).
  The check reports a list that names no such doc; a missing or malformed `related` gets only its own front-matter problem, and the rule skips an `index.md`, whose children carry the links, and a doc whose `status` the check reports.
  Which section each `Feature` links to is for the author to decide, and is not checked.
  A glossary named there does not count, also one in the behavior or ui directory: the cases follow the status of the doc they belong to, and a glossary has none.
  With the built-in definitions this rule is for scenario docs only: a glossary gives no cases, so its `related` front-matter field may name any docs, or be `[]`, as in any other doc.
  So `scenarios/glossary.md` is a glossary, and this rule does not apply to it.

## See also

- [Scenarios](../scenarios/docs-format.md) — exact cases of the rule on a doc's title and of the docs without a build status.
- [status-notes.md](status-notes.md) — statuses, status notes, and how listings and the site show a doc without a status.
- [check.md](commands/check.md#requirements) — everything else the check validates.
- [Architecture](../architecture/docs-tooling.md) — how it is built.
