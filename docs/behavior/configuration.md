---
title: Configuration — docspecsite.toml
summary: The optional `docspecsite.toml` file at the root of a checked repo — the repo's ADR prefix, its web URL, where its Python code is and which components it belongs to, the Contents-list threshold, which renderer draws the site, which inherited members the code reference lists, and where versions come from.
layer: behavior
status: [specified, changed, implemented]
milestone: first-release
priority: must
code: [docspecsite.config]
components: [cli]
tags: [configuration]
related:
  - behavior/requirements.md
  - meta/structure.md
  - guides/using-docspecsite.md
  - behavior/versioning-backends.md
  - scenarios/commands/check.md
  - scenarios/commands/build.md
  - behavior/site.md
  - behavior/commands/build.md
  - behavior/code-reference.md
  - scenarios/code-reference.md
---

# Configuration — docspecsite.toml

A repo's settings for docspecsite live in `docspecsite.toml` at its root ([DSR-32](#requirements)).
The file is optional, and every key in it is optional: a missing key takes its default, and without the file every setting takes its default.
Every command reads the file as it is on disk in the checked-out files, never a copy kept by the version control, committed or staged: `build --ref` builds an older ref with today's settings, not the ones committed with it.

## Requirements

> **Changed, not built yet.** There is no `[versioning]` table: where versions come from is not a setting yet.

This requirement is part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-32** Project settings live in `docspecsite.toml` at the root of the checked repo (this doc): the repo's ADR prefix, its web URL, where its code is and which components the code belongs to, the Contents-list threshold, which site renderer draws the site ([site.md](site.md#renderers)), which inherited members the code reference lists ([code-reference.md](code-reference.md#requirements)), and where versions come from ([versioning-backends.md](versioning-backends.md)).
  The file is always read from disk, never through the version control.
  The file is optional; a missing setting takes its default.
  The check reports an unknown setting or an invalid value as a problem, and the setting takes its default; `list` and `build` stop on an invalid value or a file that is not valid TOML, and warn about an unknown setting, which they ignore.
  Settings anywhere else, such as `pyproject.toml`, are not read.

## Settings

> **Changed, not built yet.** The `[versioning]` table in the example and the link patterns of `source-url` do not exist yet.

`check` reports an unknown key (such as a misspelled `adr_prefix`), a value of the wrong kind and a file that is not valid TOML as problems on `docspecsite.toml`: a setting with a wrong value takes its default, and a file that is not valid TOML makes `check` skip the ADR file-name rule, since the repo's prefix is unknown.
`list` and `build` stop with an error on a file that is not valid TOML or a value of the wrong kind; they warn about an unknown key and ignore it, so a setting from a newer docspecsite release doesn't stop an older one.

```toml
adr-prefix = "APP"
external-adr-prefixes = ["BASE"]
source-url = "https://github.com/example/project"
code-dirs = ["src"]
toc-min-headings = 5

[site]
renderer = "sphinx"

[code-reference]
inherited-members = "project"

[code-components]
example = ["core"]
"example.api" = ["backend"]

[versioning]
backend = "git"

[versioning.git]
versions = "tags"
tag-pattern = "v*"
```

