---
title: How docspecsite works
summary: Overview of how docspecsite is built, with links to the docs of each part.
layer: architecture
status: [implemented, changed, specified]
code: [docspecsite]
milestone: first-release
priority: must
components: [docs-system, cli, checks, queries, site, code-reference, distribution]
tags: [docs, tooling, rendering, versioning, git, docker]
related:
  - scenarios/code-reference.md
  - behavior/requirements.md
  - behavior/docs-format.md
  - behavior/layers-and-doc-kinds.md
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
  - architecture/decisions/DSS-0013-site-packages-as-an-extra.md
  - architecture/decisions/DSS-0011-pydantic-settings-for-settings.md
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
This page is the overview: the repository, the dependencies, the modules, the configuration, the link check and how problems and errors are reported.
Each other part of the design has a doc of its own.

## Context and scope

The parts with a doc of their own:

- [history.md](history.md) — the versions of each doc, version-aware links, the working copy, and what a doc and a symlink under `docs/` are;
- [statuses.md](statuses.md) — statuses, status notes, titles and ADR IDs;
- [site/index.md](site/index.md) — the build front, the renderer seam, the output layout, page anatomy and incremental builds, with the `sphinx` and `internal` renderers;
- [code-reference.md](code-reference.md) — reading the code, the code reference and the code check;
- [check-warnings.md](check-warnings.md) — the check's warnings and their levels;
- [distribution.md](distribution.md) — the Docker image, the prek hook and how other repos use docspecsite.

## Requirements fulfilled

