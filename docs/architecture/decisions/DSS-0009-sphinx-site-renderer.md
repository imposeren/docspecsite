---
title: "DSS-0009: Sphinx as the site renderer, behind a renderer seam"
summary: The site is rendered by Sphinx with MyST-Parser, sphinx-autoapi and furo, behind a renderer seam that keeps the custom renderer for the migration, superseding DSS-0001.
layer: architecture
status: implemented
milestone: first-release
priority: must
decision: accepted
date: 2026-11-24
components: [site, code-reference, distribution]
tags: [adr, rendering, tooling]
related:
  - architecture/site/index.md
  - architecture/docs-tooling.md
  - architecture/decisions/DSS-0001-custom-per-doc-history-renderer.md
  - architecture/decisions/DSS-0005-entry-points-for-backends.md
  - architecture/decisions/DSS-0013-site-packages-as-an-extra.md
  - behavior/site.md
  - behavior/distribution.md
  - behavior/configuration.md
---

# DSS-0009: Sphinx as the site renderer, behind a renderer seam

## Context

[DSS-0001](DSS-0001-custom-per-doc-history-renderer.md) chose a custom renderer, built on markdown-it-py and Jinja, because the existing doc generators version whole sites, not single docs.
That renderer now owns about 2,900 lines that only `build` uses (pages, index pages, its build cache, templates and static files), plus the HTML side of the shared Markdown, link and code reference modules; it has no search, and its theme and role handling are docspecsite's own to keep up.

A spike (November 2026) built the whole site with Sphinx on top of docspecsite's own doc model and history: per-doc versions come from docspecsite's history as generated source files, not from whole-site snapshots, so DSS-0001's main objection to Sphinx does not hold.
On docspecsite and on a second project every page of today's site existed, with the same panels, markers, heading ids and `llms.txt`; the code reference had a page entry for the dotted path of every code element, with Sphinx's Python roles in docstrings resolved natively.
The spike recommended going ahead; its open risks were three patches of other packages' internals and the packages the image gains.

