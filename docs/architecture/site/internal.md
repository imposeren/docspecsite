---
title: The internal site renderer
summary: The temporary `internal` site renderer, the custom renderer of DSS-0001 kept only for the migration to Sphinx — its pages and links with markdown-it-py and Jinja, its own code reference pages, its generated Contents list and its body cache.
layer: architecture
status: deprecated
code: [docspecsite.internal_renderer, docspecsite.pages, docspecsite.cache, docspecsite.index_pages, docspecsite.code_pages]
milestone: first-release
priority: must
components: [site, code-reference]
tags: [rendering, tooling]
related:
  - behavior/site.md
  - behavior/code-reference.md
  - architecture/code-reference.md
  - architecture/decisions/DSS-0001-custom-per-doc-history-renderer.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
---

# The internal site renderer

The [`sphinx` renderer](sphinx.md) replaces the `internal` renderer, and this doc may not describe everything the `internal` renderer does.

The `internal` renderer is the custom renderer of [DSS-0001](../decisions/DSS-0001-custom-per-doc-history-renderer.md) (an [architecture decision record](../../meta/glossary.md#adr)), kept behind the renderer seam only for the migration to the `sphinx` renderer, which [DSS-0009](../decisions/DSS-0009-sphinx-site-renderer.md) chose, and removed later as [behavior/site.md](../../behavior/site.md#renderers) says.
Until then it stays as it is: new behavior of the site is built in the `sphinx` renderer only.
The one exception is which of a module's names its code pages show: `Codebase` chooses them for both renderers ([code-reference.md](../code-reference.md#the-code-check)).
This doc holds what is specific to it; what both renderers share (the build front, the output layout, the page anatomy, the caches' keys and roots) is in [index.md](index.md), and the `sphinx` renderer's site in [sphinx.md](sphinx.md) and [archive-pages.md](archive-pages.md).

## Requirements fulfilled

- [The generated Contents list (`toc_min_headings`)](../../behavior/configuration.md#settings): [Contents](#contents).
- [What a code page shows, its links and the note on an inherited member (DSR-18, DSR-34)](../../behavior/code-reference.md#requirements): [Code reference pages](#code-reference-pages).
- [A component whose name cannot be a file name, and what a switch of renderers changes](../../behavior/site.md#renderers): [Pages and links](#pages-and-links).

## Building blocks

### Pages and links

`InternalRenderer` (`docspecsite.internal_renderer`) makes the doc, version and diff pages, the code pages and the index pages, with markdown-it-py and Jinja, and keeps the body cache in `.docspecsite-cache/`.
It maps a link target to `<path>.html` hrefs and flat code page URLs (`reference/code/<dotted.path>.html`), and marks up the diff text as its own diff HTML.
Its static files are in `site/assets/` ([index.md](index.md#output-layout)), and the modules only it uses are `pages`, `cache`, the index pages' HTML part `index_pages`, the code reference pages `code_pages`, its templates and static files.
Its version and diff pages have the layout of its latest pages, and a heading link in a body uses the slug that `check` validates.
It writes no component page for a component whose name cannot be a file name, and warns, since it refuses to write outside `--out`.
Its code page URLs are flat and its static files are in `assets/`, where the `sphinx` renderer's are nested and in `_static/` ([sphinx.md](sphinx.md#output-layout-of-the-sphinx-renderer)).

### Code reference pages

How the code is read and how roles are looked up is in [code-reference.md](../code-reference.md); this renderer's `CodeReference` draws one page per module, built from the code's structure as well as its docstrings, in the spirit of Sphinx's autodoc:

- the module docstring, then its classes, functions, constants and type aliases;
- for each class: base classes (linked), the class docstring, then **members** — methods, properties, attributes and class variables — each with full **signature, type annotations and defaults**, decorators (e.g. `@property`, `@classmethod`), and its docstring;
- for each class, the members inherited from bases in the project's own code as entries of the class too, each with its note that the member is inherited, as the `inherited_members` setting says ([code-reference.md](../code-reference.md#inherited-members));
- docstring text as Markdown, through the same parser as the docs ([behavior/code-reference.md](../../behavior/code-reference.md#docstrings));
- the docstring sections that list an element's parts (Google style, as griffe reads it), each as a list: the supported sections in the table of [behavior/code-reference.md](../../behavior/code-reference.md#docstrings), plus `Attributes:` in a module's docstring, and `Methods:` and `Warnings:`, which griffe reads as lists of functions and of warnings;
- the parameters and the return value, merged with the annotations, so a parameter without an entry is listed without a description;
- every section griffe finds beyond those, such as `Note:`, `Example:` or a singular name such as `Return:`, as its name in a title above its text;
- every name in a signature linked to its reference entry when the code reference shows it, else plain text ([DSR-34](../../behavior/code-reference.md#requirements));
- every member with its own anchor and a link to its source at the built revision, except on the pages of a file that is new or changed in the working tree ([code-reference.md](../code-reference.md#code-at-the-built-revision));
- a code file that cannot be read gets no page, without a warning;
- member sections collapsible and a per-page member index, so large classes stay navigable.

Each inherited member is rendered under its subclass like the class's own members, with its anchor at the subclass's path and the note of [DSR-18](../../behavior/code-reference.md#requirements) that the member is inherited: a link when the member has an anchor where it is defined, else plain text.
A role's link text is set once the target is resolved: the found element's full dotted path, its last part with `~`, or the given text; for a role whose target is not found, it is the given text, the last part of the target with `~`, or the target as written, with a leading `.` kept.
No `()` is added in any of these cases.

### Contents

The renderer inserts the Contents list that the `toc_min_headings` setting asks for ([behavior/configuration.md](../../behavior/configuration.md#settings)), of the doc's `##` headings, each with its `###` headings nested, into the body, right before the first `##` section, so after the summary paragraph when there is one ([meta/authoring.md](../../meta/authoring.md#page-shape)).
It links to the same heading anchors that `docspecsite check` validates, and every version of the doc gets it.

### Body cache

The body cache keys the rendered HTML of a version by (the version's content key from the backend — git's blob sha —, a hash of how each of the version's links is drawn, the `toc_min_headings` setting, the build fingerprint).
Only changed versions and pages with a link that is drawn differently are re-rendered.
How a link is drawn, the build fingerprint and the rules of the cache roots, which this cache shares with the others, are in [index.md](index.md#incremental-builds).

## Decisions

- [DSS-0001 — Custom static renderer with per-doc git history](../decisions/DSS-0001-custom-per-doc-history-renderer.md) (superseded)
- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](../decisions/DSS-0009-sphinx-site-renderer.md)

## See also

- [index.md](index.md) — the build front and the renderer seam this renderer sits behind.
- [sphinx.md](sphinx.md) — the default renderer that replaces this one.