| Key | Default | Meaning |
| -- | -- | -- |
| `adr-prefix` | none | The repo's own ADR prefix: capital letters only (`A`–`Z`), such as `APP` ([DSR-33](docs-format.md#requirements), [meta/structure.md](../meta/structure.md#adr-ids)). Without it, only external ADRs are valid. |
| `external-adr-prefixes` | none | Prefixes of external ADRs: ADRs the repo takes from elsewhere, such as the template it was created from (`BASE`) or another project, which keep their IDs. A list of capital-letter prefixes, other than `adr-prefix`, in the order listings show them. `check` reports an entry that is not capital letters, equals `adr-prefix` or repeats an earlier one, and leaves it out; `list` and `build` stop on it. |
| `source-url` | none | Web URL of the repo on its host, such as `https://github.com/example/project`. It is used for the code reference's source links (the links from each code element to its source file) and for body links to repo files outside the site, which go to the file or directory there through the versioning backend's link patterns ([Versioning](#versioning)); with git, under `<source-url>/blob/<commit>/` or `<source-url>/tree/<commit>/`. Used by `build`, which also says what happens without it ([build.md](commands/build.md#what-the-build-does)). |
| `code-dirs` | none | Directories, relative to the repo root, that hold the Python packages for the code reference; shell-style globs such as `services/*/src` are allowed, and `.` is the repo root. `check` reports an entry that is empty, absolute or contains `..` and leaves it out; `list` and `build` stop on it. A package is a directory with an `__init__.py` directly inside one of them. Without it, there is no code reference and `code:` links cannot resolve. Used by `check --optional-checks code` ([check.md](commands/check.md#what-the-check-reports)) and `build` ([build.md](commands/build.md#what-the-build-does)), which also say which packages they load or report. |
| `code-components` | none | Table of component lists (lists of strings) by dotted module path. A code element gets the components of the longest key that matches its dotted path on whole segments, such as `example.api` for `example.api.routes`. Components must be in the repo's component list ([meta/vocabulary.md](../meta/vocabulary.md)); `check` reports an unknown one as a problem on `docspecsite.toml` (the problem is below). Used by `build` for the code pages ([build.md](commands/build.md#what-the-build-does)). |
| `toc-min-headings` | `5` | A whole number of 0 or more. A doc with at least this many `##` sections gets a generated Contents list of its `##` and `###` headings, placed before the first `##` section ([meta/authoring.md](../meta/authoring.md#page-shape)). `0` turns the list off. Applies to the `internal` [site renderer](site.md#renderers) only, since the `sphinx` renderer shows a page's Contents without it, in its side bar or, on an [archive page](site.md#archive-pages), above the text; it is removed with the `internal` renderer. |
| `status-notes` | the default texts | A `[status-notes]` section with one [status note](../meta/glossary.md#status-note) text per status: `specified`, `changed` and `implemented`, each the bold label without `**` and `>`, such as `specified = "Ще не зроблено."`. A status left out keeps its default text ([status-notes.md](status-notes.md)). `check` reports an unknown status, an empty text or one with spaces at its start or end (it could never match a bold label), and two statuses with the same text, and the setting then keeps its defaults; `list` and `build` stop on them. |

The problems `check` reports for `status-notes`:

- `"status-notes" must be a table of status note texts by status`
- `"status-notes" has an unknown status: "done"`
- `"status-notes" text of "specified" must be non-empty text without leading or trailing spaces`, for an empty text, one with spaces at its start or end, and a value that is not text
- `"status-notes" gives "implemented" and "specified" the same text: "Built."`

The problem `check` reports for an unknown component in `code-components`, here `backned` under the key `example.api`:

- `"code-components" of "example.api" has an unknown component: "backned" (add it to architecture/components.md)`, in the same form as for an unknown component in a doc's `components`

## Site

> **Built.**

The `[site]` section holds the settings of the site that `build` draws.
It is optional, and so is each key in it; an unknown key and a value of the wrong kind are treated like those at the top level.

| Key | Default | Meaning |
| -- | -- | -- |
| `renderer` | `"sphinx"` | Which renderer draws the site: `"sphinx"`, the standard one, or `"internal"`, docspecsite's older renderer, kept only while projects move to the standard one. `build --renderer` overrides it for one build ([build.md](commands/build.md#what-the-build-does)). Any other value is a wrong value: `check` reports it and takes `"sphinx"`; `list` and `build` stop on it, as on any wrong value. |

The messages for the `[site]` section, as `check` reports them and as `list` and `build` print them:

- `"site.renderer" must be "sphinx" or "internal"`, for any other value of the `renderer` key
- `unknown setting "site.theme"`, for a key the section does not have, here `theme`, in the same form as for an unknown key at the top level
- `"site" must be a table`, when the `site` key is given a value that is not a table; for `check` the section's settings then take their defaults, and `list` and `build` stop, as on any wrong value

## Code reference

> **Built.**

The `[code-reference]` section holds the newer settings of the [code reference](code-reference.md), the pages generated from the project's Python code; `code-dirs` and `[code-components]` keep their place at the top level ([Settings](#settings)), and `inherited-members` has no effect without `code-dirs`.
It is optional, and so is each key in it; an unknown key and a value of the wrong kind are treated like those at the top level.

| Key | Default | Meaning |
| -- | -- | -- |
| `inherited-members` | `"project"` | Whether a class's entry lists the members the class inherits from its base classes (the classes it derives from): `"project"`, those from base classes in the project's own code (the packages in `code-dirs`), each with a note saying where it is defined ([DSR-18](code-reference.md#requirements)), or `"none"`, no inherited member. A listed inherited member is an element of the inheriting class that a `code:` link in a doc or a role in a docstring can lead to; with `"none"` it is found only where it is defined ([DSR-34](code-reference.md#requirements)). `"none"` is for a project that wants class entries without inherited members, for example so that a `.member` role matches one element instead of several. Used by `build` and `check` ([check.md](commands/check.md#what-the-check-reports)), so they agree. Any other value is a wrong value: `check` reports it and takes `"project"`; `list` and `build` stop on it, as on any wrong value. |

The messages for the `[code-reference]` section, as `check` reports them and as `list` and `build` print them:

- `"code-reference.inherited-members" must be "none" or "project"`, for any other value of the `inherited-members` key
- `unknown setting "code-reference.private-members"`, for a key the section does not have, here `private-members`, in the same form as for an unknown key at the top level
- `"code-reference" must be a table`, when the `code-reference` key is given a value that is not a table; for `check` the section's settings then take their defaults, and `list` and `build` stop, as on any wrong value

## Versioning

The `[versioning]` section says which [backend](glossary.md) gives the versions of the docs, that is, which part of docspecsite reads them from the project's version control ([versioning-backends.md](versioning-backends.md)).
It is optional, and so is each key in it.
Each backend has a section of its own, `[versioning.<backend>]`, with its own keys; only the section of the backend in use is read, so the section of another backend is ignored without a warning.
In the section in use, an unknown key and a value of the wrong kind are treated like those at the top level: `check` reports them, and `list` and `build` stop on a wrong value and warn about an unknown key.

| Key | Default | Meaning |
| -- | -- | -- |
| `backend` | `"auto"` | Where versions come from: `"auto"` (the one backend that recognizes the checked repo, or no versions when none does), `"git"`, `"none"` (no version control), the name a separately installed package gives its backend (such as `"hg"`), or, for a backend its package gives no name, its import path, `"<package.module>:<Class>"`, which says where the backend is inside the package and which that package's documentation gives. A name that no installed backend has, or an import path that cannot be loaded, is a problem for `check`, which then goes on as with `"auto"`; `list`, `build` and `backlinks` stop on it. |

### `[versioning.git]`

| Key | Default | Meaning |
| -- | -- | -- |
| `versions` | `"commits"` | `"commits"`: every commit that touches a doc is a version of it. `"tags"`: only the versions current at tags ([versioning-backends.md](versioning-backends.md#versions-from-tags-only)). |
| `tag-pattern` | none | Required with `versions = "tags"`, so a project always says which tags are its releases: without it, `check` reports a problem and `list`, `backlinks` and `build` stop. The tags that count: a pattern matched against the whole tag name, where `*` stands for any run of characters and `?` for one character, such as `"v*"`. With `versions = "commits"` it has no effect. |
| `file-link` | `"{source-url}/blob/{revision}/{path}"` | The [link pattern](glossary.md) for a file on the repo host: its address, with placeholders that docspecsite fills in ([DSR-42](versioning-backends.md#requirements)). `{source-url}` is the `source-url` setting, `{revision}` the full commit id, and `{path}` the file's path from the repo root. Change it for a host with other addresses, such as GitLab's `"{source-url}/-/blob/{revision}/{path}"`. |
| `dir-link` | `"{source-url}/tree/{revision}/{path}"` | The same for a directory; GitLab: `"{source-url}/-/tree/{revision}/{path}"`. |

A pattern with a placeholder other than these three is a wrong value.

### `[versioning.none]`

| Key | Default | Meaning |
| -- | -- | -- |
| `file-link` | none | The link pattern for a file on the repo host, with `{source-url}` and `{path}` as for git, such as `"{source-url}/blob/main/{path}"`. Without it, there are no source links. Without version control there is no revision, so a pattern with `{revision}` is a wrong value. |
| `dir-link` | none | The same for a directory. |

A backend from another package documents its own keys; its section is named after the backend's name, also when `backend` gives its import path.
