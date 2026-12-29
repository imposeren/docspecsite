---
title: Site build
summary: The design of `docspecsite build` — the build front and the renderer seam, what every site renderer shares, and the docs of each renderer.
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
  - behavior/doc-symlinks.md
  - scenarios/commands/build.md
  - architecture/docs-tooling.md
  - architecture/history.md
  - architecture/code-reference.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
code: [docspecsite.build, docspecsite.site_renderers, docspecsite.sitedocs, docspecsite.indexes, docspecsite.diskcache, docspecsite.urls]
---

# Site build

`docspecsite build` has one **build front** that reads the settings, loads the history, the docs, the code at the ref and the parts, and writes the result to `--out`.
Between those steps a **site renderer** turns the prepared input into the site's files ([DSS-0009](../decisions/DSS-0009-sphinx-site-renderer.md), an [architecture decision record](../../meta/glossary.md#adr)).
What the site shows is in [behavior/site.md](../../behavior/site.md); the history and link resolution are in [history.md](../history.md), statuses in [statuses.md](../statuses.md), and the code reference in [code-reference.md](../code-reference.md).

## Context and scope

- The build front owns everything a renderer must not decide twice: the backend and the ref, the loaded docs (`DocSet`) and history, the code at the ref, the parts, the version-aware link targets and markers, `--strict`, the output directory and the summary line.
- A site renderer only places that input on pages: it alone decides the page layout, the HTML, and which files the site gets at which output paths; the front writes exactly the files the renderer lists.
- The `internal` renderer is temporary ([behavior/site.md](../../behavior/site.md#renderers)): when a later release removes it, neither the seam's interface nor the build front changes.
- Renderers from outside docspecsite are out of scope: there is no registration.

## Requirements fulfilled

- [Every version is a page, the code reference's entry page is versionless (DSR-7)](../../behavior/site.md#rendering): [What the renderers share](#the-renderer-seam).
- [Links in old versions (DSR-11)](../../behavior/site.md#rendering): resolved once for both renderers in `docspecsite.urls` ([The renderer seam](#the-renderer-seam)), as [history.md](../history.md#version-aware-links) says.
- [Page parts, the old-version warning and the redirect notice (DSR-8, DSR-9, DSR-12)](../../behavior/site.md#rendering) and [the page's navigation (DSR-14)](../../behavior/site.md#navigation-and-indexes): [Page anatomy](#page-anatomy).
- [Index pages, the status board and the listing for agents (DSR-15, DSR-16)](../../behavior/site.md#navigation-and-indexes): the index model of `docspecsite.indexes` ([The renderer seam](#the-renderer-seam)).
- [The choice of renderer](../../behavior/site.md#renderers), with [`build --renderer`](../../behavior/commands/build.md#what-the-build-does) and [the `renderer` setting](../../behavior/configuration.md#site): [The renderer seam](#the-renderer-seam).
- [A build without the packages that draw the site, page errors that stay local, `--strict`, the output directory and the summary line](../../behavior/commands/build.md#what-the-build-does): [Build front](#build-front).
- [Docs at the address of a generated page (DSR-20)](../../behavior/commands/check.md#requirements): [Output layout](#output-layout).
- [On the site](../../behavior/doc-symlinks.md#on-the-site): [Output layout](#output-layout).
- [The site in parts (DSR-35)](../../behavior/site.md#rendering): [Parts](#parts).
- [Static output (DSR-25)](../../behavior/site.md#building): [Build front](#build-front).
- [A page for a doc without a front-matter block](../../behavior/site.md#renderers): [What the renderers share](#the-renderer-seam).
- [No warning for a missing code element under `code_links = "unchecked"` (DSR-13)](../../behavior/code-reference.md#requirements): [What the renderers share](#the-renderer-seam).
- [A custom status's neutral badge (DSR-49)](../../behavior/status-notes.md#requirements): [Page anatomy](#page-anatomy).

### Not built yet in full

> **Changed, not built yet.** There are no versioning backends or link patterns yet: the history always comes from git.
> **Milestone:** `later`, `should`

- [No stale page (DSR-24)](../../behavior/site.md#building), and [the cache that only saves time](../../behavior/commands/build.md#what-the-build-does): [Incremental builds](#incremental-builds).
- [Links to the repo host follow link patterns (DSR-42)](../../behavior/versioning-backends.md#requirements): [Parts](#parts).

## Solution strategy

The front prepares one input, and the renderer behind the seam only places it, so that what both renderers show is decided once.
There are two site renderers: `sphinx`, the default, which drives Sphinx in-process with MyST-Parser, sphinx-autoapi, the furo theme and docspecsite's own Sphinx extension ([sphinx.md](sphinx.md)), and `internal`, the custom renderer of [DSS-0001](../decisions/DSS-0001-custom-per-doc-history-renderer.md), kept only for the migration ([internal.md](internal.md)).
The `sphinx` renderer shows every version and diff page as an [archive page](archive-pages.md), so that those bodies can come from a cache of plain text.

## Building blocks

### Build front

> **Changed, not built yet.** The front picks no versioning backend: the history always comes from git.
> **Milestone:** `later`, `should`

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
It reads the settings, picks the versioning backend and resolves the ref.
It loads the docs, the history, the code at the ref (with the warnings of docspecsite's code layer for code that cannot be loaded) and the parts.
It also follows the symlinks under `docs/`, leaves out doc versions that are not valid UTF-8 and gathers the non-Markdown files under `docs/` to copy.
The front passes all of this to the renderer as one prepared input.
It loads the renderer before it reads any doc's text, and a build without the [packages that draw the site](../docs-tooling.md#dependencies) stops at that point ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does)).
It keeps an error local to its page, and with `--strict` turns every build warning into an error, for both renderers.
To do this, the front hands the renderer its page guard in the prepared input, which also tells whether the build is strict.
A renderer makes each page it writes itself through the page guard, so the guard records the per-page errors and the failed pages.
A failure inside Sphinx fails the whole build ([Errors and warnings](sphinx.md#errors-and-warnings)).
The renderer returns a `RenderedSite`: the site's files, each an output path with the file that holds it (one staged for this build, or a working-tree file under `docs/` that is copied as it is), which of them are pages, and the counts.
The front copies exactly that list to `--out` through `SiteWriter` and `.docspecsite-manifest`, so leftovers of an earlier build (also of the other renderer) are removed, a `--strict` build with an error writes nothing, and a build that stops in the middle leaves `--out` as it was.
It prints the summary line from the counts the renderer returns.

### The renderer seam

The seam is a small module, `docspecsite.site_renderers`.
It defines `SiteRenderer`, the prepared input, the type of the front's page guard and `RenderedSite`, and imports only the doc model and the shared modules whose objects the prepared input carries.
The renderer name type is defined with the settings that read it, in `docspecsite.config`, which the seam imports:

- the renderer name, the closed choice `internal` / `sphinx`, read from the `renderer` key of the `[site]` section by `ProjectConfig` and from `build --renderer` by `docspecsite.cli`, which decide between them as [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does) says.
  `ProjectConfig` reports a wrong value of the setting and the other problems of the `[site]` section as [behavior/configuration.md](../../behavior/configuration.md#site) says.
  Any other value of the option is a command-line error in `docspecsite.cli`.
- `SiteRenderer`, the interface: one call that takes the prepared input and returns a `RenderedSite`.
- the two implementations, picked by name from a fixed list in the seam, with no entry points.

The interface carries nothing only one renderer uses: each renderer's cache stays inside it, and a `RenderedSite` gives its page counts as labelled counts that the front prints as they come; the failed pages are those the front's page guard recorded.
Each renderer gives two labelled counts, of the pages it drew and of those it took from its own cache: the `internal` renderer counts as taken from its cache the pages whose body its body cache held, the `sphinx` renderer the [archive pages](archive-pages.md) whose body [its cache](archive-pages.md#cache-of-the-sphinx-renderer) held ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does)).
Which pages the `sphinx` renderer counts and which it counts as failed is in [Errors and warnings](sphinx.md#errors-and-warnings).

**What the renderers share.** A renderer may import the seam, the doc model, the modules `check` also uses (among them `docspecsite.roles`, `docspecsite.coderef` and `docspecsite.config`), the shared modules below and the cache roots (`docspecsite.diskcache`); never `docspecsite.build`, the other renderer, or a module only the other renderer uses.
What both need is decided once, in modules of the front or of the doc model, and a renderer only places the result:

- the diff text of a diff page (the unified diff of two versions); each renderer marks it up its own way;
- which pages are versionless (the code reference's entry page);
- the target and marker of each link in each version (`Resolver` and `PageLinks` in `docspecsite.urls`): a renderer-neutral target, either a doc path with its version and anchor or the dotted path of a code element, plus the marker; each renderer maps the target to its own URL.
  The `Resolver` reads the `code_links` option of the linking doc's rule set to decide whether a link to a missing code element gives a warning ([behavior/code-reference.md](../../behavior/code-reference.md#requirements));
- the page and title of a doc without a front-matter block, which a rule set with `front_matter` `"optional"` allows: the doc gets a page in both renderers, titled by its first level-1 heading or its file name, and the generated indexes leave it out, since it has no fields;
- the index entries and their grouping (tags, components, milestones, priorities, the status board) and the `llms.txt` text: `docspecsite.indexes` is split into this model part, which both renderers use, and the `internal` renderer's HTML part;
- the reserved paths of both renderers, in one list in `docspecsite.urls` ([Output layout](#output-layout));
- which non-Markdown files under `docs/` are copied, and how symlinks there are followed ([Output layout](#output-layout));
- the parts and which links cross them ([Parts](#parts));
- which inherited members are elements: the `inherited_members` setting, which the prepared input carries and each renderer applies to its own code reader ([code-reference.md](../code-reference.md#inherited-members));
- which code files are new or changed in the working tree with `--include-worktree`: the front finds them ([code-reference.md](../code-reference.md#code-at-the-built-revision)), and each renderer gives their pages no source links;
- the build result and its counts.

Only the `sphinx` renderer and its extension import Sphinx, MyST-Parser, sphinx-autoapi, astroid, furo and Pygments.
Only the two renderers import Jinja.
The front, the seam and the modules used by `check`, `list` and `backlinks` import no package of the `site` extra ([Dependencies](../docs-tooling.md#dependencies)), so those commands work without it, and a test guards this.

### Output layout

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
It follows each symlink there by the shared rule ([history.md](../history.md#following-a-symlink)), and copies the file or leaves the symlink out ([DSR-39](../../behavior/doc-symlinks.md#on-the-site)).
The paths copied this way are the docs files the `Resolver` takes as found ([history.md](../history.md#version-aware-links)).
With the `sphinx` renderer, a copied file whose path a generated file takes is left out ([sphinx.md](sphinx.md#output-layout-of-the-sphinx-renderer)).

`site/.docspecsite-manifest` lists the files of the last build, so the next build removes only files it wrote itself.

### Parts

> **Changed, not built yet.** There are no link patterns yet: a link to a doc's Markdown file is always `<source_url>/blob/<commit>/docs/…`.
> **Milestone:** `later`, `should`

The site is built in parts ([DSR-35](../../behavior/site.md#rendering)): `docs` is everything in the output layout except `reference/code/`, and `code` is `reference/code/` (module pages and the entry page `reference/code/index.html`).
The build carries the set of parts it builds, and every link that crosses parts asks whether its target's part is in that set: the docs' resolver for `code:` links and the index entries of code modules, the code pages for `Docs:` lines, the lists of docs that describe a module, links to docs and the page chrome (breadcrumb, components, status badge).
A link into a part that is not built is drawn as [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does) says: from the code reference to a doc, through the backend's `file_link` pattern; to another file of that part, as a link to a repo file outside `docs/`, with no warning of its own.
A code-only build also writes the entry page as `index.html`, with its links relative to the root.
Since the entry page has no old versions, a link to it from an old version of a doc leads to its latest page with the marker that it shows the current code, like an old version's `code:` link.
A build never reuses pages of an earlier build with other parts: a page's links depend on the parts, and the manifest leaves `--out` holding only what this build wrote.

### Page anatomy

Every page has the parts that [DSR-8, DSR-9 and DSR-12](../../behavior/site.md#rendering) and [DSR-14](../../behavior/site.md#navigation-and-indexes) give it, its status badges as [statuses.md](../statuses.md#statuses-and-status-notes) computes them.
Each renderer's style sheet has a `.status-<name>` colour for each method status and one neutral colour for any other, such as a custom status ([DSR-49](../../behavior/status-notes.md#requirements)).
Both renderers make these parts from the prepared input, so they hold the same values.
The layout around them is each renderer's own.
No renderer writes an automatic redirect for a redirect doc ([DSR-12](../../behavior/site.md#rendering)).

With the `sphinx` renderer, these elements sit on furo's layout, and version and diff pages are archive pages in a reduced layout ([sphinx.md](sphinx.md#page-layout)); the `internal` renderer adds a generated Contents list to the body ([internal.md](internal.md#contents)).

### Incremental builds

> **Changed, not built yet.** There are no versioning backends or link patterns yet: the cache roots have no backend part, and a link to a repo file comes from `source_url` alone.
> **Milestone:** `later`, `should`

Both renderers take work of earlier builds from caches in `.docspecsite-cache/` (gitignored; inside the checked repo, so it persists between container runs), and no page of a build is stale because of them ([DSR-24](../../behavior/site.md#building)).
`.docspecsite-cache/` holds only these caches: the `sphinx` renderer's build directory is a temporary directory of the system, each build's own ([sphinx.md](sphinx.md#sphinx-build-directory)).
This section gives what every cache of the build shares, and the build front's front matter cache; the `internal` renderer's body cache is in [internal.md](internal.md#body-cache), the `sphinx` renderer's cache in [archive-pages.md](archive-pages.md#cache-of-the-sphinx-renderer).

The **build fingerprint** is a hash, computed once per build, of docspecsite's own files, of the installed versions of the libraries that parse and draw the pages of either renderer, and of the resolver's layer and kind definitions as the build uses them ([docs-tooling.md](../docs-tooling.md#layers-doc-kinds-and-rule-options)).
So a changed layer or doc kind definition gives both renderers new cache roots, and no page is stale because of a cache.
Every key and every cache root holds it, so an entry made by another version of any of them is never read.
A renderer's cache keys the body of a version by the version's content key from the backend — git's blob sha —, a hash of how each of the version's links is drawn, and the build fingerprint, plus whatever else decides that renderer's body.
How a link is drawn is its URL, its markers and, for a link drawn as text, the form of that text.
The URL of a link to a file or directory of the repo is the one that `source_url` and the backend's link patterns give ([behavior/configuration.md](../../behavior/configuration.md#settings)), so a change to those settings changes the key.
A diff page's body is kept by the content keys of its two versions, in the `internal` renderer's body cache and in the `sphinx` renderer's cache alike, so an unchanged pair is not diffed again.
The build front, which loads the docs for either renderer, keeps each version's front matter split from its body (the YAML text and the line where the body starts) by its content key in a cache root of its own, so a rebuild in which every page comes from the cache runs no markdown-it on doc text.
The YAML is still loaded.
The front matter cache, the `internal` renderer's body cache and the `sphinx` renderer's cache each have cache roots of their own, one per build fingerprint, set of built parts and versioning backend, so builds of different parts in turn do not throw away each other's entries: a build prunes the entries it did not use only in its own roots, and removes other roots only when they belong to another build fingerprint.
An entry is written whole (to a temporary file that is then renamed) and read into memory when it is looked up, so builds that run at the same time share the cache roots safely: another build's prune costs only a later miss.
Each cache is best-effort: a failing cache directory (read-only, full) only disables caching, and an entry that cannot be read or holds no valid value is computed again.

## Settings and limits

- **`[site] renderer` and `build --renderer`**: read by `ProjectConfig` and `docspecsite.cli`, and resolved into the renderer name of the prepared input ([The renderer seam](#the-renderer-seam)).
- **`[code_reference] inherited_members`** ([behavior/configuration.md](../../behavior/configuration.md#code-reference)): read by `ProjectConfig`, carried in the prepared input, applied by each renderer's code reader ([The renderer seam](#the-renderer-seam)).
- **`source_url`**: part of how a link is drawn, so part of every cache key ([Incremental builds](#incremental-builds)).
- **`[sibling_repos]`**: the same, for links to sibling repos ([history.md](../history.md#links-to-sibling-repos)).
- **`toc_min_headings`**: read only by the `internal` renderer, for its Contents list and its body cache key ([internal.md](internal.md#contents)), never by the `sphinx` renderer.
- **`--parts`, `--strict` and `--include-worktree`**: read by the build front and carried in the prepared input ([Build front](#build-front), [Parts](#parts)).

### Settings not built yet

> **Changed, not built yet.** There are no versioning backends or link patterns yet: a link to a repo file comes from `source_url` alone.
> **Milestone:** `later`, `should`

- **The backend's link patterns**: part of how a link is drawn, so part of every cache key ([Incremental builds](#incremental-builds)).

## Interfaces

- `docspecsite build --renderer internal|sphinx` and `[site] renderer` ([behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does), [behavior/configuration.md](../../behavior/configuration.md#site)).
- `SiteRenderer` in `docspecsite.site_renderers`: prepared input in, `RenderedSite` out.
- The public extension points of Sphinx, MyST-Parser, sphinx-autoapi and furo, and private upstream code where there is none ([sphinx.md](sphinx.md#reliance-on-upstream-code)).

## Operational notes

- **Tests.** Tests of the `internal` renderer's own output (flat code URLs, slug anchors, its body cache and its from-cache counts) run against it only and go with it; tests of behavior both share (exit codes, warnings, `--parts`, `--strict`, error lines) run against both.

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](../decisions/DSS-0009-sphinx-site-renderer.md)
- [DSS-0001 — Custom static renderer with per-doc git history](../decisions/DSS-0001-custom-per-doc-history-renderer.md) (superseded; the `internal` renderer)

## Docs in this folder

- [The sphinx site renderer](sphinx.md) — The default `sphinx` renderer and how docspecsite drives Sphinx to draw the site.
- [Archive pages and the cache of the sphinx renderer](archive-pages.md) — How the `sphinx` renderer draws the version and diff pages, and what it caches for them.
- [The internal site renderer](internal.md) — The temporary `internal` renderer, kept for the migration to Sphinx.

## See also

- [docs-tooling.md](../docs-tooling.md) — docspecsite's modules, dependencies, configuration and how the build reports errors and warnings.
- [history.md](../history.md) — the versions of each doc and version-aware links, which the build front loads.
- [code-reference.md](../code-reference.md) — the code reference both renderers draw.
- [behavior/site.md](../../behavior/site.md) — what the site shows, and its two renderers.
