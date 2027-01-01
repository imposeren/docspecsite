---
title: Glossary — docspecsite terms
summary: Plain-language definitions of the terms docspecsite's docs and output use.
layer: behavior
components: []
tags: [glossary]
related:
  - behavior/layers-and-doc-kinds.md
  - meta/glossary.md
  - architecture/glossary.md
  - behavior/check-warnings.md
---

# Glossary — docspecsite terms

Documentation terms (layer, status, redirect doc, version of a doc…) are in [meta/glossary.md](../meta/glossary.md), and technical terms and tools are in [architecture/glossary.md](../architecture/glossary.md).

- **ADR prefix**: The letters before the number in an ADR ID, such as `BASE` in `BASE-0002`.
- **archive page**: With the `sphinx` [site renderer](site.md#renderers), the plainer page a version of a doc has at its own address (every older version, and the latest version's lasting page) or the page of a diff.
- **build-tracked doc**: A doc that has a build status, which says how far the code has caught up with it.
  A doc of a layer or kind with `build_tracked = false`, such as a scenario doc or a glossary, is not build-tracked ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)).
- **checked repo**: The folder whose `docs/` docspecsite works on: the current directory, or the one given with `--repo`.
  It is the top level of the project's repo, never a subdirectory of a git repository ([commands/](commands/index.md#running-a-command)).
- **code reference**: Pages generated from a project's Python code and its docstrings, one per module, for the latest code only.
- **custom status**: A `status` value that a layer or doc kind allows with its `statuses` option and that the method does not define, such as `running` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#custom-statuses)).
- **doc kind**: A named set of docs picked out by path globs, defined in a `[doc_kinds.<name>]` table, that gets rule options of its own on top of its layer's, such as the built-in `glossary` kind ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables)).
- **fail-on**: The threshold of one run of `docspecsite check`: a warning whose level is at or above it fails the check ([check-warnings.md](check-warnings.md#levels-and-fail-on)).
- **layer definition**: A `[layers.<name>]` table, or a built-in one, that says which rule options apply to the docs below `docs/<name>/` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables)).
- **link pattern**: The address of a file or folder on the repo's web host, with placeholders such as `{path}` that docspecsite fills in for each link; set per backend ([configuration.md](configuration.md#versioning)).
- **listed outside file**: A Markdown file outside `docs/` that the project lists in the `files_outside_docs` setting, so that `docspecsite check` checks it too ([check.md](commands/check.md#files-outside-docs)).
- **main line of history**: The history that gives the versions, with git: the commits of the built ref's own branch, where a merged branch counts as its one merge commit.
- **problem**: One thing `docspecsite check` found wrong, printed as `path:line: message`.
- **ref**: The name of a revision: with git, a branch, tag or commit.
  `docspecsite build` renders the history of one ref; without version control there is none.
- **revision**: One saved state of the project in its version control: a commit, with git.
- **rule option**: One of the fixed keys, such as `statuses` or `code_links`, that a layer definition or doc kind sets to choose how a rule applies to its docs ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)).
- **sibling link**: A link in the text of a doc or of a listed outside file to a sibling repo's folder, or to a file or folder in it, by a relative path that leads one level above the checked repo's folder ([check.md](commands/check.md#links-to-a-sibling-repo)).
- **sibling repo**: A repo whose folder lies beside the checked repo's folder, in the same parent folder ([configuration.md](configuration.md#sibling-repos)).
- **site**: The static HTML files `docspecsite build` writes: one page per doc version, diffs, index pages and a machine listing.
- **site renderer**: The part of docspecsite that draws the site's pages, called "renderer" for short: `sphinx`, the standard one, or `internal`, docspecsite's older one, kept only while projects move to the standard one.
- **symlink**: A file that only points to another file or directory.
  Under `docs/`, it may only lead to a file in the repo that is not a `.md` file ([doc-symlinks.md](doc-symlinks.md)).
- **text block**: One paragraph, heading or table cell of a doc or of a listed outside file, with its lines taken together.
  Each paragraph of a list item or of a block quote is a text block of its own.
- **version control**: The system that records a project's history, such as git or Mercurial.
  Without one, docspecsite builds a versionless site.
- **versioning backend**: The part of docspecsite that reads the history of one kind of version control (`git`), or that works without one (`none`); chosen with the `backend` setting ([versioning-backends.md](versioning-backends.md)).
- **versionless site**: A site built without version control: each doc has only its current version, with no older versions, version picker or diffs.
- **warning kind**: One named sort of warning of `docspecsite check`, such as `text.line_length`.
  Its name is an area and a name within it, joined by `.` ([check-warnings.md](check-warnings.md#the-warning-kinds)).
- **warning level**: The whole number a warning kind carries, which says how serious its warnings are: 0 turns the kind off, and a higher number is more serious ([check-warnings.md](check-warnings.md#levels-and-fail-on)).
- **working copy version**: Changes to a doc not yet saved as a revision (uncommitted, with git), shown as an extra newest version when the site is built with `--include-worktree`.

More on the terms above:

- **ADR prefix**: A repo has its own prefix (`adr_prefix` in `docspecsite.toml`) and may hold external ADRs, taken from elsewhere with their IDs, whose prefixes `external_adr_prefixes` lists, such as the template's `BASE` ([configuration.md](configuration.md)).
- **archive page**: It has a top bar that leads back to the current docs, on an older version the old-version warning, and the text or the diff, without the side bar and the search box of the pages of latest versions ([site.md](site.md#archive-pages)).
- **main line of history**: The commits made on a merged branch before the merge are therefore not versions of their own.
- **site renderer**: It is chosen with the `renderer` setting or `build --renderer` ([site.md](site.md#renderers)).
- **text block**: `docspecsite check` matches parentheses within a text block ([check-warnings.md](check-warnings.md#textnested_parentheses)).
