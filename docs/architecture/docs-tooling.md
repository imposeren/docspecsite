---
title: How docspecsite works
summary: Overview of docspecsite's design — a Python package that checks docs, reads per-doc history through a versioning backend, renders every version to a static site through a site renderer (Sphinx by default) and generates the code reference — with its repository layout, dependencies, modules, configuration and error reporting, and links to the docs of each part.
layer: architecture
status: [changed, implemented]
code: [docspecsite.cli, docspecsite.config, docspecsite.check, docspecsite.schema, docspecsite.query, docspecsite.docset, docspecsite.build, docspecsite.history, docspecsite.symlinks, docspecsite.coderef, docspecsite.code_pages, docspecsite.pages, docspecsite.indexes, docspecsite.index_pages, docspecsite.cache, docspecsite.diskcache, docspecsite.site_renderers, docspecsite.sphinx.renderer, docspecsite.sitedocs, docspecsite.internal_renderer, docspecsite.links, docspecsite.urls, docspecsite.codeindex, docspecsite.errors, docspecsite.choices, docspecsite.docs, docspecsite.problems, docspecsite.markdown]
milestone: first-release
priority: must
components: [docs-system, cli, checks, queries, site, code-reference, distribution]
tags: [docs, tooling, rendering, versioning, git, docker]
related:
  - scenarios/code-reference.md
  - behavior/requirements.md
  - behavior/docs-format.md
  - behavior/site.md
  - behavior/code-reference.md
  - behavior/distribution.md
  - behavior/commands/index.md
  - behavior/commands/check.md
  - behavior/commands/list.md
  - behavior/commands/backlinks.md
  - behavior/commands/build.md
  - behavior/configuration.md
  - architecture/decisions/DSS-0001-custom-per-doc-history-renderer.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
  - architecture/site/index.md
  - architecture/history.md
  - architecture/statuses.md
  - architecture/code-reference.md
  - architecture/distribution.md
  - architecture/decisions/DSS-0002-single-python-toolchain.md
  - architecture/dev-environment.md
  - architecture/quality-gate.md
  - architecture/versioning-backends.md
  - behavior/status-notes.md
  - scenarios/commands/index.md
  - scenarios/commands/check.md
  - scenarios/commands/build.md
  - behavior/doc-symlinks.md
  - architecture/check-warnings.md
---

# How docspecsite works

**docspecsite** is a Python package that implements the [docs system requirements](../behavior/requirements.md).
Those requirements are numbered `DSR-1`, `DSR-2`, … (DSR = "docs system requirement"), and this page cites them by number, e.g. "(DSR-3)" means "this satisfies requirement DSR-3 in that doc".
It reads a repo's `docs/` and their history, through a versioning backend ([versioning-backends.md](versioning-backends.md)), and writes a static site to `site/` (gitignored).
Its commands are `check`, `list`, `backlinks` and `build` ([behavior/commands/](../behavior/commands/index.md)).
Its own code holds the doc model, the history, the checks and the version-aware links.
The site's pages are rendered by a **site renderer**, by default Sphinx, chosen in [DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md) (an [architecture decision record](../meta/glossary.md#adr)), which supersedes the custom renderer of [DSS-0001](decisions/DSS-0001-custom-per-doc-history-renderer.md).
That custom renderer stays selectable as the `internal` renderer until a later release removes it.
This page is the overview: the repository, the dependencies, the modules, the configuration and how problems and errors are reported; each other part of the design has a doc of its own.

## Parts of the design

- [history.md](history.md) — the versions of each doc, version-aware links, the working copy, and what a doc and a symlink under `docs/` are;
- [statuses.md](statuses.md) — statuses, status notes, titles and ADR IDs;
- [site/index.md](site/index.md) — the build front, the renderer seam, the output layout, page anatomy and incremental builds, with the `sphinx` and `internal` renderers;
- [code-reference.md](code-reference.md) — reading the code, the code reference and the code check;
- [distribution.md](distribution.md) — the Docker image, the prek hook and how other repos use docspecsite.

## Repository layout

