---
title: Archive pages and the cache of the sphinx renderer
summary: How the `sphinx` renderer shows every version and diff page as an archive page in a reduced layout from docspecsite's own template, with Sphinx rendering a version's body and Contents and the renderer writing the page, so that bodies and Contents can come from a cache that holds plain HTML text and never anything whose loading runs code.
layer: architecture
status: implemented
code: [docspecsite.sphinx.archive]
milestone: first-release
priority: must
components: [site]
tags: [rendering, cache, versions, diffs]
related:
  - behavior/site.md
  - behavior/commands/build.md
  - scenarios/commands/build.md
  - architecture/site/sphinx.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
---

# Archive pages and the cache of the sphinx renderer

Every page under `/v/` of the `sphinx` [site renderer](../glossary.md)'s site is an **archive page**: the page of each version, the latest version's own `/v/` page included, and each diff page.
An archive page has a reduced layout from docspecsite's own Jinja template, the archive template, in place of furo's page.
Sphinx renders a version's body and Contents as it renders a latest page, and the `sphinx` renderer, in its module `docspecsite.sphinx.archive`, fills the archive template around them and writes the file itself, not through Sphinx's page writer.
The latest doc pages, the index pages, the status board and the code pages keep furo's full layout.
The `internal` renderer has no part in archive pages.

## Requirements fulfilled

