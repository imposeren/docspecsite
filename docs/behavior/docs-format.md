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
This doc says what docspecsite takes as a doc: the files and how they are converted, where a doc's title is, how the files of ADRs ([architecture decision records](../meta/glossary.md#adr)) are named, and which docs have no build status.
The check reports what breaks these rules; its problem lines and hints are in [check.md](commands/check.md#what-the-check-reports).

## Requirements

> **Changed, not built yet.** A line before the title that holds other whitespace than spaces and tabs still counts as text ([DSR-52](#requirements)).
> The problem of an ADR's file name still has two forms ([DSR-33](#requirements)).

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-1** Docs are Markdown files with YAML front matter ([meta/front-matter.md](../meta/front-matter.md)), in `docs/`.

- **DSR-2** Raw Markdown stays fully readable and navigable without the tooling (GitHub, editors, agents).

- **DSR-3** Markdown is converted by an established Markdown library, not a hand-written parser.

- **DSR-52** A doc's **title** is its first level-1 heading: a line that starts with a single `#`, such as `# Import`, or a line underlined with `===`; either style may be used ([meta/authoring.md](../meta/authoring.md#page-shape)).
  A heading inside a block quote or a list is not a level-1 heading.
  The title comes right after the front matter: only blank lines may come between them, and any other text there, an HTML comment included, is a problem.
  A line that holds only whitespace is blank.
  A doc has exactly one level-1 heading, its title.
  The problems and their hints are in [check.md](commands/check.md#what-the-check-reports).
  These rules are not checked in a doc whose front matter is missing or does not load, nor in one whose rule set has `body_checks = false` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)).
  On the site, the heading of a doc's page is the front matter's `title`.
  For a doc without front matter it is the doc's first level-1 heading, or else its file name without `.md`.

- **DSR-33** Every doc under `docs/architecture/decisions/` other than an `index.md` is an ADR, and its file name is `<PREFIX>-NNNN-<slug>.md` ([meta/structure.md](../meta/structure.md#adr-ids)).
  `PREFIX` is the repo's own prefix (`adr_prefix`) or the prefix of an external ADR (`external_adr_prefixes`).
  An external ADR comes into the repo from somewhere else, such as the template the repo was created from or another project, and keeps the ID it has there.
  `NNNN` is four digits; the slug is lowercase words separated by `-`.
  Any other name is a problem, also when the doc's front matter does not load.
  The problem names this form, the configured prefixes or that there are none, and the two settings.

### Docs without a build status

> **Changed, not built yet.** The code still differs in these points:
>
> - Combined method statuses, such as `[draft, deprecated]`, get a problem with a hint for each value.
> - The `related_owners` rule skips a doc with a custom or a wrong `status`, and a glossary in the scenarios directory.

A doc's [build status](../meta/glossary.md#build-status) says how far the code has caught up with it: `specified`, `changed` or `implemented`.
Some docs have none ([meta/lifecycle.md](../meta/lifecycle.md#docs-without-a-build-status)): each is a [doc that is not build-tracked](glossary.md).
The `build_tracked` option of a doc's layer and doc kinds sets which docs these are ([layers-and-doc-kinds.md](layers-and-doc-kinds.md)).
The built-in definitions turn it off for two groups of docs, and a project may turn it off for its own layers and kinds:

- **Scenario docs**: every doc below `docs/scenarios/`, at any depth.
  Their cases belong to rules that behavior and ui docs own.
- **[Glossaries](../meta/glossary.md#glossary)**: every doc named `glossary.md` or below a directory named `glossary/`, at any depth inside `docs/` ([meta/structure.md](../meta/structure.md#naming)).
  They define terms and ask for nothing to be built.
  A doc such as `glossary-old.md` is not a glossary.

The doc's path decides, whatever its `layer` field or its tags say.

- **DSR-53** A doc that is not build-tracked has no build status in its `status` field, no `milestone` field, no `priority` field and no [status notes](../meta/glossary.md#status-note).
  docspecsite ignores them where they appear: the check, `list` and the site read the doc as if they were not there, in every version of the doc.
  Status notes read as ordinary notes.

  The build statuses are left out of the `status` field first:

  - When the field held build statuses and nothing else, the doc has no status.
    Like a doc without a `status` field, it is a current, agreed doc.
  - Otherwise exactly one status that the doc's `statuses` option allows, or `redirect`, must be left: `status: [draft, specified]` reads as `draft`.
  - Anything else, such as `[draft, deprecated]`, `[draft, draft]`, `[running, paused]` or a `status` written with no value, such as `status: []`, is one problem that lists the allowed values, without a hint.

  A `status` that holds `implemented` gives one warning, of the kind [`front_matter.ignored_build_status`](check-warnings.md#front_matterignored_build_status): nobody keeps the value true, so it can mislead a reader.
  `specified` and `changed` are ignored without a warning.

  A doc whose rule set's `related_owners` list is not empty names in its `related` front-matter field at least one doc of those layers that has a build status and is neither `deprecated` nor `redirect`.
  With the built-in definitions, these are the docs of the scenarios layer, and each names the behavior or ui docs whose rules it gives cases for ([meta/lifecycle.md](../meta/lifecycle.md#scenario-docs)).
  A glossary named there does not count, since it has no build status.
  The rule skips:

  - a `deprecated` or `redirect` doc;
  - an `index.md`, whose children carry the links;
  - a doc whose `related` is missing or malformed, which has a problem of its own.

## See also

- [Scenarios](../scenarios/docs-format.md) — exact cases of the rule on a doc's title and of the docs without a build status.
- [status-notes.md](status-notes.md) — statuses, status notes, and how listings and the site show a doc without a status.
- [check.md](commands/check.md#requirements) — everything else the check validates.
- [Architecture](../architecture/docs-tooling.md) — how it is built.