| Path | Holds |
| -- | -- |
| `src/docspecsite/` | The package, as the list below the table says. |
| `tests/` | The pytest suite ([DSS-0004](decisions/DSS-0004-pytest-for-tests.md)); fixtures build throwaway docs trees and git repos. |
| `pyproject.toml`, `uv.lock`, `.python-version` | The one uv project and its Python pin ([DSS-0002](decisions/DSS-0002-single-python-toolchain.md)); also the Ruff, Pyrefly and pytest settings. |
| `Dockerfile` | The image other repos build for listing, building and serving, and the dev image ([distribution.md](distribution.md#docker-image)). |
| `compose.yaml`, `docker/docs-serve/` | Services for working on docspecsite itself ([dev-environment.md](dev-environment.md)). |
| `.pre-commit-hooks.yaml` | The `docs-check` hook other repos use ([distribution.md](distribution.md#prek-hook)). |
| `docspecsite.toml` | The settings for docspecsite's own docs ([behavior/configuration.md](../behavior/configuration.md)). |

The `src/docspecsite/` row in detail:

- one module per concern (see [Modules](#modules));
- the `internal` renderer's Jinja templates in `templates/` and its CSS and JS in `static/`;
- the `sphinx` renderer's extension, templates and static files in `sphinx/` ([site/sphinx.md](site/sphinx.md)).

## Dependencies

- Python: the version pinned in `.python-version`, installed by uv ([DSS-0002](decisions/DSS-0002-single-python-toolchain.md)).
- `markdown-it-py` + `mdit-py-plugins` (front matter, heading anchors, tables) — the Markdown parser behind `check`'s links, headings and status notes, and the `internal` renderer's Markdown → HTML ([DSR-3](../behavior/docs-format.md#requirements)).
  MyST-Parser builds on the same two, and its heading anchors use mdit-py-plugins' own slug function, so `check` and the site agree on anchors.
- `pyyaml` — front matter.
- `jinja2` — the `internal` renderer's page templates (auto-escaping, loops and template inheritance without hand-written templating).
  Sphinx and furo use it too, and the `sphinx` renderer fills its archive template with it around the body and Contents that Sphinx renders, for the archive pages it writes itself ([site/archive-pages.md](site/archive-pages.md)).
- `sphinx` — the `sphinx` renderer's engine: pages, cross-references, Sphinx's Python roles in docstrings resolved by its Python domain ([DSR-34](../behavior/code-reference.md#requirements)), full-text search ([site/sphinx.md](site/sphinx.md)) ([DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md)); it brings docutils and its own small dependencies.
- `pygments` — the highlighter of Sphinx's code blocks, and a direct dependency with a lower bound only, since docspecsite uses only its public API: the `sphinx` renderer calls it itself for its diff pages, which show source text and never go through Sphinx ([site/archive-pages.md](site/archive-pages.md)).
- `myst-parser` — Markdown docs as Sphinx sources, with MyST's extra syntax switched off so docs stay plain CommonMark ([DSR-3](../behavior/docs-format.md#requirements)), and the Markdown of docstrings on the `sphinx` renderer's code pages ([site/sphinx.md](site/sphinx.md)).
- `sphinx-autoapi`, with `astroid` pinned — the code reference's pages from the code without importing it ([DSR-18](../behavior/code-reference.md#requirements)).
- `furo` — the `sphinx` renderer's theme: a sidebar with the doc tree and the page's Contents, a search box, light and dark modes; the chrome of the full pages is built on its template blocks, and its stylesheet also styles the archive pages.
- **Mermaid** — renders `mermaid` code blocks as diagrams in the browser.
  Its bundle is downloaded at a pinned version with a sha256 check when the image is built, kept in the image outside `/repo`, and copied by docspecsite into `site/assets/` (the `internal` renderer) or `site/_static/` (the `sphinx` renderer), so the site works offline.
  The directory holding it is named by `DOCSPECSITE_VENDOR_DIR`; without it, diagrams are shown as source.
  A static asset, not a Python dependency.
- `griffe` (the library-only `griffelib` distribution) — the code that `check --optional-checks code` looks up ([DSR-36](../behavior/commands/check.md#requirements)) and the `internal` renderer's code reference pages ([DSR-18](../behavior/code-reference.md#requirements)).
- stdlib `tomllib` for `docspecsite.toml`, `difflib` for diffs, `importlib.metadata` entry points for finding versioning backends, `subprocess` + the `git` CLI for the git backend ([DSS-0007](decisions/DSS-0007-git-command-line.md)).
  Every runtime dependency is listed here with its reason, and a new one needs an ADR ([DSR-23](../behavior/distribution.md#requirements)).
  The Sphinx packages are always installed, also where only `check` runs (the prek hook's environment), although `check`, `list` and `backlinks` never import them ([DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md)).
- Development only: pytest, Ruff and Pyrefly ([quality-gate.md](quality-gate.md)).

## Modules

The package has one module per concern: the config file, the checks, the query commands, the versioning backends (with git and `none`), the history core works on, the site build and the code reference.
State that several functions share lives on classes instead of being passed from function to function:

- the project's settings: `ProjectConfig`, read by a `ProjectConfigParser`;
- the loaded docs with their backlinks: `DocSet`;
- one check run: `Checker`;
- front-matter validation: `FrontMatterValidator`, with a `FrontMatterCheck` per doc;
- the project's code: `Codebase`;
- the `internal` renderer's reference pages of the project's code: `CodeReference`, with a `CodePage` per module;
- the docs' version-aware links: `Resolver`, with the `PageLinks` of one doc version;
- the site build's front: `SiteBuilder`, with the build's docs in `SiteDocs`, writing to the output directory through a `SiteWriter`;
- the index entries and their grouping: `SiteIndex`;
- the `internal` renderer's site: `InternalSite`, with its index pages in `IndexRenderer`.

Each function then takes only what it uses itself, and the state each part works on is in one place.
The generated [code reference](../reference/code/index.md) lists every module and class with its documentation.

### Site renderers

> **Built.**

The build is split at a renderer seam ([site/index.md](site/index.md#the-renderer-seam)).
The build front is `SiteBuilder` in `docspecsite.build`, writing through `SiteWriter`; its duties are in [site/index.md](site/index.md#build-front).
`docspecsite.site_renderers` holds the `SiteRenderer` interface, the prepared input (`PreparedSite`) and `RenderedSite`.
The build's docs in the prepared input, with the parts built, are `SiteDocs` in `docspecsite.sitedocs`.
The renderer name type `SiteRendererName` is in `docspecsite.config`, which reads the setting.
What the seam and each renderer may import is in [site/index.md](site/index.md#the-renderer-seam).
The index entries, their grouping and the `llms.txt` text are `SiteIndex` in `docspecsite.indexes`; the cache roots and the front's cache of front matter splits are in `docspecsite.diskcache`.
The `internal` renderer is `InternalRenderer` in `docspecsite.internal_renderer`, with the modules only it uses (`pages`, `cache`, the index pages' HTML part `index_pages`, the code reference pages `code_pages`, its templates and static files).
`docspecsite.coderef` holds only the code model (`Codebase` and its lookup), shared with `check`.
The `sphinx` renderer with its Sphinx extension is the `docspecsite.sphinx` package.

## Configuration

Settings come only from `docspecsite.toml` at the root of the checked repo ([DSR-32](../behavior/configuration.md#requirements), keys in [behavior/configuration.md](../behavior/configuration.md)).
Every command reads the working-tree file from disk, never through the version control: reading the settings stays a light step that needs no history, the versioning backend is chosen from it before any history is read ([versioning-backends.md](versioning-backends.md#start-of-every-command)), and an old ref is built with today's settings.
The settings say where the repo's code is (`code-dirs`), so docspecsite does not depend on how a project lays out or builds its code.
One matcher in `ProjectConfig` decides which directories are code directories, both for the working tree and for the files of a ref, so `check` and `build` find the same packages; `.` (the repo root) makes `build` extract the whole tree.
Unknown settings and invalid values are reported, never silently ignored.
`ProjectConfig` is the one owner of whether an id in the `code-components` setting is known: its check takes the component vocabulary and returns the known components of each key together with the unknown entries.
`check` reports the unknown entries on `docspecsite.toml`, `SiteBuilder` warns about them when it builds the `code` part, and `ProjectConfig`'s lookup of a module's components reads only the checked mapping, so no code page gets an unknown component (the problem: [behavior/configuration.md](../behavior/configuration.md#settings); the warning: [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).

## Problems and hints

> **Built.**

`docspecsite.problems.Problem` holds a problem's location, its message and an optional hint ([DSR-51](../behavior/commands/check.md#requirements)).
It prints as the problem line, then, when it has a hint, the hint line (`  hint: <hint>`); `check --no-hints` prints the problem line only.
The message keeps one form per kind of problem, so the problem line is stable for scripts; how to fix the case goes into the hint.

## Errors and warnings

> **Built.**

Errors in `docspecsite build` stay local to the page they occur in ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).
An expected failure (a doc version that is not valid UTF-8, a doc at a reserved path) is an error line for that page.
Code that cannot be loaded is a warning instead, since it affects no single page: the code reference is built without modules, and `code:` links get the "no longer exists" marker.
Any other exception is a bug in docspecsite: it is reported as a Python warning of category `docspecsite.InternalErrorWarning`, raised while the exception is being handled, so the warning carries the original traceback.
The build's own warnings (such as unresolvable links) are Python warnings of category `docspecsite.DocspecsiteWarning`; the check's warnings are not: each is a `Problem` that names its warning kind and gets the kind's level in the check, as [check-warnings.md](check-warnings.md) describes.
Both build warning categories go through Python's warning filters, so `PYTHONWARNINGS` can turn them into errors.
Python reads it before docspecsite can be imported, so a filter names the built-in base category and the module that issues the warning: `PYTHONWARNINGS=error::RuntimeWarning:docspecsite.build` stops the build at the first internal error, with its traceback (useful while working on docspecsite).
With `--strict`, the build sets `error` filters for both warning categories.
With the `sphinx` renderer, Sphinx's, MyST's and docutils' warnings become `DocspecsiteWarning`s, and an exception inside Sphinx is reported as an `InternalErrorWarning` and then fails the whole build ([site/sphinx.md](site/sphinx.md#errors-and-warnings)).

### Closed output pipe

> **Built.**

The CLI entry point (`docspecsite.cli`) catches a closed pipe on stdout (`BrokenPipeError`), stops writing, also on the final flush, and exits with the exit code the command computed, so `list` and `backlinks` into `head` print no traceback ([behavior/commands/](../behavior/commands/index.md#output-into-a-pipe-that-closes-early)).

## See also

> **Built.**

- [meta/versioning.md](../meta/versioning.md) — the rules this tool implements.
- [dev-environment.md](dev-environment.md) — working on docspecsite itself.
- [site/index.md](site/index.md) — how the site is built.
