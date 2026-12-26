---
title: The sphinx site renderer
summary: The default `sphinx` site renderer — Sphinx driven in-process with its configuration in code, MyST-Parser for plain-CommonMark docs, sphinx-autoapi for the code reference, the furo theme and docspecsite's own Sphinx extension — with its output layout, how it reports Sphinx's warnings and how it relies on upstream code.
layer: architecture
status: implemented
code: [docspecsite.sphinx.renderer, docspecsite.sphinx.site, docspecsite.sphinx.index_pages, docspecsite.sphinx.parser, docspecsite.sphinx.extension, docspecsite.sphinx.logs, docspecsite.sphinx.search]
milestone: first-release
priority: must
components: [site, code-reference]
tags: [rendering, tooling, sphinx]
related:
  - behavior/site.md
  - behavior/commands/build.md
  - behavior/configuration.md
  - scenarios/commands/build.md
  - architecture/code-reference.md
  - architecture/site/archive-pages.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
---

# The sphinx site renderer

The `sphinx` [site renderer](../glossary.md) drives Sphinx in-process with MyST-Parser, sphinx-autoapi, the furo theme and docspecsite's own Sphinx extension ([DSS-0009](../decisions/DSS-0009-sphinx-site-renderer.md), an [architecture decision record](../../meta/glossary.md#adr)).
It draws the latest doc pages, the index pages and the code reference on furo's full page.
Its version and diff pages are [archive pages](archive-pages.md) in a reduced layout: Sphinx renders a version's body and Contents, and the `sphinx` renderer's module `docspecsite.sphinx.archive` fills docspecsite's archive template around them and writes the file.
A diff page shows source text, highlighted with Pygments, and never goes through Sphinx.
It sits behind the renderer seam and takes everything it places from the build front's prepared input ([index.md](index.md)); where it relies on upstream code that is not a documented interface, three rules keep that safe ([Reliance on upstream code](#reliance-on-upstream-code)).
What the site shows is in [behavior/site.md](../../behavior/site.md).

## Requirements fulfilled

