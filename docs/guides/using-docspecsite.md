---
title: Use docspecsite in a project
summary: How a project adds docspecsite — its prek hook, compose services and settings — and how it upgrades to a new release.
layer: guides
status: [implemented, changed]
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
  - behavior/commands/check.md
---

# Use docspecsite in a project

After this guide, the project's commits run `docspecsite check`, and docker compose lists, builds and serves its docs.
A project started from the [docs-driven template](https://github.com/imposeren/docs-driven-template) has all of this already; it only fills in `docspecsite.toml` and bumps the version when it upgrades.
How it works: [architecture/distribution.md](../architecture/distribution.md#how-other-repos-use-docspecsite).

## Before you start

- The project's docs follow the method's layout ([meta/structure.md](../meta/structure.md)): a `docs/` directory with an `index.md` in every directory.
  For docs without the method's layers, see [A repo without the method's layers](#a-repo-without-the-methods-layers).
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

A project adds a layer of its own, such as a folder for experiments, with a `[layers.<name>]` table in `docspecsite.toml` and a folder below `docs/` ([behavior/layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md)).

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

## A repo without the method's layers

`docspecsite` also checks the docs of a repo that does not divide them into the method's layers.

1. Give `docs/` and every folder below it an `index.md` that lists its docs and folders, each with a description, under the heading "Docs in this folder".

2. Add one doc kind that matches every doc to `docspecsite.toml`, as in [The same rules for every doc](../behavior/layers-and-doc-kinds.md#the-same-rules-for-every-doc).

3. Run `docspecsite check`, and fix what it reports.

## Checking files outside `docs/`

> **Changed, not built yet.** Only the links of these files are checked, and an entry that gives no file is not reported.

The check can also cover Markdown files outside `docs/`, such as `CLAUDE.md`: their links, their title and their text ([Files outside docs](../behavior/commands/check.md#files-outside-docs)).
Their front matter is not checked, and they need none.

1. Set the hook's `rev` and the image tag to a release that has the `files_outside_docs` setting ([Upgrading](#upgrading)).
   An older release reports the setting as unknown and checks no doc.

2. List the files in `docspecsite.toml` ([the setting](../behavior/configuration.md#check)):

   ```toml
   [check]
   files_outside_docs = ["CLAUDE.md", "README.md", "tools/**/*.md"]
   ```

   An entry without a wildcard must name a Markdown file that exists.
   A file that may be absent is listed with a wildcard, as in `CLAUDE.local*.md`.

3. Start each of these files with a title, such as `# Guide for agents`, after its front matter when it has one, and keep that the only level-1 heading.

4. In these files, turn each path in backticks that should be checked into a Markdown link.

5. Run `docspecsite check`, fix the problems it reports, and look at its warnings.

To undo this, remove the setting.
Remove it too before going back to an older release.

## Upgrading

1. Read the changes since the pinned tag; a MAJOR bump (MINOR before `v1.0.0`) can make docs that passed fail ([architecture/versioning.md](../architecture/versioning.md#public-interface)).
2. Change the tag in both places: `rev` in `.pre-commit-config.yaml`, and the build context and image name in `compose.yaml`.
3. Run `docker compose build docs` and `prek run --all-files`, and fix what the new release reports.

## Check that it worked

- `prek run docs-check --all-files` passes.
- `docker compose run --rm docs-build` prints `built N pages` and writes `./site`.

## If something goes wrong

> **Changed, not built yet.** An entry of `files_outside_docs` that gives no file is not reported.

- `docs-check` and the compose services disagree: the two tags differ; set both to the same release.
- The image fails on a repo checked out as a git worktree: the worktree's `.git` file points to the main repo's git directory, which the container does not see.
  Mount that directory too, at the same path as on the host (in `compose.yaml`, a `volumes` entry such as `- /home/me/project/.git:/home/me/project/.git`).
- `docspecsite build` says that the packages that draw the site are not installed: `docspecsite` was installed without the image and without its `site` extra.
  Build through the image, or install the extra from the release tag: `docspecsite[site] @ git+https://github.com/imposeren/docspecsite@vX.Y.Z`.
- Every ADR is reported for its file name: `adr_prefix` is missing or not capital letters only.
- `check` reports only invalid settings in `docspecsite.toml`: no doc is checked until they are fixed ([behavior/configuration.md](../behavior/configuration.md#what-an-invalid-setting-does)).
- `check` reports that an entry of `files_outside_docs` gives no file: the docs were checked, and the entry needs a correct path or a wildcard ([Files outside docs](../behavior/commands/check.md#files-outside-docs)).
- Code reference pages are missing and `code:` links do not resolve: `code_dirs` is missing or does not name the directories that hold the packages.
