---
title: Code reference
summary: How docspecsite reads a project's Python code at the built revision, turns it into reference pages for the latest code only, links docs and code both ways, resolves Sphinx-style roles in docstrings with one lookup shared by the code check and the `internal` renderer and with Sphinx's Python domain in the `sphinx` renderer, and checks the code's references.
layer: architecture
status: [implemented, changed]
code: [docspecsite.coderef, docspecsite.codeindex, docspecsite.roles, docspecsite.sphinx.code, docspecsite.sphinx.docstrings]
milestone: first-release
priority: must
components: [code-reference, checks, site]
tags: [code-reference, docstrings, roles, sphinx-autoapi, griffe]
related:
  - behavior/code-reference.md
  - scenarios/code-reference.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - reference/code/index.md
  - architecture/site/index.md
  - architecture/site/sphinx.md
  - architecture/site/internal.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
---

# Code reference

The code reference is a page per module of the project's Python code, generated during the build from the code and its docstrings, for the latest code only; docs link to it with `code:<dotted.path>`, and docstrings link back to docs with `Docs:` lines and to other code with Sphinx's Python roles.
The build front reads the code at the built revision the same way for both site renderers; the `sphinx` renderer draws the pages with sphinx-autoapi and resolves roles with Sphinx's Python domain, the `internal` renderer draws them itself ([site/internal.md](site/internal.md#code-reference-pages)).
`check --optional-checks code` looks up the same references in the working tree's code without rendering anything.
What the code reference shows and the rules of its links are in [behavior/code-reference.md](../behavior/code-reference.md), whose requirements this doc cites as `DSR-N` (docs system requirement).

## Requirements fulfilled

