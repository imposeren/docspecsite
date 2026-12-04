---
title: How the site is built — the build front and its site renderers
summary: The design of `docspecsite build` around a renderer seam — one build front that prepares the input and writes the output, the site's output layout, parts, page anatomy and caches that every renderer shares, and the two site renderers, the default `sphinx` one and the temporary `internal` one.
layer: architecture
status: [implemented, changed]
milestone: first-release
priority: must
components: [site, code-reference]
tags: [rendering, tooling]
related:
  - scenarios/code-reference.md
  - behavior/site.md
  - behavior/commands/build.md
  - behavior/code-reference.md
  - behavior/configuration.md
  - scenarios/commands/build.md
  - architecture/docs-tooling.md
  - architecture/history.md
  - architecture/code-reference.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
code: [docspecsite.build, docspecsite.site_renderers, docspecsite.sitedocs, docspecsite.indexes, docspecsite.diskcache, docspecsite.urls]
---

# How the site is built — the build front and its site renderers

`docspecsite build` has one **build front** that reads the settings, loads the history, the docs, the code at the ref and the parts, and writes the result to `--out`.
Between those steps a **site renderer** turns the prepared input into the site's files ([DSS-0009](../decisions/DSS-0009-sphinx-site-renderer.md), an [architecture decision record](../../meta/glossary.md#adr)).
There are two site renderers: `sphinx`, the default, which drives Sphinx in-process with MyST-Parser, sphinx-autoapi, the furo theme and docspecsite's own Sphinx extension ([sphinx.md](sphinx.md)), and `internal`, the custom renderer of [DSS-0001](../decisions/DSS-0001-custom-per-doc-history-renderer.md), kept only for the migration ([internal.md](internal.md)).
The `sphinx` renderer draws the latest doc pages, the index pages and the code reference on furo's full page, and shows every version and diff page as an [archive page](archive-pages.md) in a reduced layout: Sphinx renders a version's body and Contents, and the `sphinx` renderer's `docspecsite.sphinx.archive` fills docspecsite's archive template around them and writes the file, so that those bodies can come from a cache of plain text.
A diff page shows source text, highlighted with Pygments, and never goes through Sphinx.
What the site shows is in [behavior/site.md](../../behavior/site.md); the history and link resolution are in [history.md](../history.md), statuses in [statuses.md](../statuses.md), and the code reference in [code-reference.md](../code-reference.md).

## Responsibilities and boundaries

- The build front owns everything a renderer must not decide twice: the backend and the ref, the loaded docs (`DocSet`) and history, the code at the ref, the parts, the version-aware link targets and markers, `--strict`, the output directory and the summary line.
- A site renderer only places that input on pages: it alone decides the page layout, the HTML, and which files the site gets at which output paths; the front writes exactly the files the renderer lists.
- The `internal` renderer is temporary: a later release removes it with the `renderer` setting, the `--renderer` option and the `toc-min-headings` setting, which only it reads; neither the seam's interface nor the build front changes then.
- Renderers from outside docspecsite are out of scope: there is no registration.

## Design

### Build front

> **Changed, not built yet.** The front picks no versioning backend: the history always comes from git.

```mermaid
flowchart LR
  cli["docspecsite.cli build"] --> front["build front (docspecsite.build)"]
  front --> input["prepared input:<br/>settings, history, DocSet,<br/>code at the ref, parts, links"]
  input --> choice{"renderer"}
  choice -- internal --> internal["internal renderer"]
  choice -- sphinx --> sphinx["sphinx renderer<br/>(docspecsite.sphinx)"]
  internal --> out["RenderedSite:<br/>file list + counts"]
  sphinx --> out
  out --> writer["SiteWriter + manifest → --out"]
```

