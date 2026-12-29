---
title: Configuration — docspecsite.toml
summary: The optional `docspecsite.toml` at the root of a checked repo, with every setting of docspecsite's commands and the project's own layers and doc kinds.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
code: [docspecsite.config, docspecsite.settings]
components: [cli]
tags: [configuration]
related:
  - behavior/requirements.md
  - meta/structure.md
  - guides/using-docspecsite.md
  - behavior/versioning-backends.md
  - behavior/check-warnings.md
  - scenarios/check-warnings.md
  - scenarios/commands/check.md
  - scenarios/commands/build.md
  - behavior/site.md
  - behavior/commands/build.md
  - behavior/code-reference.md
  - scenarios/code-reference.md
  - behavior/layers-and-doc-kinds.md
---

# Configuration — docspecsite.toml

A repo's settings for docspecsite live in `docspecsite.toml` at its root ([DSR-32](#requirements)).
The file is optional, and every key in it is optional: a missing key takes its default, and without the file every setting takes its default.
Every command reads the file as it is on disk in the checked-out files, never a copy kept by the version control, committed or staged: `build --ref` builds an older ref with today's settings, not the ones committed with it.

## Requirements

> **Changed, not built yet.** There is no `[versioning]` table: where versions come from is not a setting yet.
> **Milestone:** `later`, `should`