- [What an archive page shows and leaves out, and how it looks](../../behavior/site.md#archive-pages): [Archive pages](#archive-pages).
- [The old-version warning and the old-version marker in the title (DSR-9)](../../behavior/site.md#rendering): [Archive pages](#archive-pages), from the page parts of [index.md](index.md#page-anatomy).
- [A page with a part from the cache is the same page as one drawn without it, and the count of pages taken from the cache](../../behavior/commands/build.md#what-the-build-does): [Cache of the `sphinx` renderer](#cache-of-the-sphinx-renderer).

## Solution strategy

The reason for archive pages is the cache: a full page needs what Sphinx collects from a parsed document, which a build cannot safely take from an earlier one, while an archive page needs only a body and a Contents list, which are text ([Cache of the `sphinx` renderer](#cache-of-the-sphinx-renderer)).

## Building blocks

### Archive pages

**Anatomy.** The archive template places the parts of an archive page in the order [behavior/site.md](../../behavior/site.md#archive-pages) gives, the redirect notice of a redirect doc's version included, from what docspecsite gives it:

- the site name in the top bar is the Sphinx project name, and leads to the root `index.html`;
- the old-version banner and the old-version marker in the title are those of every page ([index.md](index.md#page-anatomy));
- the title is the body's first heading, lifted out of the body with its ids and ¶ link, and a version without one gets its front-matter `title` (else its path) as a plain heading;
- the version picker is the same collapsible list as on a full page;
- the Contents is a plain list taken from the table of contents that Sphinx makes for the page: the headings nested under the title, then any other top-level heading, since the first heading is the title.

A diff page has the chrome of the version it is for, the newer of its two.
The Contents of an archive page lists the version's headings whatever their number: the `sphinx` renderer does not read the `toc-min-headings` setting.

**Look.** The archive template loads the stylesheets a full page loads from `_static/` (furo's, Sphinx's highlighting styles and docspecsite's own), in the same order and form as a full page, so fonts, colours and code highlighting match the full pages.
It loads none of furo's scripts: the template has none of the elements those scripts work on ([Ways not taken](#ways-not-taken)).
Without the script of the theme toggle, furo's stylesheet follows the system's light or dark setting ([furo's theme styles at 2025.12.19](https://github.com/pradyunsg/furo/blob/2025.12.19/src/furo/assets/styles/base/_theme.sass), checked 2026-12-01).

**Version pages.** The `sphinx` renderer writes every version's page from the archive template; only where the body and the Contents come from depends on the cache:

- on a miss, the version is a source in the tree, and Sphinx parses it as it parses a latest doc, so its body has the same heading ids, highlighting, Mermaid diagrams and link markers.
  The extension takes the body and the Contents that Sphinx made for the page through a documented Sphinx extension point ([Sphinx's event reference at v9.2.0](https://github.com/sphinx-doc/sphinx/blob/v9.2.0/doc/extdev/event_callbacks.rst), checked 2026-12-01), and `docspecsite.sphinx.archive` stores them in the cache.
  The page that Sphinx itself writes for the version stays in the Sphinx build directory and is no file of the site;
- on a hit, the version is no source: the body and the Contents that Sphinx rendered in an earlier build come from the cache, and Sphinx does not parse the version again.

**Diff pages** never go through Sphinx: a diff shows the source text of two versions, so Sphinx has nothing to render.
The `sphinx` renderer's `docspecsite.sphinx.archive` takes the diff text from the shared modules ([What the renderers share](index.md#the-renderer-seam)), highlights it with Pygments' `diff` lexer into the markup of a Sphinx code block, so the highlighting styles of the full pages apply, and writes the page from the archive template.

**One writer.** The archive template reads only what docspecsite gives it: the chrome, made from the prepared input, and the body and the Contents.
`docspecsite.sphinx.archive` fills it with Jinja for every archive page, a version on a hit and on a miss and a diff alike, so nothing of Sphinx's templates or page context reaches an archive page except the body and the Contents that Sphinx rendered.
It makes each of these pages through the front's page guard and lists them in the `RenderedSite` like every page.

### Cache of the `sphinx` renderer

A `sphinx` build takes work of earlier builds from two caches: the build front's front matter cache, which serves either renderer ([index.md](index.md#incremental-builds)), and the `sphinx` renderer's own cache, which this section describes.
The `sphinx` renderer's cache keeps the middle of each [archive page](#archive-pages) between builds: for a version page, the body that Sphinx wrote for the version and its Contents; for a diff page, the diff of the page's two versions as the highlighted block the page shows.
Everything else is made in every build: the latest doc pages, each parsed again; the index pages, the status board, the code pages, `llms.txt`, and the page around a cached body, so its banner, version picker and panels are always current.

**Hits and misses.** Before Sphinx runs, the `sphinx` renderer looks up every version and every diff in the cache.
A version it finds needs no Sphinx; one it does not find is parsed by Sphinx, and its body and Contents are then stored ([Archive pages](#archive-pages)).
For a diff, on a miss `docspecsite.sphinx.archive` takes the diff text from the shared modules ([What the renderers share](index.md#the-renderer-seam)) and highlights it; on a hit it does neither.
An archive page with its body from the cache is the same file as the one a build without the cache writes ([DSR-24](../../behavior/site.md#building)): the `sphinx` renderer writes the page the same way on a hit and on a miss, and the key covers everything that decides the body and the Contents (below).

**Entries.** An entry is HTML, stored as plain text and read back as text: the body, and for a version also its Contents and whether its body has a Mermaid diagram, so a page from the cache loads the diagram script exactly when the page Sphinx made does.
So it is text, never code: a build runs nothing it reads from the cache, and an entry can put on a page only HTML, as a doc's own text can.
Between builds the `sphinx` renderer keeps nothing in a format whose loading can run code, such as Python's `pickle`.
That rule decides what the cache can hold: the finished HTML of the archive pages, while the full pages are parsed in every build ([Ways not taken](#ways-not-taken)).

**Key and place.** The build fingerprint an entry is valid for and the rules of the cache roots are in [index.md](index.md#incremental-builds).
The `sphinx` renderer's cache keys the body and Contents of a version by what every renderer's cache keys a version's body by ([index.md](index.md#incremental-builds)): the version's content key, a hash of how each of its links is drawn, and the build fingerprint; and also by the doc's path, and, for a version with a link to a code element, by a fingerprint of the code files the build reads and of the `inherited-members` setting.
Why is in the list below.
A key covers everything that decides its entry:

- a diff body comes from the texts of the two versions alone, its markup from docspecsite and the installed libraries, and no setting reaches either;
- a version's body and Contents come from the version's text, from how each of its links is drawn, which `PageLinks` decides before Sphinx runs, and from docspecsite and the installed libraries;
- they also come from the version's place in the site: Sphinx resolves paths in the body (an image, an included file, a download) and draws a code link relative to the page, so the key holds the doc's path, and one text at two folder depths (a doc moved to another folder) gets two entries;
- a link to a code element is the exception: Sphinx's Python domain decides where it leads, and whether it gets the marker that the element no longer exists, only once Sphinx has read the code, after the lookup in the cache.
  So the key of a version with such a link also holds a fingerprint of the code reference: the code files that the build reads and the `inherited-members` setting.
  Any change to the code then parses those versions again; versions without a link to a code element are not affected.

When another input comes to change a body or a Contents, it must be added to the key.
Builds share the cache, also two builds that run at the same time, while each build's Sphinx build directory is its own temporary directory outside `.docspecsite-cache/` ([sphinx.md](sphinx.md#sphinx-build-directory)); how the shared cache roots stay safe is in [index.md](index.md#incremental-builds).

## Ways not taken

- **Loading furo's scripts on archive pages**: reading the theme that a reader chose on a full page, which furo's script keeps in the browser, would be one more reliance on private upstream code ([sphinx.md](sphinx.md#reliance-on-upstream-code)).
- **Caching full pages**: Sphinx can keep a parsed document between builds only as a pickled doctree ([Sphinx's build environment at v9.2.0](https://github.com/sphinx-doc/sphinx/blob/v9.2.0/sphinx/environment/__init__.py), checked 2026-12-01), and a page in furo's full layout needs that document, for the sidebar's Contents and the doc tree around it.

## Operational notes

- **The cache changes no page.** A test builds a repo with versions twice with the `sphinx` renderer, first without and then with a filled cache, and fails when a page or the search index differs between the two sites, or when the two builds give different warnings.
  The repo holds one text with a `code:` link at two folder depths, so a cached body with code links drawn for the other depth fails the test ([Cache of the `sphinx` renderer](#cache-of-the-sphinx-renderer)).

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](../decisions/DSS-0009-sphinx-site-renderer.md)

## See also

- [sphinx.md](sphinx.md) — the `sphinx` renderer that writes these pages, and its full pages.
- [index.md](index.md) — the build front, the renderer seam and the caches every renderer shares.
- [behavior/site.md](../../behavior/site.md#archive-pages) — what a reader sees on an archive page.
