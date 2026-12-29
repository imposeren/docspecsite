---
title: How projects run docspecsite
summary: How projects run docspecsite — the docs check as a prek hook and the site as a Docker image, both pinned to a release.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
components: [distribution]
tags: [requirements]
related:
  - behavior/requirements.md
  - behavior/commands/check.md
  - behavior/commands/build.md
  - behavior/site.md
  - guides/using-docspecsite.md
  - architecture/distribution.md
  - architecture/decisions/DSS-0013-site-packages-as-an-extra.md
---

# How projects run docspecsite

A project does not install docspecsite itself: the docs check runs as a prek hook before each commit and in CI, and the site is built and served in a Docker image, both taken from docspecsite's repo at a release tag.
How to set this up is in [guides/using-docspecsite.md](../guides/using-docspecsite.md).

## Requirements

> **Changed, not built yet.** Git is the only version control, and every build needs it.
> The hook checks only the docs.
> This part is due in the doc's own milestone, not in the one below.
> **Milestone:** `later`, `should`

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-21** The check runs automatically before code leaves a developer's machine and again in CI: docspecsite provides `check` as a prek hook, `docs-check`, that a project pins to a release tag ([guides/using-docspecsite.md](../guides/using-docspecsite.md)).
  The hook checks the docs and the project's [listed outside files](commands/check.md#files-outside-docs).
- **DSR-22** Building and serving docs run through Docker, in an image built from docspecsite's repo at a release tag; the check runs as a prek hook in an environment prek creates.
  Nothing beyond Docker, prek and the project's version control (git by default) is required on the host.
- **DSR-23** docspecsite builds on established software packages rather than its own code for the same job, and keeps the packages it needs few: each one is there for a stated reason, and adding one is a recorded decision.
  The packages that only the `build` command needs, Sphinx among them, are an optional part of the install, named `docspecsite[site]`.
  The image has them.
  The hook does not, and neither does a plain install of `docspecsite`, which runs every command except `build`.
  The image has the exact versions recorded for the release, while the hook may get newer versions of some packages.

## See also

- [check.md](commands/check.md#requirements) — what the check validates.
- [Architecture](../architecture/distribution.md) — how it is built.