This requirement is part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-32** Project settings live in `docspecsite.toml` at the root of the checked repo (this doc):

  - The repo's ADR prefix.
  - Its web URL.
  - Where its code is and which components the code belongs to.
  - The Contents-list threshold.
  - Which site renderer draws the site ([site.md](site.md#renderers)).
  - Which inherited members the code reference lists ([code-reference.md](code-reference.md#requirements)).
  - Where versions come from ([versioning-backends.md](versioning-backends.md)).
  - The sibling repos that may be linked to ([Sibling repos](#sibling-repos)).
  - The files outside `docs/` that the check also checks ([Check](#check)).
  - The levels and limits of the check's warnings, with the level that fails the check ([check-warnings.md](check-warnings.md#requirements)).
  - Whether a folder's `index.md` must list its drafts ([Check](#check)).
  - The project's own layers and doc kinds, in the `[layers.<name>]` and `[doc_kinds.<name>]` tables, with the rules that apply to their docs ([layers-and-doc-kinds.md](layers-and-doc-kinds.md)).

  The file is always read from disk, never through the version control.
  The file is optional; a missing setting takes its default.
  A key is written in snake_case.
  An invalid setting, or a file that cannot be read or is not valid TOML, is a problem that makes `check` fail and stop, and an error that stops `list`, `build` and `backlinks`.
  An unknown setting is a problem for `check` and a warning for the other three, which ignore it.
  Settings come from this file only.

## Settings

> **Changed, not built yet.** The `[versioning]` table in the example and the link patterns of `source_url` do not exist yet.
> **Milestone:** `later`, `should`

### Key names and where settings come from

A key is written in snake_case, as in the example below: `adr_prefix`, `[code_reference]`, `fail_on`.
The settings come from `docspecsite.toml` only, not from environment variables or other files, such as `pyproject.toml`.
The file is read as it is, so it must be valid TOML as it stands on disk:

- A byte-order mark at its start makes it not valid TOML.
- Line endings that are lone carriage returns make it not valid TOML.
- Windows line endings are fine.

### Layers and doc kinds

The `[layers.<name>]` and `[doc_kinds.<name>]` tables say which rules apply to which docs.
Both are optional, and a project without them gets the built-in definitions of the method's layers and glossaries.
Their keys, the rule options with their defaults and the problems of a wrong table are in [layers-and-doc-kinds.md](layers-and-doc-kinds.md).

### What an invalid setting does

A setting is invalid when the file cannot be read, when it is not valid TOML, when it has a value of the wrong type or outside its limits, when a key breaks a rule of its table (the rules are with the keys below), or when a required key is missing, such as `tag_pattern` with `versions = "tags"`.
A key that no table has is an unknown setting.
One invalid setting makes the whole file invalid.

- `check` reports every invalid and unknown setting as a problem on `docspecsite.toml`, fails, and stops: it checks no doc, so its output holds the settings problems and nothing else ([check.md](commands/check.md#what-the-check-reports)).
- `list`, `build` and `backlinks` stop with an error that lists every invalid setting, with exit code 1.
  The error is one line on stderr, `docspecsite <command>: docspecsite.toml: <problem>; <problem>`, with each problem worded as `check` reports it.
- An unknown setting alone is a problem for `check`, as above.
  For `list`, `build` and `backlinks` it is a warning, and the setting is ignored, so a setting from a newer docspecsite release doesn't stop an older one.
  When an invalid setting comes with it, they stop, and the error lists the unknown setting too.
- A missing file, or a directory at its path, is not invalid: every setting takes its default.

Each problem names the setting by its dotted path, such as `check.warnings.text.line_length.limit`, and says what is wrong with it:

- A key that holds a `.` is written in double quotes, such as `code_components."example.api"`.
- A list item is named by its place after its key, such as `external_adr_prefixes[1]`.
- A key whose name the project chooses, such as a module path in `code_components`, and whose name is itself wrong is named by the path of its table, such as `code_components`, and the problem says that the name is wrong.
- A file that cannot be read, or is not valid TOML, is one problem with no path, which says which of the two it is.
  A file that is not UTF-8 is not valid TOML.

An unknown component in `code_components` (in the notes on the keys below) is not an invalid setting, since the component list is needed to find it: `check` reports it, and `build` warns when it builds the code part ([build.md](commands/build.md#what-the-build-does)), only when the settings are valid.

```toml
adr_prefix = "APP"
external_adr_prefixes = ["BASE"]
source_url = "https://github.com/example/project"
code_dirs = ["src"]
toc_min_headings = 5

[site]
renderer = "sphinx"

[code_reference]
inherited_members = "project"

[code_components]
example = ["core"]
"example.api" = ["backend"]

[versioning]
backend = "git"

[versioning.git]
versions = "tags"
tag_pattern = "v*"
```

| Key | Default | Meaning |
| -- | -- | -- |
| `adr_prefix` | none | The repo's own ADR prefix: capital letters only (`A`–`Z`), such as `APP` ([DSR-33](docs-format.md#requirements), [meta/structure.md](../meta/structure.md#adr-ids)). Without it, only external ADRs are valid. |
| `external_adr_prefixes` | none | Prefixes of external ADRs: ADRs the repo takes from elsewhere, such as the template it was created from (`BASE`) or another project, which keep their IDs. |
| `source_url` | none | Web URL of the repo on its host, such as `https://github.com/example/project`. |
| `code_dirs` | none | Directories, relative to the repo root, that hold the Python packages for the code reference; shell-style globs such as `services/*/src` are allowed, and `.` is the repo root. |
| `code_components` | none | Table of component lists (lists of strings) by dotted module path. |
| `toc_min_headings` | `5` | A whole number of 0 or more. |
| `status_notes` | the default texts | A `[status_notes]` section with one [status note](../meta/glossary.md#status-note) text per status: `specified`, `changed` and `implemented`, each the bold label without `**` and `>`, such as `specified = "Ще не зроблено."`. |

More on the keys above:

- `external_adr_prefixes`: A list of capital-letter prefixes, other than `adr_prefix`, in the order listings show them.
  An entry that is not capital letters, equals `adr_prefix` or repeats an earlier one is an invalid setting.
- `source_url`: It is used for the code reference's source links (the links from each code element to its source file) and for body links to repo files outside the site, which go to the file or directory there through the versioning backend's link patterns ([Versioning](#versioning)); with git, under `<source_url>/blob/<commit>/` or `<source_url>/tree/<commit>/`.
  Used by `build`, which also says what happens without it ([build.md](commands/build.md#what-the-build-does)).
- `code_dirs`: An entry that is empty, absolute or contains `..` is an invalid setting.
  A package is a directory with an `__init__.py` directly inside one of them.
  Without it, there is no code reference and `code:` links cannot resolve.
  Used by `check --optional-checks code` ([check.md](commands/check.md#what-the-check-reports)) and `build` ([build.md](commands/build.md#what-the-build-does)), which also say which packages they load or report.
- `code_components`: A code element gets the components of the longest key that matches its dotted path on whole segments, such as `example.api` for `example.api.routes`.
  Components must be in the repo's component list ([meta/vocabulary.md](../meta/vocabulary.md)); `check` reports an unknown one as a problem on `docspecsite.toml` (the problem is below).
  Used by `build` for the code pages ([build.md](commands/build.md#what-the-build-does)).
- `toc_min_headings`: A doc with at least this many `##` sections gets a generated Contents list of its `##` and `###` headings, placed before the first `##` section ([meta/authoring.md](../meta/authoring.md#page-shape)).
  `0` turns the list off.
  Applies to the `internal` [site renderer](site.md#renderers) only, since the `sphinx` renderer shows a page's Contents without it, in its side bar or, on an [archive page](site.md#archive-pages), above the text; it is removed with the `internal` renderer.
- `status_notes`: A status left out keeps its default text ([status-notes.md](status-notes.md)).
  An unknown status, an empty text or one with spaces at its start or end (it could never match a bold label), and two statuses with the same text are invalid settings.

The problems for `status_notes` each name the setting and say what is wrong with it:

- a value that is not a table: the setting must be a table of status note texts by status;
- an unknown status, such as `done`: an unknown setting, named by its path `status_notes.done`;
- an empty text, one with spaces at its start or end, or a value that is not text: the problem names the status and says that its text must be non-empty, without spaces at its start or end;
- two statuses with the same text: the problem names both statuses and the text.

The problem `check` reports for an unknown component in `code_components` names the key, such as `example.api`, and the unknown component, and says to add the component to `architecture/components.md`, in the same form as for an unknown component in a doc's `components`.

## Check

> **Changed, not built yet.** Only the links of the files in `files_outside_docs` are checked, and an entry that gives no file is never reported.

The `[check]` table holds the settings that only the check has:

- The settings of its warnings: the threshold that makes a warning fail the check, and each warning kind's settings, such as its level, its limit and the paths it is off for ([check-warnings.md](check-warnings.md)).
- Whether an index must list its drafts.
- The files outside `docs/` that it also checks.

Only `check` reads it.
`list`, `build` and `backlinks` skip the whole table, as they skip the section of a backend not in use ([Versioning](#versioning)), so nothing in it stops them or gets a warning from them.

```toml
[check]
fail_on = 3
index_must_list_drafts = false
files_outside_docs = ["CLAUDE.md", "README.md", "tools/**/*.md"]

[check.warnings.text.line_length]
level = 2
limit = 800

[check.warnings.text.sentences_per_line]
extra_abbreviations = ["approx.", "incl."]

[check.warnings.doc.size]
off_for_paths = ["docs/scenarios/**"]
```

| Key | Default | Meaning |
| -- | -- | -- |
| `fail_on` | `0` | A whole number of 0 or more. A warning whose level is at or above it fails the check, and `0` fails on no warning. For one run, `--fail-on` or `--strict` takes its place ([check-warnings.md](check-warnings.md#levels-and-fail-on)). |
| `index_must_list_drafts` | `true` | `true` or `false`: whether a folder's `index.md` must list the drafts in the folder. |
| `files_outside_docs` | none | A list of path globs, relative to the repo root: the Markdown files outside `docs/` that are checked too. |

More on `index_must_list_drafts`:

- A draft is a doc whose status is `draft` or `parked-draft` ([meta/lifecycle.md](../meta/lifecycle.md#drafts)).
- With `false`, a draft needs no entry, as a redirect doc needs none, and an entry it has is not checked for a description.
  Listing a draft stays allowed.
- A subfolder whose own `index.md` is a draft still needs its entry, since the entry stands for the whole folder.
- A draft that no index lists still has its page on the site, and the status board and the tag and component pages still list it.
  The draft is missing only from the "Docs in this folder" list on its folder's page ([site.md](site.md#navigation-and-indexes)).

More on `files_outside_docs`:

- The globs are written and matched as those of `off_for_paths` ([Off for some paths](check-warnings.md#off-for-some-paths)), except that a folder or file name without a wildcard in it is compared as the file system compares names ([check.md](commands/check.md#files-outside-docs)).
- An entry without a wildcard that gives no file to check is a problem, but not an invalid setting, so the docs are still checked.
- Which of the matched files are read, when an entry gives no file, and what is checked in the files, is in [check.md](commands/check.md#files-outside-docs).

Each warning kind has a table of its own, `[check.warnings.<name>]`, where `<name>` is the kind's name.
The table is plain nested TOML, written without quotes: its path below `check.warnings`, joined with `.`, is the kind's name.
So `[check.warnings.text.line_length]` holds the settings of `text.line_length`.
Nested tables keep a kind's name the same in the settings file and in the printed warnings, with no quotes to add or forget.
The defaults are in [The warning kinds](check-warnings.md#the-warning-kinds).

| Key | Default | Meaning |
| -- | -- | -- |
| `level` | the kind's default level | A whole number of 0 or more; `0` turns the kind off. |
| `limit` | the kind's default limit | A whole number of 1 or more. Only `text.line_length`, `text.sentences_per_line`, `text.table_cell_length`, `front_matter.summary_length` and `doc.size` have it. |
| `off_for_paths` | none | A list of path globs, relative to the repo root; the kind is off for each file that one of them matches ([Off for some paths](check-warnings.md#off-for-some-paths)). |
| `extra_abbreviations` | none | Only for `text.sentences_per_line`: a list of abbreviations added to the built-in ones ([Where a sentence ends](check-warnings.md#where-a-sentence-ends)). |
| `sentence_end` | the default expression | Only for `text.sentences_per_line`: a regular expression that replaces the default one for where a sentence ends. |

Every kind has `off_for_paths`.
An entry of `files_outside_docs` or `off_for_paths` that is empty, is absolute or contains `..` is an invalid setting.

A wrong key or value in `[check]` or in a kind's table is an invalid setting for `check`, which reports it and stops ([What an invalid setting does](#what-an-invalid-setting-does)).
A problem about a key inside these tables names the key by its dotted path, such as `check.warnings.text.line_lenght` for an unknown setting and `check.warnings.doc.size.off_for_paths[0]` for a wrong glob.
When `docspecsite.toml` cannot be read or is not valid TOML, `check` reports it and stops, so no fail-on or level from the file is in force.

## Site

The `[site]` section holds the settings of the site that `build` draws.
It is optional, and so is each key in it; an unknown key and a value of the wrong kind are treated like those at the top level.

| Key | Default | Meaning |
| -- | -- | -- |
| `renderer` | `"sphinx"` | Which renderer draws the site: `"sphinx"`, the standard one, or `"internal"`, docspecsite's older renderer, kept only while projects move to the standard one. |

More on the keys above:

- `renderer`: `build --renderer` overrides it for one build ([build.md](commands/build.md#what-the-build-does)).
  Any other value is an invalid setting.

The problems for the `[site]` section, as `check` reports them and as `list`, `build` and `backlinks` print them:

- any other value of the `renderer` key: the problem names `site.renderer` and its two allowed values;
- a key the section does not have, such as `theme`: an unknown setting, named by its dotted path `site.theme`, in the same form as for an unknown key at the top level;
- a `site` key with a value that is not a table: the problem says that `site` must be a table.

## Code reference

The `[code_reference]` section holds the newer settings of the [code reference](code-reference.md), the pages generated from the project's Python code.
`code_dirs` and `[code_components]` keep their place at the top level ([Settings](#settings)), and `inherited_members` has no effect without `code_dirs`.
It is optional, and so is each key in it; an unknown key and a value of the wrong kind are treated like those at the top level.

| Key | Default | Meaning |
| -- | -- | -- |
| `inherited_members` | `"project"` | Whether a class's entry lists the members the class inherits from its base classes (the classes it derives from); its values are below the table. |

The values of `inherited_members`:

- `"project"`: those from base classes in the project's own code (the packages in `code_dirs`), each with a note saying where it is defined ([DSR-18](code-reference.md#requirements)).
- `"none"`: no inherited member.

A listed inherited member is an element of the inheriting class that a `code:` link in a doc or a role in a docstring can lead to; with `"none"` it is found only where it is defined ([DSR-34](code-reference.md#requirements)).
`"none"` is for a project that wants class entries without inherited members, for example so that a `.member` role matches one element instead of several.
The setting is used by `build` and `check` ([check.md](commands/check.md#what-the-check-reports)), so they agree.
Any other value is an invalid setting.

The problems for the `[code_reference]` section, as `check` reports them and as `list`, `build` and `backlinks` print them:

- any other value of the `inherited_members` key: the problem names `code_reference.inherited_members` and its two allowed values;
- a key the section does not have, such as `private_members`: an unknown setting, named by its dotted path `code_reference.private_members`, in the same form as for an unknown key at the top level;
- a `code_reference` key with a value that is not a table: the problem says that `code_reference` must be a table.

## Sibling repos

The `[sibling_repos]` table lists the [sibling repos](glossary.md) that [sibling links](glossary.md) may lead to, each with its web address.
It is optional, and without it, every sibling link is a problem.
Which links these are, and what `check` says about them, is in [check.md](commands/check.md#links-to-a-sibling-repo).

```toml
[sibling_repos]
example-core = "https://github.com/example/example-core/blob/main"
```

| Key | Default | Meaning |
| -- | -- | -- |
| the folder name of a sibling repo | none | The web address under which the repo's files are found, with the branch in it. |

More on the keys and values above:

- A folder name that holds a `.` is written in double quotes, such as `"example.docs"`.
- The address decides the host and the branch, such as `https://gitlab.example.com/group/example-core/-/blob/main`.
  How `build` makes a link from it is in [build.md](commands/build.md#what-the-build-does).
  A `/` at the end of the address makes no difference.
- A value that is not text is an invalid setting ([What an invalid setting does](#what-an-invalid-setting-does)).
  Nothing else in the table is checked: a key that is no folder name matches no link, and a wrong address gives broken links on the site.

## Versioning

The `[versioning]` section says which [backend](glossary.md) gives the versions of the docs, that is, which part of docspecsite reads them from the project's version control ([versioning-backends.md](versioning-backends.md)).
It is optional, and so is each key in it.
Each backend has a section of its own, `[versioning.<backend>]`, with its own keys; only the section of the backend in use is read, so the section of another backend is ignored without a warning.
In the section in use, an unknown key and a value of the wrong kind are treated like those at the top level ([What an invalid setting does](#what-an-invalid-setting-does)).

| Key | Default | Meaning |
| -- | -- | -- |
| `backend` | `"auto"` | Where versions come from; its values are below the table. |

The values of `backend`:

- `"auto"`: the one backend that recognizes the checked repo, or no versions when none does.
- `"git"`.
- `"none"`: no version control.
- The name a separately installed package gives its backend, such as `"hg"`.
- For a backend its package gives no name, its import path, `"<package.module>:<Class>"`, which says where the backend is inside the package and which that package's documentation gives.

A name that no installed backend has, or an import path that cannot be loaded, is an invalid setting ([What an invalid setting does](#what-an-invalid-setting-does)).

### `[versioning.git]`

| Key | Default | Meaning |
| -- | -- | -- |
| `versions` | `"commits"` | `"commits"`: every commit that touches a doc is a version of it. `"tags"`: only the versions current at tags ([versioning-backends.md](versioning-backends.md#versions-from-tags-only)). |
| `tag_pattern` | none | The tags that count: a pattern matched against the whole tag name, where `*` stands for any run of characters and `?` for one character, such as `"v*"`. |
| `file_link` | `"{source_url}/blob/{revision}/{path}"` | The [link pattern](glossary.md) for a file on the repo host: its address, with placeholders that docspecsite fills in ([DSR-42](versioning-backends.md#requirements)). |
| `dir_link` | `"{source_url}/tree/{revision}/{path}"` | The same for a directory; GitLab: `"{source_url}/-/tree/{revision}/{path}"`. |

More on the keys above:

- `tag_pattern`: Required with `versions = "tags"`, so a project always says which tags are its releases: without it, `check` reports a problem and `list`, `backlinks` and `build` stop.
  With `versions = "commits"` it has no effect.
- `file_link`: `{source_url}` is the `source_url` setting, `{revision}` the full commit id, and `{path}` the file's path from the repo root.
  Change it for a host with other addresses, such as GitLab's `"{source_url}/-/blob/{revision}/{path}"`.

A pattern with a placeholder other than these three is an invalid setting.

### `[versioning.none]`

| Key | Default | Meaning |
| -- | -- | -- |
| `file_link` | none | The link pattern for a file on the repo host, with `{source_url}` and `{path}` as for git, such as `"{source_url}/blob/main/{path}"`. |
| `dir_link` | none | The same for a directory. |

More on the keys above:

- `file_link`: Without it, there are no source links.
  Without version control there is no revision, so a pattern with `{revision}` is an invalid setting.

A backend from another package documents its own keys; its section is named after the backend's name, also when `backend` gives its import path.
