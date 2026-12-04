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

## Code at the built revision

> **Changed, not built yet.** There are no versioning backends yet: the code is read from git directly, and source links come from the `source-url` setting.

Python code is loaded once, from the code directories the backend gives for the built revision, with griffe: every package directly inside a `code-dirs` directory.
At a ref, the git backend lists the code directories' files with `git ls-tree -r` and reads their blobs with the same `cat-file --batch` reader in `Git` that reads the doc versions, not with `git archive`: code at a ref is the committed bytes, as for doc versions, with no checkout filters, line-ending conversion or export attributes (`export-ignore`, `export-subst`). A code directory that is itself a symlink is resolved within the built revision's tree, and its target directory's files are read as that code directory, for the code-directory matcher in `ProjectConfig` and the search for code directories in `SiteBuilder` too; one whose target is absolute, outside the repo or missing is left out with a warning, as a symlinked image under `docs/` is, and so is one whose target is a file. The rule "out of the code directories" applies only to the symlinks below a code directory: such a symlink to an absolute path or out of the code directories is left out with a warning.
A source link's path is the file's path in the repo: for a path in `code-dirs` that is a symlink, the path of the directory it leads to.
Every member gets a link to its source at the built revision (through the backend's `file-link` pattern); with `--include-worktree`, the pages of a file that is new or changed in the working tree have no source links, since that revision does not hold the code they show: `SiteBuilder` finds those files as `History` finds changed docs (git's hash of the working-tree file against the blob in the built revision's tree) and passes them to the renderer.
Only the **latest** code gets pages ([DSR-18](../behavior/code-reference.md#requirements)): no version picker, no `/v/` pages; older code is read with git or an IDE.
The hand-written entry page `docs/reference/code/index.md` follows the code: it is built from its latest version only, also in a full build ([DSR-7](../behavior/site.md#rendering)).
Each code page gets synthesized front matter (`layer: reference`, `components` from `code-components`) and goes through the same pipeline as other docs.

## Links between docs and code

`code:<dotted.path>` links resolve to the module page plus an anchor.
`code:` links get the markers of [DSR-13](../behavior/code-reference.md#requirements); in an old version of a hand-written doc they lead to the latest code reference.
`Docs:` docstring lines become links, and "described in" lists come from `code:` fields ([DSR-13](../behavior/code-reference.md#requirements), [DSR-19](../behavior/code-reference.md#requirements)).
Both renderers read docstrings as Markdown, so a `code:` link in a docstring is shown as its source text, not as a link, and nothing is resolved for it ([DSR-34](../behavior/code-reference.md#requirements)).
The HTTP API reference is not built yet ([behavior/web-api-reference.md](../behavior/web-api-reference.md)).

## Roles in docstrings

Sphinx-style roles in docstrings (`` :meth:`.attempt` ``) become links ([DSR-34](../behavior/code-reference.md#requirements)).
As in Sphinx, where docutils recognizes a role while parsing and the reference is resolved later, a role is recognized by the Markdown parser, not found afterwards in its output: one inline rule of markdown-it, `RoleRule` in `docspecsite.roles`, serves the `internal` renderer, the code check and the `sphinx` renderer's docstring parse, so all three agree on what a role is.
Code blocks are never touched, and a role name outside the Python ones is left as text.
From there a role goes through the same link rewriting and markers as a `code:` link.

Where a role leads follows the rules of Sphinx's Python domain, which [DSR-34](../behavior/code-reference.md#requirements) states for readers, with the inherited members of [DSR-18](../behavior/code-reference.md#requirements):

- one lookup on `Codebase` in `docspecsite.coderef` serves the code check and the `internal` renderer's code pages;
- the `sphinx` renderer leaves the lookup to Sphinx's Python domain itself ([below](#code-reference-of-the-sphinx-renderer));
- tests compare the two on known edge cases in an example package ([Operational notes](#operational-notes)).

Which of several matching elements a role leads to is not fixed and may differ between the site and the code check, so the warning that lists them all is the signal.
How the lookup applies each rule is in the docstrings of `docspecsite.coderef`.

## Inherited members

Inherited members follow the `inherited-members` setting of the `[code-reference]` section, which `ProjectConfig` reads ([behavior/configuration.md](../behavior/configuration.md#code-reference)); the prepared input carries it, and each reader applies it to its own code model.
Only members inherited from bases in the project's own packages are elements, for both readers.
griffe follows a class's bases only among the packages it has loaded, the project's own.
The `sphinx` renderer finds a base class through astroid, which can read another package's class only where that package is installed (seen while building the code reference, November 2026): the Docker image holds docspecsite's dependencies and not the project's, so the same code would get other members, and other results for the same roles, in the image than on a developer's machine, and the code check could not agree with the site.
The standard library's bases are left out by the same rule, so the code reference does not change with the Python version that runs the build.

## The code check

`check --optional-checks code` ([DSR-36](../behavior/commands/check.md#requirements)) loads the code from the working tree and looks up each docstring's `Docs:` lines and roles with the same lookup as the `internal` renderer's pages, without rendering anything, and reports each `code:` link in a docstring without looking its target up ([behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports)); plain `check` does not look at docstrings.

## Code reference of the `sphinx` renderer

sphinx-autoapi reads the code from the Sphinx build directory with astroid, without importing it, in autoapi's nested page layout ([site/sphinx.md](site/sphinx.md#output-layout-of-the-sphinx-renderer)).
Which of a module's names its page shows is the renderer's decision; the `sphinx` renderer leaves it to sphinx-autoapi.
A code page has autoapi's default layout, without collapsible member sections or a member index of its own; the site's general index, `genindex.html`, lists the code elements of all pages ([site/sphinx.md](site/sphinx.md#output-layout-of-the-sphinx-renderer)).
A code file that astroid cannot parse is a build warning naming the file, and it gets no page.
Code directories with no valid package give no code pages and no error.
Without the entry page `docs/reference/code/index.md`, no toctree lists the code pages, so they are orphans in Sphinx's navigation, reached only through links; that gives no warning.
Each inherited member, and `__init__` as a member of its own, is rendered by a class template of docspecsite's own, with its "Inherited from" note ([DSR-18](../behavior/code-reference.md#requirements)); the inherited members follow the `inherited-members` setting through autoapi's documented option and event, with the members of other packages' bases left out ([Inherited members](#inherited-members)).

A docstring is Markdown ([behavior/code-reference.md](../behavior/code-reference.md#docstrings)), while autoapi writes its pages, and the docstrings in them, as reStructuredText; so a docstring is read in two steps.
First, Sphinx's napoleon turns the supported Google-style sections into the lists of [behavior/code-reference.md](../behavior/code-reference.md#docstrings); then the extension parses the whole docstring with MyST, with the parser, the renderer and the switched-off syntax that read the docs, so a docstring and a doc are the same Markdown.
A section that is not supported becomes one item of a definition list, and a heading in a docstring becomes a rubric, so docstrings add no sections and no ids to a code page.
The summary tables of a code page show each docstring's first line without its `Docs:` lines, read as Markdown too; a problem in that line is reported once, at the element's own docstring.

Roles in docstrings are resolved by Sphinx's Python domain against autoapi's objects.
A role target that [DSR-34](../behavior/code-reference.md#requirements) counts as another package's name stays plain text without a warning; every other role target that is not found, private members of the project's own packages included, gets the "no longer exists" marker and a warning, as a `code:` link in a doc does.
Whether a role target that is not found is another package's name is decided in one place of the extension, so a later source of outside targets has one place to join.
Names in signatures and annotations follow [DSR-34](../behavior/code-reference.md#requirements); the code check does not look at signatures ([DSR-36](../behavior/commands/check.md#requirements)), so `build --strict` and the code check agree.

Source links take the file and lines from autoapi's own parse, so there is no third read of the code; `Docs:` lines and the "described in" lists come from docspecsite's model.

## Operational notes

- **Two code readers.** `check --optional-checks code` and the `internal` renderer look roles up with docspecsite's own lookup over griffe; the `sphinx` renderer's code reference is read by autoapi and resolved by Sphinx's Python domain itself; why the check keeps a lookup of its own is in [DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md#consequences).
  Tests compare the two readers on controlled cases in the example package of the `example_tree` test fixture, each a known edge case built on its own, not on docspecsite's own code, which grows without bound and repeats similar cases.
  Each case builds the example package with the `sphinx` renderer and fails on a role that resolves in one reader but not the other, or to different elements; for a role whose target matches several elements, where the pick may differ, it compares the two sets of matches instead.
  The cases cover both values of the `inherited-members` setting, and with `"project"` they also compare the inherited members the two readers hold.
  A disagreement found in practice becomes a new case there.

## Decisions

- [DSS-0009 — Sphinx as the site renderer, behind a renderer seam](decisions/DSS-0009-sphinx-site-renderer.md): sphinx-autoapi and Sphinx's Python domain for the `sphinx` renderer's code reference, and a lookup of docspecsite's own for the code check.

## See also

- [behavior/code-reference.md](../behavior/code-reference.md) — what the code reference shows, and the rules of roles and links.
- [site/internal.md](site/internal.md#code-reference-pages) — the `internal` renderer's code pages.
- [site/sphinx.md](site/sphinx.md) — the `sphinx` renderer the code pages are part of.
- [reference/code/index.md](../reference/code/index.md) — the generated code reference itself.