The front is `SiteBuilder` in `docspecsite.build`.
It reads the settings, picks the versioning backend, resolves the ref, loads the docs, the history, the code at the ref (with the symlink rules and the "cannot load code" and package-name warnings of docspecsite's code layer) and the parts, follows the symlinks under `docs/` and in the code directories, leaves out doc versions that are not valid UTF-8, gathers the non-Markdown files under `docs/` to copy, and passes all of it to the renderer as one prepared input.
It keeps an error local to its page, and with `--strict` turns every build warning into an error, for both renderers: the front hands the renderer its page guard in the prepared input (typed in the seam as `PageAttempt`), which also tells whether the build is strict, and a renderer makes each page it writes itself through it, so the guard records the per-page errors and the failed pages.
A failure inside Sphinx fails the whole build ([Errors and warnings](sphinx.md#errors-and-warnings)).
The renderer returns a `RenderedSite`: the list of the site's files, each an output path with the file that holds it (one staged for this build, or a working-tree file under `docs/` that is copied as it is), which of them are pages, and the counts.
The front copies exactly that list to `--out` through `SiteWriter` and `.docspecsite-manifest`, so leftovers of an earlier build (also of the other renderer) are removed, a `--strict` build with an error writes nothing, and a build that stops in the middle leaves `--out` as it was.
It prints the summary line from the counts the renderer returns.

### The renderer seam

The seam is a small module, `docspecsite.site_renderers`.
It defines `SiteRenderer`, the prepared input, the type of the front's page guard (`PageAttempt`) and `RenderedSite`, and imports only the doc model and the shared modules whose objects the prepared input carries.
The renderer name type is defined with the settings that read it, in `docspecsite.config`, which the seam imports:

- `SiteRendererName`, the closed choice `internal` / `sphinx`, read from the `renderer` key of the `[site]` section by `ProjectConfig` and from `build --renderer` by `docspecsite.cli`: the option wins, then the setting, then the default `sphinx`.
  A wrong value of the `renderer` setting, an unknown key in `[site]` and a `site` key that is not a table are reported as [behavior/configuration.md](../../behavior/configuration.md#site) says; any other value of the option is a command-line error.
- `SiteRenderer`, the interface: one call that takes the prepared input and returns a `RenderedSite`.
- the two implementations, picked by name from a fixed mapping of names to import paths, which the front resolves at build time; no entry points.

The interface carries nothing only one renderer uses: each renderer's cache stays inside it, and a `RenderedSite` gives its page counts as an ordered list of labelled counts that the front prints as they come; the failed pages are those the front's page guard recorded.
Each renderer gives the counts labelled `rendered` and `from cache`, each for its own cache: the `internal` renderer counts as `from cache` the pages whose body its body cache held, the `sphinx` renderer the [archive pages](archive-pages.md) whose body [its cache](archive-pages.md#cache-of-the-sphinx-renderer) held ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does)).
The `sphinx` renderer counts the doc, version, diff, index and code pages, never search, the general index or Sphinx's own files; its failed pages are those left out by a page-local error ([Errors and warnings](sphinx.md#errors-and-warnings)).

**What the renderers share.** A renderer may import the seam, the doc model, the modules `check` also uses (among them `docspecsite.roles`, `docspecsite.coderef` and `docspecsite.config`), the shared modules below and the cache roots (`docspecsite.diskcache`); never `docspecsite.build`, the other renderer, or a module only the other renderer uses.
What both need is decided once, in modules of the front or of the doc model, and a renderer only places the result:

- the diff text of a diff page (the unified diff of two versions); each renderer marks it up its own way;
- which pages are versionless (the code reference's entry page);
- the target and marker of each link in each version (`Resolver` and `PageLinks` in `docspecsite.urls`): a renderer-neutral target, either a doc path with its version and anchor or the dotted path of a code element, plus the marker; each renderer maps the target to its own URL;
- the index entries and their grouping (tags, components, milestones, priorities, the status board) and the `llms.txt` text: `docspecsite.indexes` is split into this model part, which both renderers use, and the `internal` renderer's HTML part;
- the reserved paths of both renderers, in one list in `docspecsite.urls` ([Output layout](#output-layout));
- which non-Markdown files under `docs/` are copied, and how symlinks there are followed ([Output layout](#output-layout));
- the parts and which links cross them ([Parts](#parts));
- which inherited members are elements: the `inherited-members` setting of the `[code-reference]` section, read by `ProjectConfig`, which the prepared input carries; each renderer applies it to its own code reader ([code-reference.md](../code-reference.md#inherited-members));
- which code files are new or changed in the working tree with `--include-worktree`: the front finds them ([code-reference.md](../code-reference.md#code-at-the-built-revision)), and each renderer gives their pages no source links;
- the build result and its counts.

Only the `sphinx` renderer and its extension import Sphinx, MyST-Parser, sphinx-autoapi, astroid and furo; the front, the seam and the modules that `check`, `list` and `backlinks` use never do, so those commands do not load them.

## Output layout

The `internal` renderer's layout; the `sphinx` renderer keeps every path except the code pages and `assets/`, whose files go to `_static/`, and adds search and a general index ([sphinx.md](sphinx.md#output-layout-of-the-sphinx-renderer)).

```
site/
  index.html                       rendered docs/index.md
  <path>.html                      latest version of docs/<path>.md
  <path>/v/<short-id>.html         each version (latest included, for permalinks); not for a versionless backend
  <path>/v/<short-id>.diff.html    diff vs previous version (DSR-10)
  reference/code/<dotted.path>.html   code reference pages (latest code only, no /v/ versions)
  tags/<tag>.html  components/<c>.html  status.html     indexes (DSR-15)
  llms.txt                         machine listing (DSR-16)
  assets/                          one CSS file, minimal JS for the version picker, the Mermaid bundle
```

Some doc paths are **reserved**, because their page would take the URL of a generated page of either renderer: `status.md`, every doc under `tags/` and `components/`, every doc under `reference/code/` other than the entry page `reference/code/index.md`, and every doc under `<path>/v/` when `<path>.md` is a doc (where that doc's version and diff pages go); for the `sphinx` renderer also `search.md`, `genindex.md` and every doc under `_static/`.
One list in `docspecsite.urls` holds them, with the renderer each path belongs to: the build front applies the paths of the renderer in use, and `check` applies those of both, whatever the `renderer` setting, so switching renderers never turns a passing check into a failing build.
`check` reports a doc at a reserved path ([DSR-20](../../behavior/commands/check.md#requirements)); the build keeps the generated page and reports the doc's page as an error.

`SiteBuilder` copies the non-Markdown files under `docs/` (images and the like; doc templates are left out) into the site at their own path: from the tree of the built revision, or with `--include-worktree` from the working tree, where only the files git sees count.
A symlink there counts by what it leads to, whatever its name, which the builder finds by the rule for following a symlink ([history.md](../history.md#following-a-symlink)).
One that leads to another file arrives as that file, never as its link text, and one that leads to a directory as the non-Markdown files inside it, at their paths below the symlink, with the symlinks inside followed by the same rule ([DSR-39](../../behavior/doc-symlinks.md#other-files-under-docs)).
A symlink that leads to a doc is left out without a word, since `check` reports it; one that leads out of the repo or to nothing is left out with a warning ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does)).
The paths copied this way are the docs files the `Resolver` takes as found ([history.md](../history.md#version-aware-links)).
With the `sphinx` renderer, a copied file whose path a generated file takes is left out with a warning ([sphinx.md](sphinx.md#output-layout-of-the-sphinx-renderer)).

`site/.docspecsite-manifest` lists the files of the last build, so the next build removes only files it wrote itself.

### Parts

> **Changed, not built yet.** There are no link patterns yet: a link to a doc's Markdown file is always `<source-url>/blob/<commit>/docs/…`.

The site is built in parts ([DSR-35](../../behavior/site.md#rendering)): `docs` is everything above except `reference/code/`, and `code` is `reference/code/` (module pages and the entry page `reference/code/index.html`).
The build carries the set of parts it builds, and every link that crosses parts asks whether its target's part is in that set: the docs' resolver for `code:` links and the index entries of code modules (`llms.txt` lists docs only, [DSR-16](../../behavior/site.md#navigation-and-indexes)), the code pages for `Docs:` lines, "described in" lists, links to docs and the page chrome (breadcrumb, components, status badge).
A link into a part that is not built becomes text, or, from the code reference to a doc, a link to the doc's Markdown file through the backend's `file-link` pattern (with git by default `<source-url>/blob/<commit>/docs/…`).
A link to another file of a part that is not built (such as an image) is linked on the repository host like a file outside `docs/`, with no warning of its own; without a `source-url` it is plain text, and the one warning about the missing `source-url` applies as for any repo link ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does)).
A code-only build also writes the entry page as `index.html`, with its links relative to the root.
Since the entry page has no old versions, a link to it from an old version of a doc leads to its latest page with the "current code" marker, like an old version's `code:` link.
A build never reuses pages of an earlier build with other parts: a page's links depend on the parts, and the manifest leaves `--out` holding only what this build wrote.

## Page anatomy

Every page has these parts ([DSR-8](../../behavior/site.md#rendering), [DSR-14](../../behavior/site.md#navigation-and-indexes)):

- a breadcrumb, ending with the page itself, for both renderers;
- a title;
- status badges, one per status ([statuses](../statuses.md#statuses-and-status-notes));
- components and tags, linked to indexes;
- a version picker;
- the body;
- the related + backlinks panel.

Code pages also list their submodules.
Doc index pages list their children in their own `## Children` section.

With the `sphinx` renderer, these elements sit on furo's layout, and version and diff pages are archive pages in a reduced layout ([sphinx.md](sphinx.md#page-layout)); the `internal` renderer adds a generated Contents list to the body ([internal.md](internal.md#contents)).

**Old versions** ([DSR-9](../../behavior/site.md#rendering)): a full-width sticky red banner "⚠ OLD VERSION — <date>, <short-id> — this is NOT the current spec. → Latest version"; `<title>` prefixed with `[OLD]`; tinted page background.
**Redirect docs** ([DSR-12](../../behavior/site.md#rendering)): no automatic redirect.
A normal page with a prominent notice box ("Renamed / Moved / Merged / Split / Became a directory / Replaced by … / Removed"), links to the replacement doc(s), the reason, the doc's own body, and its version picker.
Links from other docs to a redirect doc are shown with a small "→ moved" marker.

## Incremental builds

> **Changed, not built yet.** There are no versioning backends or link patterns yet: the cache roots have no backend part, and a link to a repo file comes from `source-url` alone.

Both renderers take work of earlier builds from caches in `.docspecsite-cache/` (gitignored; inside the checked repo, so it persists between container runs), and no page of a build is stale because of them ([DSR-24](../../behavior/site.md#building)).
`.docspecsite-cache/` holds only these caches: the `sphinx` renderer's build directory is a temporary directory of the system, each build's own ([sphinx.md](sphinx.md#design)).
This section gives what every cache of the build shares, and the build front's front matter cache; the `internal` renderer's body cache is in [internal.md](internal.md#body-cache), the `sphinx` renderer's cache in [archive-pages.md](archive-pages.md#cache-of-the-sphinx-renderer).

The **build fingerprint** is a hash, computed once per build, of docspecsite's own files and of the installed versions of the libraries that parse and draw the pages of either renderer.
Every key and every cache root holds it, so an entry made by another version of any of them is never read.
A renderer's cache keys the body of a version by the version's content key from the backend — git's blob sha —, a hash of how each of the version's links is drawn, and the build fingerprint, plus whatever else decides that renderer's body.
How a link is drawn is its URL, its markers and, for a link drawn as text, the form of that text.
The URL of a link to a file or directory of the repo is the one that `source-url` and the backend's link patterns give ([behavior/configuration.md](../../behavior/configuration.md#settings)), so a change to those settings changes the key.
A diff page's body is kept by the content keys of its two versions, in the `internal` renderer's body cache and in the `sphinx` renderer's cache alike, so an unchanged pair is not diffed again.
The build front, which loads the docs for either renderer, keeps each version's front matter split from its body (the YAML text and the line where the body starts) by its content key in a cache root of its own, so a rebuild in which every page comes from the cache runs no markdown-it on doc text.
The YAML is still loaded.
The front matter cache, the `internal` renderer's body cache and the `sphinx` renderer's cache each have cache roots of their own, one per build fingerprint, set of built parts and versioning backend, so builds of different parts in turn do not throw away each other's entries: a build prunes the entries it did not use only in its own roots, and removes other roots only when they belong to another build fingerprint.
An entry is written whole (to a temporary file that is then renamed) and read into memory when it is looked up, so builds that run at the same time share the cache roots safely: another build's prune costs only a later miss.
Each cache is best-effort: a failing cache directory (read-only, full) only disables caching, and an entry that cannot be read or holds no valid value is computed again.

## Interfaces

- `docspecsite build --renderer internal|sphinx` and `[site] renderer` ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does), [behavior/configuration.md](../../behavior/configuration.md#site)).
- `SiteRenderer` in `docspecsite.site_renderers`: prepared input in, `RenderedSite` out.
- `[code-reference] inherited-members` ([behavior/configuration.md](../../behavior/configuration.md#code-reference)), which each renderer applies to its own code reader ([code-reference.md](../code-reference.md#inherited-members)).
- The public extension points of Sphinx, MyST-Parser, sphinx-autoapi and furo, and private upstream code where there is none ([sphinx.md](sphinx.md#reliance-on-upstream-code)).

## Operational notes

- **Tests.** Tests of the `internal` renderer's own output (flat code URLs, slug anchors, its body cache and its from-cache counts) run against it only and go with it; tests of behavior both share (exit codes, warnings, `--parts`, `--strict`, error lines) run against both.

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](../decisions/DSS-0009-sphinx-site-renderer.md)
- [DSS-0001 — Custom static renderer with per-doc git history](../decisions/DSS-0001-custom-per-doc-history-renderer.md) (superseded; the `internal` renderer)

## Children

- [sphinx.md](sphinx.md) — The default `sphinx` renderer: Sphinx in-process with MyST-Parser, sphinx-autoapi, furo and docspecsite's extension; its output layout, warnings and reliance on upstream code.
- [archive-pages.md](archive-pages.md) — The `sphinx` renderer's version and diff pages in a reduced layout of docspecsite's own, and the plain-text cache of their bodies.
- [internal.md](internal.md) — The temporary `internal` renderer: its pages, code reference pages, Contents list and body cache.

## See also

- [docs-tooling.md](../docs-tooling.md) — docspecsite's modules, dependencies, configuration and how the build reports errors and warnings.
- [history.md](../history.md) — the versions of each doc and version-aware links, which the build front loads.
- [code-reference.md](../code-reference.md) — the code reference both renderers draw.
- [behavior/site.md](../../behavior/site.md) — what the site shows, and its two renderers.