The requirements that shape the choice: per-doc history and version-aware links ([DSR-5](../../behavior/versioning-backends.md#versions-of-a-doc), [DSR-11](../../behavior/site.md#rendering)), Sphinx-style roles in docstrings ([DSR-34](../../behavior/code-reference.md#requirements)), static output ([DSR-25](../../behavior/site.md#building)) and dependencies chosen for a reason ([DSR-23](../../behavior/distribution.md#requirements)).

## Options considered

How the switch is made, judged in this order: both renderers can render the same repo state side by side during the migration; nothing is built that has no use once the old renderer is gone; dependencies stay few and each has a reason.

1. **Sphinx as a Python optional dependency, renderers found through entry points** (the pattern of [DSS-0005](DSS-0005-entry-points-for-backends.md)).
   Keeps a minimal core install for `check`.
   Costs registration machinery for renderers that nobody outside docspecsite writes, and an optional dependency that loses its reason once the old renderer is gone.
2. **Sphinx always installed, a small internal seam chosen by a setting and an option.**
   The Sphinx packages are normal dependencies, and the image installs them.
   Little machinery, and the end state (Sphinx only) needs no packaging change.
   Costs: the image and the prek hook's environment install the Sphinx packages (about 25 with furo) although `check` never uses them; the old renderer, the setting and the option stay until a later release removes them.
3. **Switch in one go, no seam.**
   Least code: no seam, no setting, no second renderer to keep.
   But no side-by-side comparison during the migration, which the first criterion needs.

Which generator, once the custom renderer goes:

- **Sphinx with MyST-Parser and sphinx-autoapi** — renders CommonMark with front matter, resolves Sphinx's Python roles (`` :meth:`.attempt` ``) natively through its Python domain, generates the code reference without importing the code, and has full-text search and maintained themes; but it brings about 25 more packages, parts of the integration need private upstream code, and a parsed document passes between builds only as a pickle, so builds are slower.
- **MkDocs with mkdocstrings, or Zensical** — polished themes and search, but cross-references in docstrings use mkdocstrings' own syntax, not Sphinx's roles, so the roles that docspecsite's docstrings and [DSR-34](../../behavior/code-reference.md#requirements) use would again need docspecsite's own resolver.
  Zensical is young, and its plugin support is still settling.
- **mystmd** (the MyST Markdown command-line tool) — native MyST, but a Node.js tool with no Python code reference of its own; it would add a second language runtime to the image.

## Decision

Option 2, with Sphinx.

- **Packages:** Sphinx, MyST-Parser (the docs), sphinx-autoapi with astroid (the code reference) and the furo theme are normal dependencies, always installed and pinned in the lock file.
  [DSS-0013](DSS-0013-site-packages-as-an-extra.md) replaces the point that they are always installed.
- **Seam:** `docspecsite build` keeps one build front, and a **site renderer** turns the input it prepares into the site's files ([site/index.md](../site/index.md#the-renderer-seam)).
  There are two: `internal`, today's custom renderer moved behind the seam, and `sphinx`.
  A project setting chooses one, a build option overrides it for one build, and the default is `sphinx`.
- **No entry points**, unlike [DSS-0005](DSS-0005-entry-points-for-backends.md): the two renderers are a fixed choice inside docspecsite, since nobody outside it plugs in a renderer.
- **The seam serves the migration**: both renderers build the same repo state into separate outputs, so the two sites can be compared side by side.
  It is kept clean enough to outlive the `internal` renderer: its interface carries nothing only the `internal` renderer uses.
  A later release removes the `internal` renderer, the setting and the option that choose it, and the setting only that renderer reads; the seam's interface and the build front stay as they are.
- **Theme:** furo, fixed; the page chrome is built on its template blocks.
  Chosen over Sphinx's built-in alabaster for its side bar with the doc tree and the page's Contents, its search box and its light and dark modes, at the cost of 4 more packages.

The design: [site/index.md](../site/index.md).

## Consequences

- **Dependencies.** About 25 packages more in the image and in the prek hook's environment, each listed with its reason in [docs-tooling.md](../docs-tooling.md#dependencies).
  [DSR-23](../../behavior/distribution.md#requirements) and the guiding principle on dependencies ([architecture/index.md](../index.md#solution-strategy)) are reworded to the need: an established library before docspecsite's own code, each dependency with its reason, a new one by decision.
  Pygments, which Sphinx already brings, becomes a direct dependency for the highlighting of diff pages, which do not go through Sphinx ([site/archive-pages.md](../site/archive-pages.md#archive-pages)).
- **Two code readers** (known risk).
  `check --optional-checks code` reads the code with griffe, the site's code reference with sphinx-autoapi and astroid.
  The griffe lookup follows Sphinx's rules ([DSR-34](../../behavior/code-reference.md#requirements)), and a test compares the two readers ([code-reference.md](../code-reference.md#operational-notes)).
  The check keeps its own lookup because resolving through Sphinx's Python domain needs a whole Sphinx and sphinx-autoapi run, which `check` in the commit hook does not load; griffe and the lookup stay when the `internal` renderer goes.
- **Reliance on upstream internals** (known risk).
  Part of the integration uses private upstream code, not public extension points.
  Every package whose private code the integration relies on, furo's templates included, is pinned to an exact version, and each place that relies on private upstream code is guarded by a test and has a named fallback ([site/sphinx.md](../site/sphinx.md#reliance-on-upstream-code)).
- **Drift from the `internal` renderer's site**, accepted where the site stays good for people: the `sphinx` renderer's site is described in [site/sphinx.md](../site/sphinx.md), [site/archive-pages.md](../site/archive-pages.md) and [code-reference.md](../code-reference.md#code-reference-of-the-sphinx-renderer), and what changes for a project that still uses the `internal` renderer in [site/internal.md](../site/internal.md#pages-and-links).
- **No incremental Sphinx builds.** [DSR-24](../../behavior/site.md#building) is reworded from incremental builds to pages that are never stale: Sphinx starts from nothing in every build, and what a build takes from earlier ones is in [site/archive-pages.md](../site/archive-pages.md#cache-of-the-sphinx-renderer).
- **Old versions and diffs are archive pages.** Only the latest doc pages, the index pages and the code reference get furo's full page.
  How old versions are drawn was judged by, in this order: a build reads nothing back in a format whose loading can run code; a build's work does not grow with the number of old versions; every page has one layout.
  The third was given up for the first two: version and diff pages have a reduced layout from a template of docspecsite's own, without furo's side bar and search box, and their bodies are cached as plain text ([site/archive-pages.md](../site/archive-pages.md)).
  The cost is a second page template to keep in step with furo's look.
  The options that lost:
  - every version in furo's full layout from a cached parsed document: Sphinx keeps a parsed document between builds only as a pickle, a format whose loading can run code;
  - every version parsed in every build: the work of a build grows with the history;
  - furo's full layout with a cached body swapped in: one more reliance on upstream internals, and not proven to work.
- **Maintenance moves**: the page model, history, links, markers and checks stay docspecsite's; Markdown parsing, the theme, search and role resolution become upstream's, pinned and updated like any dependency.
- **Build time.** The first build takes longer than with the `internal` renderer; build time was not a criterion for choosing Sphinx.