- [The site's name and the English words around the docs' text](../../behavior/site.md#navigation-and-indexes): [Sphinx application](#sphinx-application).
- [Links in old versions and their markers (DSR-11)](../../behavior/site.md#rendering): [Source tree](#source-tree).
- [What the `sphinx` renderer's site has besides the pages both renderers draw](../../behavior/site.md#renderers): [Search](#search), [Theme](#theme), [Output layout of the `sphinx` renderer](#output-layout-of-the-sphinx-renderer) and [Errors and warnings](#errors-and-warnings).
- [The full page: the site's name and the place of the version picker](../../behavior/site.md#archive-pages): [Extension](#extension) and [Page layout](#page-layout).
- [Warnings of the documentation tool, a failure inside it, and the pages counted](../../behavior/commands/build.md#what-the-build-does): [Errors and warnings](#errors-and-warnings).
- [A heading made only of punctuation](../../behavior/site.md#navigation-and-indexes): [Page layout](#page-layout).

## Building blocks

### Sphinx application

The `sphinx` renderer runs Sphinx in-process without a configuration directory, with the whole configuration given as overrides built in code; there is no `conf.py` in the checked repo.
The Sphinx project name is the site title the front gives ([behavior/site.md](../../behavior/site.md#navigation-and-indexes)).
The language is `en`, since docspecsite's own chrome text is English only.

### Sphinx build directory

Each build works in a new directory of its own in the system's temporary directory, which holds the generated source tree, the doctrees, Sphinx's environment and Sphinx's output, and removes it when the build ends.
The files of the site are staged from Sphinx's output into the front's staging directory before the directory is removed.
So two builds of one repo, also two that run at the same time, never share a build directory, and no build directory is in the checked repo: `.docspecsite-cache/` holds only caches ([index.md](index.md#incremental-builds)).
Sphinx starts from nothing in every build, so nothing of Sphinx's own state passes from one build to the next ([Ways not taken](#ways-not-taken)).
What a build takes from earlier builds is kept in the caches ([Cache of the `sphinx` renderer](archive-pages.md#cache-of-the-sphinx-renderer)), so removing a build directory removes no cache entry.

### Source tree

The `sphinx` renderer writes the latest docs at their paths and, with a versioned backend, each version whose body its cache does not hold at `<path>/v/<short-id>.md`, with Sphinx's `orphan` and `nosearch` front-matter fields added.
A version whose body the cache holds is no Sphinx source ([Archive pages](archive-pages.md#archive-pages)).
The doc's text is written as it is, so a line in the source tree is the same line in the doc.
Each of its links is resolved by `PageLinks` before Sphinx runs, so no resolver warning is issued inside Sphinx, and the `MystParser` subclass's renderer places the target and marker `PageLinks` gives it:

| Where the link is | Its target | What is placed | Warning |
| -- | -- | -- | -- |
| a latest doc | a doc | a relative link to the target's `.md` source in the tree, with its anchor, so MyST checks the link and the anchor against the target's own headings | MyST's, for an anchor the target does not have ([Errors and warnings](#errors-and-warnings)) |
| a version source | a doc | a plain reference to the URL of the target's page, with the slug as its anchor: the contemporary version, or the latest version with the marker of a newer doc | none |
| a latest doc or a version source | a redirect doc | as for a doc there, with the marker that the doc has moved | as for a doc there |
| a latest doc or a version source | a code element | a cross-reference that Sphinx's Python domain resolves against autoapi's objects, marked in a version source as current code; text marked as no longer existing when autoapi's objects do not hold it | for a missing element, in a latest doc |
| a latest doc or a version source, with code that cannot be loaded | a code element | text with the marker that the element no longer exists | as [docs-tooling.md](../docs-tooling.md#errors-and-warnings) says |
| a latest doc or a version source, with `--parts docs` | a code element | its text in code style, without a marker, as [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does) gives it for a docs-only build | none |
| a latest doc or a version source | a file that is not a doc, or a URL | a plain reference, so MyST makes no download copy of the file | none |
| a latest doc or a version source | not found | text with the marker that the target is not found | the resolver's, in a latest doc ([history.md](../history.md#version-aware-links)) |
| a docstring | a `code:` link | its source text; nothing is resolved ([DSR-34](../../behavior/code-reference.md#requirements)) | none |

A version source uses the URL of the target's page and the slug, which `check` validates and which every heading carries next to docutils' id ([Page layout](#page-layout)), for two reasons: the target version may come from the cache and then has no source in the tree, and a version's body must not depend on which other versions Sphinx parses in the same build.
When the front has loaded the code, the code files of the built revision are written into the Sphinx build directory for sphinx-autoapi.
Without loaded code (code that cannot be loaded), no code files are written and sphinx-autoapi is not run: the code reference is its entry page only.

### Parts

With `--parts code`, the source tree holds only the code reference's entry page and the code pages; the entry page is built at `reference/code/index.html` and also written as the root `index.html`, with its links relative to the root.
With `--parts docs`, sphinx-autoapi is not run, and `code:` links are text ([Source tree](#source-tree)).

### MyST

Plain CommonMark plus the plugins docspecsite uses (front matter, tables, heading anchors): MyST's own extra syntax (`%` comments, `+++` breaks, `(label)=` targets, `` {role}`…` `` roles, footnotes) is switched off, and heading anchors use mdit-py-plugins' own slug function, as `check` does.
A `MystParser` subclass makes a fence such as ```` ```{x} ```` a code block like any other fence.

### Extension

The extension, `docspecsite.sphinx`, is a package split by concern:

- front matter: each page's front matter comes from the prepared input, never from the generated files, which carry only the two fields that Sphinx reads ([Source tree](#source-tree));
- page chrome: status badges, components, tags, breadcrumb, redirect notice, the version picker as a collapsible list with the link to the diff against the previous version next to it, and the Related and Linked-from panels, made once from the prepared input and placed on furo's template blocks for a full page, in the order [behavior/site.md](../../behavior/site.md#archive-pages) gives, and in the archive template, with the old-version banner and the old-version marker in the title, for an [archive page](archive-pages.md);
- navigation: for each directory's `index.md`, the extension inserts hidden toctree nodes for its children itself, not as a directive fence, so every fence in a doc stays code;
- generated pages: tag and component index pages and the status board, from the shared index entries;
- archive pages, `docspecsite.sphinx.archive`: it takes the body and the Contents that Sphinx renders for each version it parses and stores them in the cache, fills the archive template around a version's body and Contents, from Sphinx or from the cache, or around a diff it highlights with Pygments, and writes each archive page's file itself, not through Sphinx's page writer ([Archive pages](archive-pages.md#archive-pages));
- `llms.txt`, the shared text, written at the end of the build;
- Mermaid stays docspecsite's own: a `mermaid` fence becomes a diagram, and the bundle that the image vendors is copied and loaded on pages with a diagram, archive pages too ([Ways not taken](#ways-not-taken));
- embedded images: an image embedded in a doc, also on a version page, points at the front's copy of the file at its own path, or at its web address when the site has no copy, so Sphinx collects nothing into `_images/` and gives no warning about it;
- links: each is placed by the `MystParser` subclass's renderer as the table under [Source tree](#source-tree) says.

### Theme

furo, with Sphinx's footer line that names the tools, `_sources/` and the copy-source link switched off.
The chrome of the full pages is built on furo's template blocks, and archive pages are styled by furo's stylesheet, so the theme is fixed.

### Code reference

sphinx-autoapi reads the code without importing it, docstrings are read as Markdown with MyST like the docs, and roles in them are resolved by Sphinx's Python domain: [code-reference.md](../code-reference.md#code-reference-of-the-sphinx-renderer).

### Search

Sphinx's search covers the latest doc pages and the code reference pages ([behavior/site.md](../../behavior/site.md#renderers)).
A diff page and a version page from the cache are never Sphinx sources, and the versions that Sphinx parses are kept, like the generated index pages, out of the whole search index, titles and file names included, since Sphinx's `nosearch` field alone would leave an entry with the page's file name in the index.
So the search index is the same file with and without the cache.

### Page layout

The elements of every page ([index.md](index.md#page-anatomy)) sit on furo's layout: a sidebar with the doc tree, the search box and the page's Contents, ¶ links on the headings, and the version picker as a collapsible list ([Extension](#extension)).
The site name in furo's sidebar and in its header for small screens links the home page, as [behavior/site.md](../../behavior/site.md#archive-pages) says.
Its version and diff pages are archive pages instead: the same elements under a top bar, in a reduced layout without furo's sidebar and search box ([archive-pages.md](archive-pages.md)).
On a latest page, a body link to a heading uses docutils' section id (`#don-t`) where it differs from the slug that `check` validates (`#dont`); in a version's body it keeps the slug ([Source tree](#source-tree)); the heading carries both ids, so both forms lead to it.
A heading made only of punctuation has only docutils' numbered id (such as `#id1`) and an empty slug, so `check` knows no anchor for it ([behavior/site.md](../../behavior/site.md#navigation-and-indexes)).

### Output layout of the `sphinx` renderer

```
site/
  index.html, <path>.html, <path>/v/<short-id>.html, <path>/v/<short-id>.diff.html,
  tags/<tag>.html, components/<c>.html, status.html, llms.txt      as for every renderer
  reference/code/<dotted path with "/" for ".">/index.html             code pages, packages and modules alike
  search.html  genindex.html  searchindex.js                         search and the general index
  _static/                                                           furo's and docspecsite's CSS and JS, the Mermaid bundle
```

`genindex.html` is kept as the site-wide index of code elements ([code-reference.md](../code-reference.md#code-reference-of-the-sphinx-renderer)).
A component whose name cannot be a file name gets no component page and no warning ([behavior/site.md](../../behavior/site.md#renderers)).
The doc paths these URLs reserve are listed in [index.md](index.md#output-layout).
A copied non-Markdown file under `docs/` whose path a generated file takes is left out with a warning, and the generated file is kept ([behavior/site.md](../../behavior/site.md#renderers)).

Nothing else of Sphinx's output is in the `RenderedSite` list, so nothing else reaches `--out`:

- the Python module index is switched off, so there is no `py-modindex.html`;
- `objects.inv` and `.buildinfo` stay in the Sphinx build directory, so they need no reserved path;
- autoapi's own root index page is not part of the site: the hand-written `docs/reference/code/index.md` is the code reference's entry page and lists the packages' pages.

## Concurrency and failure

### Errors and warnings

- What docspecsite finds before Sphinx runs stays local to its page ([index.md](index.md#build-front)): a version that is not valid UTF-8 or a doc at a reserved path is a page error, and the page is left out of the source tree.

- The `sphinx` renderer collects Sphinx's, MyST's and docutils' warnings during the Sphinx run and re-issues them as docspecsite build warnings (`DocspecsiteWarning`) after Sphinx returns, outside Sphinx's own exception handling, so `--strict` stops on the first one with the warning's own message, and `PYTHONWARNINGS` treats them like every other build warning ([docs-tooling.md](../docs-tooling.md#errors-and-warnings)).
  Sphinx's source location is mapped back to the doc under `docs/` or the code file it comes from, in the printed forms of [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does), and a path inside the Sphinx build directory is never printed.
  Warnings from version sources are dropped, since a build warns only for the latest version of a doc.
  So a build gives the same warnings whether a version comes from the cache or is parsed.

- A link to a doc whose latest page failed gets MyST's warning for a target that is not found, since that doc has no page in the source tree ([behavior/site.md](../../behavior/site.md#renderers)).

- An exception inside Sphinx fails the whole build, as [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does) says: it is first reported as an `InternalErrorWarning`, so `PYTHONWARNINGS` shows its traceback, then the build stops with its error line and leaves `--out` as it was.
  Under `--strict`, which would make that warning fatal, the error line wins.

- Sphinx runs whenever the build has a page to make, also when only index pages or only code pages are made, such as when every doc's page failed, so the status board and the tag pages are still written.

- The renderer counts the doc, version, diff, index and code pages, never search, the general index or Sphinx's own files.
  Its failed pages are those left out by a page-local error ([The renderer seam](index.md#the-renderer-seam)).

## Fixed in place and seams

- No Sphinx option is a setting: the page chrome, the link rewriting and the search filter rely on this configuration, and project-chosen options would be untested.
- The theme is fixed ([Theme](#theme)).

### Reliance on upstream code

The `sphinx` renderer uses the public extension points of Sphinx, MyST-Parser, sphinx-autoapi and furo where they exist.
Where none exists, it relies on private upstream code: code of another package that it calls, copies or overrides, and that the package does not document as an interface.
Three rules hold for every such place:

- the package is pinned to an exact version in `pyproject.toml`, besides the lock file that pins every dependency ([docs-tooling.md](../docs-tooling.md#dependencies)), so that code changes only when the pin does;
- a guard test compares the upstream code with the form the renderer was written against and fails when they differ, so a version update that changes it does not pass unseen;
- the place has a named fallback: another way to do the same job, written in the docstring or template comment of the code, which a version update switches to when the upstream code changes in a way the renderer cannot follow; no fallback runs in a build.

Overriding furo's templates is such reliance: the chrome of the full pages is built on furo's template blocks, which furo does not document as an interface, so furo is pinned exactly, a guard test compares furo's templates whose blocks the chrome fills or edits, and docspecsite's templates name their fallback.
This doc does not list the places: the list is in the code.
The guard tests are in `tests/test_sphinx_renderer.py`, and the docstring or template comment of the code that relies on a piece of upstream code names it and its fallback.

## Ways not taken

- **Sphinx's own incremental build**: it does not see changes to docspecsite's extension, and does not rewrite a doc when a doc it links to changes its headings (both seen in the spike, November 2026).
- **sphinxcontrib-mermaid**: it would be a new dependency that loads Mermaid its own way, while docspecsite's own bundle keeps the site working offline.

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](../decisions/DSS-0009-sphinx-site-renderer.md)

## See also

- [index.md](index.md) — the build front, the renderer seam and what both renderers share.
- [archive-pages.md](archive-pages.md) — the version and diff pages, and the `sphinx` renderer's cache.
- [code-reference.md](../code-reference.md) — the code reference, also on this renderer.
- [internal.md](internal.md) — the temporary renderer this one replaces.