- [Code pages without a package, without the entry page, and code files that cannot be read](../behavior/code-reference.md#requirements) (DSR-18): [Code reference of the `sphinx` renderer](#code-reference-of-the-sphinx-renderer).
- [Links between docs and code, and the lists of docs that describe the code](../behavior/code-reference.md#requirements) (DSR-13, DSR-19): [Links between docs and code](#links-between-docs-and-code).
- [Roles in docstrings and where they lead](../behavior/code-reference.md#requirements) (DSR-34): [Roles in docstrings](#roles-in-docstrings), and for the `sphinx` renderer [Code reference of the `sphinx` renderer](#code-reference-of-the-sphinx-renderer).
- [Inherited members](../behavior/code-reference.md#requirements) (DSR-18): [Inherited members](#inherited-members).
- [How a docstring is written and shown](../behavior/code-reference.md#docstrings): [Code reference of the `sphinx` renderer](#code-reference-of-the-sphinx-renderer), and for the `internal` renderer [site/internal.md](site/internal.md#code-reference-pages).
- [The code check](../behavior/commands/check.md#requirements) (DSR-36): [The code check](#the-code-check).

### Code read from a revision

> **Changed, not built yet.** What is not built is in [Code at the built revision](#code-at-the-built-revision).

- [Code reference pages for the latest code only, and its entry page](../behavior/code-reference.md#requirements) (DSR-18, [DSR-7](../behavior/site.md#rendering)): [Code at the built revision](#code-at-the-built-revision).
- [Source links, also with `--include-worktree`](../behavior/commands/build.md#what-the-build-does): [Code at the built revision](#code-at-the-built-revision).
- [Symlinks inside code directories](../behavior/commands/build.md#what-the-build-does): [Code at the built revision](#code-at-the-built-revision).

### Code that cannot be loaded, and what the check reports

> **Changed, not built yet.** What is not built is in the sections named here.

- [Code that cannot be loaded](../behavior/commands/index.md#code-that-cannot-be-loaded): [Code at the built revision](#code-at-the-built-revision) and [The code check](#the-code-check).
- [What the check reports](../behavior/commands/check.md#what-the-check-reports): [The code check](#the-code-check).

## Building blocks

### Code at the built revision

> **Changed, not built yet.** There are no versioning backends yet: the code is read from git directly, source links come from the `source_url` setting, symlinks at and in the code directories are still followed, and a package directory with an invalid name is still left out alone.

Python code is loaded once, from the code directories the backend gives for the built revision, with griffe: every package directly inside a `code_dirs` directory.
At a ref, the git backend lists the code directories' files with `git ls-tree -r` and reads their blobs with the same `cat-file --batch` reader in `Git` that reads the doc versions.
Code at a ref is the committed bytes, as for doc versions, with no checkout filters or line-ending conversion.
Symlinks inside the code directories are treated as [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does) says.
The search for packages in `Codebase` reports a path in `code_dirs` that is a symlink (at a ref, as the backend names it) or lies below one, an invalid package name and a package name found in more than one code directory as [code that cannot be loaded](../behavior/commands/index.md#code-that-cannot-be-loaded), for the build and the check alike.
A package's own `__init__.py` that is not valid Python or UTF-8 is found when griffe loads the package.
Every member gets a link to its source at the built revision, through the backend's `file_link` pattern.
With `--include-worktree`, the pages of a file that is new or changed in the working tree have no source links.
`SiteBuilder` finds those files as `History` finds changed docs (git's hash of the working-tree file against the blob in the built revision's tree) and passes them to the renderer.
Only the latest code gets pages ([DSR-18](../behavior/code-reference.md#requirements)), so it has no `/v/` pages, and the hand-written entry page `docs/reference/code/index.md` is built from its latest version only, also in a full build ([DSR-7](../behavior/site.md#rendering)).
Each code page gets synthesized front matter (`layer: reference`, `components` from `code_components`) and goes through the same pipeline as other docs.

### Links between docs and code

`code:<dotted.path>` links resolve to the module page plus an anchor.
`code:` links get the markers of [DSR-13](../behavior/code-reference.md#requirements); in an old version of a hand-written doc they lead to the latest code reference.
`Docs:` docstring lines become links, and the lists of docs that describe a module come from `code:` fields ([DSR-13](../behavior/code-reference.md#requirements), [DSR-19](../behavior/code-reference.md#requirements)).
Both renderers read docstrings as Markdown, so a `code:` link in a docstring is shown as its source text, not as a link, and nothing is resolved for it ([DSR-34](../behavior/code-reference.md#requirements)).
The HTTP API reference is not built yet ([behavior/web-api-reference.md](../behavior/web-api-reference.md)).

### Roles in docstrings

Sphinx-style roles in docstrings (`` :meth:`.attempt` ``) become links ([DSR-34](../behavior/code-reference.md#requirements)).
As in Sphinx, where docutils recognizes a role while parsing and the reference is resolved later, a role is recognized by the Markdown parser, not found afterwards in its output: one inline rule of markdown-it, `RoleRule` in `docspecsite.roles`, serves the `internal` renderer, the code check and the `sphinx` renderer's docstring parse, so all three agree on what a role is.
Code blocks are never touched, and a role name outside the Python ones is left as text.
From there a role goes through the same link rewriting and markers as a `code:` link.

Where a role leads follows the rules of Sphinx's Python domain with the additions of [DSR-34](../behavior/code-reference.md#requirements) and the inherited members of [DSR-18](../behavior/code-reference.md#requirements):

- one lookup on `Codebase` in `docspecsite.coderef` serves the code check and the `internal` renderer's code pages;
- the `sphinx` renderer leaves the lookup to Sphinx's Python domain itself ([below](#code-reference-of-the-sphinx-renderer));
- tests compare the two on known edge cases in an example package ([Operational notes](#operational-notes)).

How the lookup applies each rule is in the docstrings of `docspecsite.coderef`.

### Inherited members

Inherited members follow the `inherited_members` setting of the `[code_reference]` section, which `ProjectConfig` reads ([behavior/configuration.md](../behavior/configuration.md#code-reference)); the prepared input carries it, and each reader applies it to its own code model.
Only members inherited from bases in the project's own packages are elements, for both readers.
griffe follows a class's bases only among the packages it has loaded, the project's own.
The `sphinx` renderer finds a base class through astroid, which can read another package's class only where that package is installed (seen while building the code reference, November 2026): the Docker image holds docspecsite's dependencies and not the project's, so the same code would get other members, and other results for the same roles, in the image than on a developer's machine, and the code check could not agree with the site.
The standard library's bases are left out by the same rule, so the code reference does not change with the Python version that runs the build.

### The code check

> **Changed, not built yet.** The lookup still finds names that sphinx-autoapi leaves out by default.

`check --optional-checks code` ([DSR-36](../behavior/commands/check.md#requirements)) loads the code from the working tree and looks up each docstring's `Docs:` lines and roles with the same lookup as the `internal` renderer's pages, without rendering anything, and reports each `code:` link in a docstring without looking its target up ([behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports)).
The lookup finds only what the code reference shows ([DSR-13, DSR-34](../behavior/code-reference.md#requirements)): `Codebase` applies sphinx-autoapi's default choice of names to griffe's model, without running sphinx-autoapi.
Code that cannot be loaded is reported as in [Code at the built revision](#code-at-the-built-revision).
Plain `check` does not look at docstrings.

### Code reference of the `sphinx` renderer

> **Changed, not built yet.** The renderer still shows some names that sphinx-autoapi leaves out by default, and still reads an `Attributes:` section in a module's docstring.

sphinx-autoapi reads the code from the Sphinx build directory with astroid, without importing it, in autoapi's nested page layout ([site/sphinx.md](site/sphinx.md#output-layout-of-the-sphinx-renderer)).
Which of a module's names its page shows is the renderer's decision; the `sphinx` renderer leaves it to sphinx-autoapi.
A code page has autoapi's default layout, without collapsible member sections or a member index of its own; the site's general index, `genindex.html`, lists the code elements of all pages ([site/sphinx.md](site/sphinx.md#output-layout-of-the-sphinx-renderer)).
A code file that astroid cannot parse gets no page and a warning, and code directories with no valid package give no code pages ([DSR-18](../behavior/code-reference.md#requirements)).
Without the entry page `docs/reference/code/index.md`, no toctree lists the code pages, so they are orphans in Sphinx's navigation, reached only through links, without a warning ([DSR-18](../behavior/code-reference.md#requirements)).
Each inherited member, and `__init__` as a member of its own, is rendered by a class template of docspecsite's own, with its note that the member is inherited ([DSR-18](../behavior/code-reference.md#requirements)).
The inherited members follow the `inherited_members` setting through autoapi's documented option and event, with the members of other packages' bases left out ([Inherited members](#inherited-members)).

A docstring is Markdown ([behavior/code-reference.md](../behavior/code-reference.md#docstrings)), while autoapi writes its pages, and the docstrings in them, as reStructuredText; so a docstring is read in two steps.
First, Sphinx's napoleon turns the supported Google-style sections into the lists of [behavior/code-reference.md](../behavior/code-reference.md#docstrings): docspecsite calls napoleon's public classes from its own docstring listener, for the Google-style sections that become field lists.
A **field list** is a list of `:name: text` lines in reStructuredText, one field each, such as `:param out: Where the site is written.`
Then the extension parses the whole docstring with MyST, with the parser, the renderer and the switched-off syntax that read the docs, so a docstring and a doc are the same Markdown.
A section that is not supported becomes the definition-list item of [behavior/code-reference.md](../behavior/code-reference.md#docstrings), and a heading in a docstring becomes a rubric, so docstrings add no sections and no ids to a code page.
The summary tables of a code page read each docstring's first line the same way, as [behavior/code-reference.md](../behavior/code-reference.md#docstrings) says.

Roles in docstrings are resolved by Sphinx's Python domain against autoapi's objects.
A role target that is not found is plain text or gets the marker that the element no longer exists and a warning, as [DSR-34](../behavior/code-reference.md#requirements) says.
Whether a role target that is not found is another package's name is decided in one place of the extension, so a later source of outside targets has one place to join.
Names in signatures and annotations follow [DSR-34](../behavior/code-reference.md#requirements); the code check does not look at signatures ([DSR-36](../behavior/commands/check.md#requirements)), so `build --strict` and the code check agree.

Source links take the file and lines from autoapi's own parse, so there is no third read of the code; `Docs:` lines and the lists of docs that describe a module come from docspecsite's model.

## Operational notes

- **Two code readers.** `check --optional-checks code` and the `internal` renderer look roles up with docspecsite's own lookup over griffe.
  The `sphinx` renderer's code reference is read by autoapi and resolved by Sphinx's Python domain itself.
  Why the check keeps a lookup of its own is in [DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md#consequences).
  Tests compare the two readers on controlled cases in the example package of the `example_tree` test fixture, each a known edge case built on its own, not on docspecsite's own code, which grows without bound and repeats similar cases.
  Each case builds the example package with the `sphinx` renderer and fails on a role that resolves in one reader but not the other, or to different elements; for a role whose target matches several elements, where the pick may differ, it compares the two sets of matches instead.
  The cases cover both values of the `inherited_members` setting, and with `"project"` they also compare the inherited members the two readers hold.
  A disagreement found in practice becomes a new case there.

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](decisions/DSS-0009-sphinx-site-renderer.md): sphinx-autoapi and Sphinx's Python domain for the `sphinx` renderer's code reference, and a lookup of docspecsite's own for the code check.

## See also

- [behavior/code-reference.md](../behavior/code-reference.md) — what the code reference shows, and the rules of roles and links.
- [site/internal.md](site/internal.md#code-reference-pages) — the `internal` renderer's code pages.
- [site/sphinx.md](site/sphinx.md) — the `sphinx` renderer the code pages are part of.
- [reference/code/index.md](../reference/code/index.md) — the generated code reference itself.
