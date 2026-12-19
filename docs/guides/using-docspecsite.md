---
title: Use docspecsite in a project
summary: How a project adds docspecsite — the docs-check prek hook and the docs compose services, both pinned to one release tag, and docspecsite.toml — and how it upgrades to a new release.
layer: guides
status: [implemented, specified]
milestone: first-release
priority: must
components: [distribution]
tags: [guide, setup]
related:
  - architecture/distribution.md
  - architecture/versioning.md
  - behavior/configuration.md
  - behavior/layers-and-doc-kinds.md
  - behavior/commands/index.md
---

# Use docspecsite in a project

After this guide, the project's commits run `docspecsite check`, and docker compose lists, builds and serves its docs.
A project started from the [docs-driven template](https://github.com/imposeren/docs-driven-template) has all of this already; it only fills in `docspecsite.toml` and bumps the version when it upgrades.
How it works: [architecture/distribution.md](../architecture/distribution.md#how-other-repos-use-docspecsite).

## Before you start

- The project's docs follow the method's layout ([meta/structure.md](../meta/structure.md)): a `docs/` directory with an `index.md` in every directory.
- Docker Engine with Compose v2, git and [prek](https://github.com/j178/prek) on the machine.
- The docspecsite release to use: the latest [release tag](https://github.com/imposeren/docspecsite/tags) ([architecture/versioning.md](../architecture/versioning.md)); the examples below write it as `vX.Y.Z`.

## Steps

1. Add the hook to `.pre-commit-config.yaml`, with the release tag as `rev`:

   ```yaml
   repos:
     - repo: https://github.com/imposeren/docspecsite
       rev: vX.Y.Z # keep equal to the tag in compose.yaml
       hooks:
         - id: docs-check
   ```

2. Add the services to `compose.yaml`, with the same tag in the build context:

   ```yaml
   services:
     docs:
       build:
         # Keep the tag equal to the docspecsite rev in .pre-commit-config.yaml.
         context: https://github.com/imposeren/docspecsite.git#vX.Y.Z
       image: docspecsite:vX.Y.Z
       profiles: [docs]
       user: "${UID:-1000}:${GID:-1000}"
       volumes:
         - .:/repo
       working_dir: /repo

     docs-check:
       extends: docs
       command: ["check"]

     docs-build:
       extends: docs
       command: ["build"]
   ```

   Any static file server can serve `./site`; the template's `docs-serve` service uses Caddy.

3. Add `docspecsite.toml` at the repo root, with at least the project's ADR prefix and its web URL ([behavior/configuration.md](../behavior/configuration.md)):

   ```toml
   adr_prefix = "APP"
   source_url = "https://github.com/example/project"
   ```

   With Python code, also `code_dirs` (e.g. `["src"]`) and `[code_components]`.
   The site is drawn by the standard `sphinx` renderer; to keep the older site for now, add `[site]` with `renderer = "internal"` ([behavior/configuration.md](../behavior/configuration.md#site)), which a later release removes.

4. Add `/site/` and `/.docspecsite-cache/` to `.gitignore`.

5. Run `prek install`.

## Daily use

- Commit as usual; `docs-check` runs on every commit.
- `docker compose run --rm docs list --status specified` — any docspecsite command ([behavior/commands/](../behavior/commands/index.md)).
- `docker compose run --rm docs-build` builds `./site`, which `docs-serve` serves from the repo mounted read-only.
- `docker compose run --rm docs build --include-worktree` shows uncommitted edits.

## Adding a layer

> **Not built yet.**

A project adds a layer of its own, such as a folder for experiments, with a table in `docspecsite.toml` and a folder below `docs/` ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md)).

1. Create `docs/<name>/` with an `index.md`.
   The layer's name is the folder's name: lowercase letters, digits and hyphens.

2. Add `[layers.<name>]` to `docspecsite.toml` and set the rule options the layer needs ([the rule options](../behavior/layers-and-doc-kinds.md#the-rule-options)), such as the statuses its docs may have, whether they have a build status, and which front-matter fields they need:

   ```toml
   [layers.experiments]
   statuses = ["planned", "running", "concluded"]
   build_tracked = false
   required_fields = ["title", "summary", "layer", "status", "components", "tags", "related"]
   code_links = "unchecked"
   ```

   An empty table makes the layer known, with the method's defaults for every option.

3. Give the docs the layer's name in their `layer` field and a `status` from the table's `statuses` list.

4. For a group of docs of the layer that needs other rules, add `[doc_kinds.<name>]` with a `match` list of globs, relative to `docs/`.
   When two kinds give one doc different values for an option, `check` reports a conflict, and a higher `priority` key on one kind settles it ([kind conflicts](../behavior/layers-and-doc-kinds.md#kind-conflicts)).

5. Run `docspecsite check`.
   A wrong table is an invalid setting: the problems name the key by its dotted path, and no doc is checked until they are fixed ([what each problem names](../behavior/layers-and-doc-kinds.md#what-each-problem-names)).

A project with no such tables is checked as before.

## Upgrading

1. Read the changes since the pinned tag; a MAJOR bump (MINOR before `v1.0.0`) can make docs that passed fail ([architecture/versioning.md](../architecture/versioning.md#public-interface)).
2. Change the tag in both places: `rev` in `.pre-commit-config.yaml`, and the build context and image name in `compose.yaml`.
3. When the project's `docspecsite.toml` is from an earlier release, rename its keys by hand ([Renamed keys](#renamed-keys)).
4. Run `docker compose build docs` and `prek run --all-files`, and fix what the new release reports.

### Renamed keys

The keys and the warning kinds that had a hyphen are written with an underscore, and a key in the old form is an unknown setting that `check` reports and stops on.
Rename each one in `docspecsite.toml`.
The values, the layer names and the command-line options (`--fail-on`) keep their form.

- Top level: `adr-prefix` to `adr_prefix`, `external-adr-prefixes` to `external_adr_prefixes`, `source-url` to `source_url`, `code-dirs` to `code_dirs`, `code-components` to `code_components` (the table `[code-components]` too), `toc-min-headings` to `toc_min_headings`, and the tables `[status-notes]` to `[status_notes]` and `[code-reference]` to `[code_reference]`.
- In `[code_reference]`: `inherited-members` to `inherited_members`.
- In `[check]`: `fail-on` to `fail_on`.
- In the tables of the warning kinds: `extra-abbreviations` to `extra_abbreviations` and `sentence-end` to `sentence_end`.
- The warning kinds, which are also the names of the tables below `[check.warnings]`: `text.line-length` to `text.line_length`, `text.nested-parentheses` to `text.nested_parentheses`, `text.sentences-per-line` to `text.sentences_per_line`, `text.table-cell-length` to `text.table_cell_length`, `code.ambiguous-role` to `code.ambiguous_role` and `front-matter.ignored-build-status` to `front_matter.ignored_build_status`.
  `doc.size` keeps its name.

Run `docspecsite check` afterwards: it names every setting that is still wrong, by its dotted path, and checks no doc until they are fixed.

## Check that it worked

- `prek run docs-check --all-files` passes.
- `docker compose run --rm docs-build` prints `built N pages` and writes `./site`.

## If something goes wrong

- `docs-check` and the compose services disagree: the two tags differ; set both to the same release.
- The image fails on a repo checked out as a git worktree: the worktree's `.git` file points to the main repo's git directory, which the container does not see.
  Mount that directory too, at the same path as on the host (in `compose.yaml`, a `volumes` entry such as `- /home/me/project/.git:/home/me/project/.git`).
- Every ADR is reported for its file name: `adr_prefix` is missing or not capital letters only.
- `check` reports only problems on `docspecsite.toml`: a setting is invalid, such as a key still in its old hyphen form, and no doc is checked until it is fixed ([behavior/configuration.md](../behavior/configuration.md#what-an-invalid-setting-does)).
- Code reference pages are missing and `code:` links do not resolve: `code_dirs` is missing or does not name the directories that hold the packages.