- [Settings come only from `docspecsite.toml`](../behavior/configuration.md#requirements) (DSR-32): [Configuration](#configuration).
- [Key names and where settings come from](../behavior/configuration.md#key-names-and-where-settings-come-from): [Configuration](#configuration).
- [What an invalid setting does](../behavior/configuration.md#what-an-invalid-setting-does): [Configuration](#configuration).
- [Problems in the settings](../behavior/commands/check.md#problems-in-the-settings): [Configuration](#configuration).
- [An unknown component in `code_components`](../behavior/configuration.md#settings): reported and left out in [Configuration](#configuration).
- [Each runtime dependency has a stated reason, and a new one is a recorded decision](../behavior/distribution.md#requirements) (DSR-23): [Dependencies](#dependencies).
- [Diagrams are drawn by a copy of the diagram library that the site holds](../behavior/site.md#building) (DSR-25): [Dependencies](#dependencies), Mermaid.

### Problems, errors and output

- [An error in `build` stays local to its page](../behavior/commands/build.md#what-the-build-does): [Errors and warnings](#errors-and-warnings).
- [Output into a pipe that closes early](../behavior/commands/index.md#output-into-a-pipe-that-closes-early): [Closed output pipe](#closed-output-pipe).

### Layers and doc kinds

- [Requirements (DSR-56)](../behavior/layers-and-doc-kinds.md#requirements): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).
- [The `[layers.<name>]` and `[doc_kinds.<name>]` tables](../behavior/layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).
- [The rule options](../behavior/layers-and-doc-kinds.md#the-rule-options): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options), the registry and the declared fields.
- [How a doc's rule set is worked out](../behavior/layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options), the resolver.
- [Kind conflicts](../behavior/layers-and-doc-kinds.md#kind-conflicts): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options), the resolver.
- [What each problem names](../behavior/layers-and-doc-kinds.md#what-each-problem-names): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options), the models of the `[layers.<name>]` and `[doc_kinds.<name>]` tables.
- [Built-in definitions](../behavior/layers-and-doc-kinds.md#built-in-definitions): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).
- [Rules that stay fixed](../behavior/layers-and-doc-kinds.md#rules-that-stay-fixed): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).
- [Problems from layers and doc kinds](../behavior/commands/check.md#problems-from-layers-and-doc-kinds): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).
- [Layers and doc kinds](../behavior/configuration.md#layers-and-doc-kinds): [Layers, doc kinds and rule options](#layers-doc-kinds-and-rule-options).

### Links

> **Changed, not built yet.** Only the links in docs are checked, and an anchor is not looked up in a Markdown file of the repo outside `docs/`.

- [Requirements](../behavior/commands/check.md#requirements) (DSR-20, DSR-51, DSR-59): [The link check](#the-link-check), [Listed outside files](#listed-outside-files) and [Problems and hints](#problems-and-hints).
- [What the check reports](../behavior/commands/check.md#what-the-check-reports): [The link check](#the-link-check) and [Problems and hints](#problems-and-hints).
- [Warnings](../behavior/commands/check.md#warnings): [Problems and hints](#problems-and-hints), the order.
- [Check](../behavior/configuration.md#check): [Listed outside files](#listed-outside-files).
- [Files outside docs](../behavior/commands/check.md#files-outside-docs): [Listed outside files](#listed-outside-files) and [The link check](#the-link-check).

## Building blocks

### Repository layout

- **`src/docspecsite/`**: the package, with one module per concern (see [Modules](#modules)), the `internal` renderer's Jinja templates in `templates/` and its CSS and JS in `static/`, and the `sphinx` renderer's extension, templates and static files in `sphinx/` ([site/sphinx.md](site/sphinx.md)).
- **`tests/`**: the pytest suite ([DSS-0004](decisions/DSS-0004-pytest-for-tests.md)); fixtures build throwaway docs trees and git repos.
- **`pyproject.toml`, `uv.lock`, `.python-version`**: the one uv project and its Python pin ([DSS-0002](decisions/DSS-0002-single-python-toolchain.md)); also the Ruff, Pyrefly and pytest settings.
- **`Dockerfile`**: the image other repos build for listing, building and serving, and the dev image ([distribution.md](distribution.md#docker-image)).
- **`compose.yaml`, `docker/docs-serve/`**: services for working on docspecsite itself ([dev-environment.md](dev-environment.md)).
- **`.pre-commit-hooks.yaml`**: the `docs-check` hook other repos use ([distribution.md](distribution.md#prek-hook)).
- **`docspecsite.toml`**: the settings for docspecsite's own docs ([behavior/configuration.md](../behavior/configuration.md)).

### Dependencies

Every runtime dependency is listed here with its reason, and a new one needs an ADR ([DSR-23](../behavior/distribution.md#requirements)).
The packages that only the `build` command needs, those that draw the site, are the extra `site` in `pyproject.toml` ([DSS-0013](decisions/DSS-0013-site-packages-as-an-extra.md)): `jinja2`, `sphinx`, `pygments`, `myst-parser`, `sphinx-autoapi`, `astroid` and `furo`.
The other commands never import them ([the renderer seam](site/index.md#the-renderer-seam)).

- Python: the version pinned in `.python-version`, installed by uv ([DSS-0002](decisions/DSS-0002-single-python-toolchain.md)).
- `markdown-it-py` + `mdit-py-plugins` (front matter, heading anchors, tables) — the Markdown parser behind `check`'s links, headings and status notes, and the `internal` renderer's Markdown → HTML ([DSR-3](../behavior/docs-format.md#requirements)).
  MyST-Parser builds on the same two, and its heading anchors use mdit-py-plugins' own slug function, so `check` and the site agree on anchors.
- `pyyaml` — front matter.
- `pydantic-settings` and `pydantic` — the settings of `docspecsite.toml` as typed models that the library reads from the file, with strict validation, unknown keys refused and one error per invalid setting with its path ([DSS-0011](decisions/DSS-0011-pydantic-settings-for-settings.md)).
  `pydantic-settings` brings `pydantic` v2 and `python-dotenv`.
- `jinja2` — the `internal` renderer's page templates (auto-escaping, loops and template inheritance without hand-written templating).
  Sphinx and furo use it too, and the `sphinx` renderer fills its archive template with it around the body and Contents that Sphinx renders, for the archive pages it writes itself ([site/archive-pages.md](site/archive-pages.md)).
- `sphinx` — the `sphinx` renderer's engine: pages, cross-references, Sphinx's Python roles in docstrings resolved by its Python domain ([DSR-34](../behavior/code-reference.md#requirements)), full-text search ([site/sphinx.md](site/sphinx.md)) ([DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md)); it brings docutils and its own small dependencies.
- `pygments` — the highlighter of Sphinx's code blocks, and a direct dependency with a lower bound only, since docspecsite uses only its public API: the `sphinx` renderer calls it itself for its diff pages, which show source text and never go through Sphinx ([site/archive-pages.md](site/archive-pages.md)).
- `myst-parser` — Markdown docs as Sphinx sources, with MyST's extra syntax switched off so docs stay plain CommonMark ([DSR-3](../behavior/docs-format.md#requirements)), and the Markdown of docstrings on the `sphinx` renderer's code pages ([site/sphinx.md](site/sphinx.md)).
- `sphinx-autoapi`, with `astroid` pinned — the code reference's pages from the code without importing it ([DSR-18](../behavior/code-reference.md#requirements)).
- `furo` — the `sphinx` renderer's theme: a sidebar with the doc tree and the page's Contents, a search box, light and dark modes; the chrome of the full pages is built on its template blocks, and its stylesheet also styles the archive pages.
- **Mermaid** — draws `mermaid` code blocks as diagrams in the browser ([DSR-25](../behavior/site.md#building)).
  Its bundle is downloaded at a pinned version with a sha256 check when the image is built, kept in the image outside `/repo`, and copied by docspecsite into `site/assets/` (the `internal` renderer) or `site/_static/` (the `sphinx` renderer), so the site works offline.
  The directory holding it is named by `DOCSPECSITE_VENDOR_DIR` ([Settings and limits](#settings-and-limits)).
  A static asset, not a Python dependency.
- `griffe` (the library-only `griffelib` distribution) — the code that `check --optional-checks code` looks up ([DSR-36](../behavior/commands/check.md#requirements)) and the `internal` renderer's code reference pages ([DSR-18](../behavior/code-reference.md#requirements)).
- stdlib `tomllib`, whose `TOMLDecodeError` is caught where the settings are read, `difflib` for diffs, `importlib.metadata` entry points for finding versioning backends, `subprocess` + the `git` CLI for the git backend ([DSS-0007](decisions/DSS-0007-git-command-line.md)).
- Development only: pytest, Ruff and Pyrefly ([quality-gate.md](quality-gate.md)).

### Modules

The package has one module per concern: the config file, the checks, the query commands, the versioning backends (with git and `none`), the history core works on, the site build and the code reference.
State that several functions share lives on classes instead of being passed from function to function:

- the project's settings: `ProjectConfig`, built from the settings models that pydantic-settings reads from the file; the settings base model, the machinery that turns validation errors into problems with a key path and the `RelativeGlob` type live in `docspecsite.settings`;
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

The build is split at a renderer seam ([site/index.md](site/index.md#the-renderer-seam)), and its parts live in these modules:

- The build front is `SiteBuilder` in `docspecsite.build`, writing through `SiteWriter`; its duties are in [site/index.md](site/index.md#build-front).
- `docspecsite.site_renderers` holds the `SiteRenderer` interface, the prepared input (`PreparedSite`) and `RenderedSite`.
- The build's docs in the prepared input, with the parts built, are `SiteDocs` in `docspecsite.sitedocs`.
- `docspecsite.config` reads the renderer setting.
- The index entries, their grouping and the `llms.txt` text are `SiteIndex` in `docspecsite.indexes`.
- The cache roots and the front's cache of front matter splits are in `docspecsite.diskcache`.
- The `internal` renderer is `InternalRenderer` in `docspecsite.internal_renderer`, with the modules only it uses (`pages`, `cache`, the index pages' HTML part `index_pages`, the code reference pages `code_pages`, its templates and static files).
- `docspecsite.coderef` holds only the code model (`Codebase` and its lookup), shared with `check`.
- The `sphinx` renderer with its Sphinx extension is the `docspecsite.sphinx` package.

What the seam and each renderer may import is in [site/index.md](site/index.md#the-renderer-seam).

### Configuration

Every command reads `docspecsite.toml` at the root of the checked repo ([DSR-32](../behavior/configuration.md#requirements)) from the working tree on disk, never through the version control: reading the settings stays a light step that needs no history, the versioning backend is chosen from it before any history is read ([versioning-backends.md](versioning-backends.md#start-of-every-command)), and an old ref is built with today's settings.
The settings say where the repo's code is (`code_dirs`), so docspecsite does not depend on how a project lays out or builds its code.
One matcher in `ProjectConfig` decides which directories are code directories, both for the working tree and for the files of a ref, so `check` and `build` find the same packages; `.` (the repo root) makes `build` extract the whole tree.
The settings are fields of pydantic models, and the root model, `ProjectConfigFile` (a pydantic-settings `BaseSettings` that extends `ProjectConfig`), reads `docspecsite.toml` through the library's TOML source, which `settings_customise_sources` makes its only settings source ([DSS-0011](decisions/DSS-0011-pydantic-settings-for-settings.md)).
A key is its field's name, in snake_case.
Every model validates strictly and refuses unknown keys.
Only the enum settings, declared with `Field(strict=False)` on their `StrEnum` type, accept their text values, since TOML can only give text.
The models of `[check.warnings]` are built from the registry of warning kinds ([check-warnings.md](check-warnings.md#settings)).
Where the root model is made, three errors that are not errors of the models are caught: a file that is not valid TOML, one that is not UTF-8 and one that cannot be read.
Each becomes one problem with no key path (a file that is not UTF-8 becomes the not-valid-TOML problem), and the errors of the models become problems with a dotted path.
Each command then treats them as [behavior/configuration.md](../behavior/configuration.md#what-an-invalid-setting-does) says: `check` stops after the problems, and the other commands stop on an invalid setting and warn about an unknown one.
`check` reads the file as `CheckProjectConfigFile`, which adds the `[check]` table (`CheckSettings`); `list`, `build` and `backlinks` use no `[check]` table, so they validate it as `ProjectConfigFile`, and a bad value there does not stop them.
When that validation fails only on unknown keys, they validate the file a second time with unknown keys ignored, warn about each unknown key and go on with the other settings.
`ProjectConfig` is the one owner of whether an id in the `code_components` setting is known: its check takes the component vocabulary and returns the known components of each key together with the unknown entries.
`check` reports the unknown entries on `docspecsite.toml`, `SiteBuilder` warns about them when it builds the `code` part, and `ProjectConfig`'s lookup of a module's components reads only the checked mapping, so no code page gets an unknown component (the problem: [behavior/configuration.md](../behavior/configuration.md#settings); the warning: [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).

### Layers, doc kinds and rule options

Every doc is checked and rendered by a rule set: the values of the rule options for that doc, worked out from its layer and the doc kinds its path matches.
The module `docspecsite.rules` holds the three parts that do this, which `ProjectConfig` ties to the settings.
The layers and doc kinds are declarative `[layers.<name>]` and `[doc_kinds.<name>]` tables in `docspecsite.toml` ([DSS-0012](decisions/DSS-0012-layers-and-doc-kinds-as-tables.md)).

- **The registry of rule options.**
  Each rule option is one registered object: its key, the pydantic type of its value and its method default, so a reader gets a `bool` or a list of names and not raw TOML.
  It has the same shape as the warning kinds' registry (`WarningKind` and `ExtraSetting` in `docspecsite.warning_kinds`) and the note kinds'.
  The registry is the one list of the [rule options](../behavior/layers-and-doc-kinds.md#the-rule-options), and an option's key is the name of its field in the models of those tables, in snake_case.
  The model of a layer table is built from the registry with pydantic's `create_model`, on the settings base model of `docspecsite.settings`: one optional field per option.
  The model of a doc kind table adds the keys `match` and `priority`.
  So an unknown key, a wrong type and a value outside the allowed ones are errors of the settings models, with no code of their own, and an option a table leaves out is unset, which the models' set of given fields tells apart from any value.
  The rules that span keys or tables are written with the models: an unknown layer in `related_owners` and a new kind without `match` ([what each problem names](../behavior/layers-and-doc-kinds.md#what-each-problem-names)).
  A rule set holds one value per registered option and is read by option.
- **The rule resolver (`RuleResolver`).**
  Given a doc's path relative to `docs/`, it works out the doc's layer, the doc kinds the path matches and the rule set they give.
  It is built once per run from the built-in definitions and the project's tables, both validated by the same models, and `ProjectConfig` holds it.
  It exists only for valid settings, so a command that stops on an invalid setting never reads docs without it.
  Without a file it is built from the built-in definitions alone, which gives the behavior of a project with no tables.
  The resolver keeps its answers by the doc's path, since the site asks once per version of a doc.
  It works the rule set out as [the behavior doc](../behavior/layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out) says.
  It also gives the defined layers in order, for the `layer` check and `llms.txt`, and the conflicts between kinds it met, for `check` to report as problems on `docspecsite.toml` ([kind conflicts](../behavior/layers-and-doc-kinds.md#kind-conflicts)).
  `check` reads the conflicts right after the docs are loaded, so the doc that a conflict names exists.
  An old version of a doc is read with the rule set of the path it had in that version and the current definitions.
- **The built-in definitions.**
  They are the method's layers and the `glossary` kind, as [built-in definitions](../behavior/layers-and-doc-kinds.md#built-in-definitions) gives them.
  They are data validated by the same models as a project's tables, so they cannot use anything a project's file cannot say.
  Whether they are Python data or a TOML file in the package is left to the builder.

The declared fields of the `fields` option are a model of their own, the field definition, with the key `type` and the optional `values` list.
The field model of a doc is built with `create_model` from the field definitions of the doc's rule set, one optional field per declared field: a text field is text, a text field with `values` is a `Literal` of those texts, and a date field accepts what the calendar-date test of `FrontMatterValidator` accepts ([DSS-0012](decisions/DSS-0012-layers-and-doc-kinds-as-tables.md#consequences)).
It ignores other keys, since the method allows a field nobody declared, and it validates strictly, so a number is not read as text.
A declared field may be left out but does not take `null`.
One model is built per distinct set of field definitions and kept for the run, so the docs of one kind share it.
Each error, a `null` value's included, becomes the same form of problem on the doc, named by the field.

Where the rule set is read:

- `DocStatus` and the status checks read `statuses`, `build_tracked`, `required_fields` and `front_matter` ([statuses.md](statuses.md#statuses-and-status-notes));
- `RelatedOwnersCheck` reads `related_owners`;
- the front-matter check validates declared fields with the field model built from `fields`;
- the title check, the text checks and `doc.size` read `body_checks` ([check-warnings.md](check-warnings.md#the-text-checks));
- `CodeLinkCheck` and the site's link resolver read `code_links`;
- the index check reads `index_entry`, next to the `index_must_list_drafts` setting of the `[check]` table;
- the `layer` check and the layer order of `llms.txt` read the resolver's layers;
- both renderers' page steps give a doc without front matter a page, when `front_matter` allows it.

The one resolver is built from the settings on disk, so a doc's own front matter cannot choose its rules and switch its checks off.
Adding an option is one registry entry and the code that reads it.
This is the seam for plugins: a separately installed package could register options and the `DocCheck`s that read them through entry points, as versioning backends are found ([DSS-0005](decisions/DSS-0005-entry-points-for-backends.md)).

The build fingerprint also holds the resolver's definitions as the build uses them, so a changed definition gives both renderers new cache roots ([site/index.md](site/index.md#incremental-builds)).

### The link check

> **Changed, not built yet.** `DocLinks` classifies the body links itself, `LinkCheck` takes only a `Doc`, and it does not look up an anchor in a Markdown file of the repo outside `docs/`.

One function in `docspecsite.links` classifies one link by its form, from the path of the linking file from the repo root and the link as written.
It has two callers:

- The **link element**, also in `docspecsite.links`, calls it for each link of one Markdown text.
  The element takes the file's path from the repo root, the parsed Markdown text and the line on which that text starts, so the text of a doc is not parsed a second time.
  `DocLinks` uses the element for the body of a doc and adds the links of the front matter.
- `PageLinks` in `docspecsite.urls` calls it for a single link of a doc version, old ones included.

`LinkCheck` in `docspecsite.check` looks up the local links and the [sibling links](history.md#links-to-sibling-repos), with the same code for a `Doc` and for the links of a text.
A problem on a doc keeps its path below `docs/`, as `Problem` holds it for a doc, and one on another file has the path from the repo root.
It reads the headings of each Markdown file that a link with an anchor names once per run, [whether the file is a doc or not](../behavior/commands/check.md#what-the-check-reports).
`CodeLinkCheck`, which looks up `code:` links, takes only docs.

### Listed outside files

> **Not built yet.**

`Checker` finds the [listed outside files](../behavior/commands/check.md#files-outside-docs) from the `files_outside_docs` globs of `CheckSettings`.
It splits off a leading front-matter block without parsing it, and runs `LinkCheck` on a link element of the rest.
It makes no `Doc` of such a file, so `DocSet`, the other checks and the other commands never see it.

- **The search** starts at the resolved repo root for each entry except `.`, and does not walk folders that the entry cannot match: `tools/**/*.md` never enters the `.venv` folder at the repo root.
  The entry `.` matches only the root folder, so it gives no file, and it is skipped before the search, which cannot take it.
- **An unreadable file** becomes a `Problem` on its path from the repo root, and the run goes on with the next file.

## Settings and limits

- **`docspecsite.toml`**: the project's settings, read into `ProjectConfig` ([Configuration](#configuration)).
  The keys and their defaults are in [behavior/configuration.md](../behavior/configuration.md).
  The `[layers]` and `[doc_kinds]` tables are in [behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md).
- **`DOCSPECSITE_VENDOR_DIR`**: the directory that holds the Mermaid bundle, which the build copies into the site; the image sets it, and without it diagrams are shown as source ([Dependencies](#dependencies)).

### Warning filters

- **`PYTHONWARNINGS`**: Python's warning filters, which apply to both categories of build warnings ([Errors and warnings](#errors-and-warnings)).

## Crosscutting concepts

### Problems and hints

> **Changed, not built yet.** `Problem` sorts a doc by its path below `docs/`.

`docspecsite.problems.Problem` holds a problem's location, its message and an optional hint, for every check, and prints itself in the forms of [DSR-51](../behavior/commands/check.md#requirements), with or without the hint line.
The message keeps one form per kind of problem, and how to fix the case goes into the hint.
Problems compare by their path from the repo root, for a doc too, so the report has [the order of the printed paths](../behavior/commands/check.md#warnings).

### Errors and warnings

Errors in `docspecsite build` stay local to the page they occur in ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).
An expected failure (a doc version that is not valid UTF-8, a doc at a reserved path) is an error line for that page.
Code that cannot be loaded is a warning instead, since it affects no single page: the code reference is built without modules, and `code:` links get the marker that the element no longer exists.
Any other exception is a bug in docspecsite: it is reported as a Python warning of category `docspecsite.InternalErrorWarning`, raised while the exception is being handled, so the warning carries the original traceback.
The build's own warnings (such as unresolvable links) are Python warnings of category `docspecsite.DocspecsiteWarning`; the check's warnings are not: each is a `Problem` that names its warning kind and gets the kind's level in the check, as [check-warnings.md](check-warnings.md) describes.
Both build warning categories go through Python's warning filters, so `PYTHONWARNINGS` can turn them into errors.
Python reads it before docspecsite can be imported, so a filter names the built-in base category and the module that issues the warning: `PYTHONWARNINGS=error::RuntimeWarning:docspecsite.build` stops the build at the first internal error, with its traceback (useful while working on docspecsite).
With `--strict`, the build sets `error` filters for both warning categories.
With the `sphinx` renderer, Sphinx's, MyST's and docutils' warnings become `DocspecsiteWarning`s, and an exception inside Sphinx is reported as an `InternalErrorWarning` and then fails the whole build ([site/sphinx.md](site/sphinx.md#errors-and-warnings)).

### Closed output pipe

The CLI entry point (`docspecsite.cli`) catches a closed pipe on stdout (`BrokenPipeError`), stops writing, also on the final flush, and exits with the exit code the command computed, so `list` and `backlinks` into `head` print no traceback ([behavior/commands/](../behavior/commands/index.md#output-into-a-pipe-that-closes-early)).

## See also

- [meta/versioning.md](../meta/versioning.md) — the rules this tool implements.
- [dev-environment.md](dev-environment.md) — working on docspecsite itself.
- [site/index.md](site/index.md) — how the site is built.
