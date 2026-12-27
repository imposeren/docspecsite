---
title: Versioning backends
summary: How docspecsite reads versions through a pluggable backend — the history-level contract core uses, finding a backend (auto-detection, entry points, import paths), per-backend settings, the two-layer git backend with commits and tags modes, and the versionless none backend.
layer: architecture
status: specified
milestone: later
priority: should
components: [versioning, site, checks, cli]
tags: [versioning, plugins, git, configuration]
related:
  - behavior/versioning-backends.md
  - scenarios/versioning-backends.md
  - behavior/commands/build.md
  - architecture/docs-tooling.md
  - architecture/history.md
  - architecture/decisions/DSS-0005-entry-points-for-backends.md
  - architecture/decisions/DSS-0006-history-level-backend-contract.md
  - architecture/decisions/DSS-0007-git-command-line.md
code: [docspecsite.git, docspecsite.history]
---

# Versioning backends

docspecsite's core (checks, link resolution, cache, pages, version picker, diffs, indexes) works on a finished **version history** that a **versioning backend** returns; it never runs a version control program itself.
A backend is a class behind one history-level contract ([DSS-0006](decisions/DSS-0006-history-level-backend-contract.md), an [architecture decision record](../meta/glossary.md#adr)), found by name through the Python entry-point group `docspecsite.versioning` or loaded from a `package.module:Class` path ([DSS-0005](decisions/DSS-0005-entry-points-for-backends.md)).
docspecsite ships two: `git`, which reads history with the `git` command line ([DSS-0007](decisions/DSS-0007-git-command-line.md)) and is itself built from a history-level class on top of a low-level git class, and `none`, which reads everything from disk and gives each doc one version.
The behavior is in [behavior/versioning-backends.md](../behavior/versioning-backends.md) (DSR-38, DSR-40 to DSR-42).

## Context and scope

Core owns:

- reading `docspecsite.toml` from disk ([docs-tooling.md](docs-tooling.md#configuration)), the top-level `[versioning]` table and the choice of backend;
- version-aware link resolution ([DSR-11](../behavior/site.md#rendering)), from each version's position;
- the cache, pages, picker, diffs, indexes, `llms.txt` and the code reference;
- the `check` rules and `--optional-checks` parsing;
- filling link patterns with `{source_url}` and `{path}`.

Each backend owns:

- validating its own `[versioning.<name>]` table;
- which revisions are versions, with their ids, labels, messages, positions and content keys;
- the doc texts and the files at the built revision (code directories, assets under `docs/`);
- its default link patterns, and the `{revision}` value.

Nothing outside the backends knows about commits, blobs or first-parent history: those are the git backend's terms ([Ways not taken](#ways-not-taken)).
Core stays free of `if backend == "none"` branches: what differs between backends is asked from the backend's capabilities ([Contract](#contract)).

## Requirements fulfilled

- [Choosing a backend, `auto` and a backend chosen by name](../behavior/versioning-backends.md#requirements) (DSR-40): [Finding a backend](#finding-a-backend).
- [The backend named at the start of `build`](../behavior/versioning-backends.md#what-a-project-can-choose): [Start of every command](#start-of-every-command), after step 5.
- [A checked repo that is a subdirectory of a git work tree or has no `docs/`](../behavior/commands/index.md#running-a-command): [Start of every command](#start-of-every-command), step 1.
- [Code that cannot be loaded](../behavior/commands/index.md#code-that-cannot-be-loaded): [Contract](#contract).
- [Problems in the `[versioning]` settings](../behavior/configuration.md#versioning): [Start of every command](#start-of-every-command), step 3, and [Finding a backend](#finding-a-backend).
- [`--ref` and `--include-worktree` per backend](../behavior/versioning-backends.md#rules-and-limits): [Start of every command](#start-of-every-command), step 4.
- [Versions from tags only](../behavior/versioning-backends.md#versions-from-tags-only) (DSR-38): [git backend](#git-backend).
- [Building without version control](../behavior/versioning-backends.md#requirements) (DSR-41): [none backend](#none-backend).
- [Link patterns](../behavior/versioning-backends.md#requirements) (DSR-42): [Contract](#contract), [git backend](#git-backend) and [none backend](#none-backend).
- [A backend with extra software, and a backend from another package](../behavior/versioning-backends.md#rules-and-limits): [Operational notes](#operational-notes).
- [What the build does](../behavior/commands/build.md#what-the-build-does): [Contract](#contract), [git backend](#git-backend), [none backend](#none-backend) and [Start of every command](#start-of-every-command).

## Solution strategy

```mermaid
flowchart LR
    toml["docspecsite.toml (from disk)"] --> select["backend selection"]
    eps["entry points: docspecsite.versioning"] --> select
    path["package.module:Class"] --> select
    select --> backend["selected backend"]
    backend --> history["version history"]
    backend --> files["files at the built revision"]
    history --> core["core: links, cache, pages, picker, diffs, indexes"]
    files --> core
    subgraph gitb["git backend"]
        gh["git history class: commits / tags"] --> gl["low-level git class (today's Git)"]
        gl --> cli["git CLI"]
    end
    backend -.-> gitb
```

## Terms

- **Python optional dependencies**: a named, optional set of dependencies of a Python package, declared under `[project.optional-dependencies]` in its `pyproject.toml` and installed with `package[name]`, such as `docspecsite[<backend>]`.

## Building blocks

### Contract

What every backend provides; the code names are the builder's, and the code reference shows them once built.
Whether it is a protocol or an abstract base class is the builder's call too.

- **name**: the backend's name, which names its settings table.
- **detection**: class-level, whether it can handle a directory (for `auto`), without settings.
- **settings**: parses its `[versioning.<name>]` table into its own settings object, returning settings problems named by their dotted path, in the form of [docs-tooling.md](docs-tooling.md#configuration).
- **capabilities**: which features it has, as the list below says.
- **history**: for the built revision (and, when asked, the working tree): each doc's versions, newest first; the doc texts; the set of doc paths at the built revision.
- **files**: the code directories and the non-Markdown files under `docs/` (assets), as the text below says.
- **repo file paths**: the paths of the repo files a link can lead to, which core's link resolution takes as found ([build.md](../behavior/commands/build.md#what-the-build-does)), as the text below says.
- **link patterns**: default `file_link` and `dir_link` patterns and the `{revision}` value of the built revision.

The contract's **capabilities** part in detail: whether the backend

- has history (versioned pages, picker, diffs, banners);
- accepts a revision (`--ref`), and which one it builds without `--ref` ([build.md](../behavior/commands/build.md#what-the-build-does));
- has a working-copy version (`--include-worktree`).

The contract's **history** part in detail: a backend never returns a symlink as a doc or as a version of one ([DSR-39](../behavior/doc-symlinks.md#on-the-site)).

The contract's **files** part in detail:

- The code directories at the built revision, extracted for griffe.
  Read from a revision, they come without the symlinks inside them, which are named for the build's warnings.
  Read from disk, they include what such symlinks lead to ([build.md](../behavior/commands/build.md#what-the-build-does)).
- The paths in `code_dirs` that are symlinks: read from a revision, they are not extracted but named; read from disk, core's search for packages finds them itself ([code-reference.md](code-reference.md#code-at-the-built-revision)).
  In both cases core treats the code as [code that cannot be loaded](../behavior/commands/index.md#code-that-cannot-be-loaded).
- When the working tree is read, which code files differ from the built revision.
- The non-Markdown files under `docs/` (assets).

An allowed symlink under `docs/` is given as the file it leads to, by the one rule for following a symlink ([history.md](history.md#following-a-symlink)).
Any other is left out and named, so that the build can give the warning for it ([DSR-39](../behavior/doc-symlinks.md#on-the-site)).

The contract's **repo file paths** part in detail: the files at the built revision and, when the working tree is read, the non-Markdown files under `docs/` there.
The path of a symlink under `docs/` that is left out of the files is not among them.

Each **version** carries:

- an id (full revision id; for git the commit SHA);
- a short id (used in `/v/<short-id>.html` URLs and labels);
- a date;
- a message (shown in the picker, its `spec:`/`docs:` prefix stripped by core as today);
- an optional label (git tags mode: the tag name);
- a position in one linear order (0 for the built revision, higher for older ones), with which core resolves [DSR-11](../behavior/site.md#rendering) links, as `History` does today with each commit's position;
- a content key (today's blob SHA; any stable hash of the text) that names cache entries.

The working-copy version keeps today's form (short id `worktree`, position -1).

Today's `docspecsite.history.History` and `Version` become the core side of this: `Version` loses its git `Commit` in favour of the fields above, and the git calls with which `History` loads the versions move into the git backend.

### git backend

Two documented, public extension points:

- **The low-level git class** — today's `docspecsite.git.Git`: the git primitives (resolving a ref, the first-parent list, a path's changes, reading trees and blobs, hashing and listing working-tree files, extracting a tree), plus listing tags (`git for-each-ref refs/tags`, with each tag's peeled commit).
  It runs `git` as today ([history.md](history.md)).
- **The git history class** — the history-level backend: it reads `[versioning.git]`, selects versions and implements the contract by calling the low-level class (template method: version selection here, primitives there).

A plugin can replace only the low-level class (another git library, or a system that stores its data in git) by subclassing the history class with another low-level class, or subclass the history class to change version selection.
Both classes are public API: their method signatures follow the release rules ([versioning.md](versioning.md#public-interface)).

**`versions = "commits"`** is today's history model, unchanged.

**`versions = "tags"`** ([DSR-38](../behavior/versioning-backends.md#versions-from-tags-only)):

1. List the tags matching `tag_pattern` (`fnmatch` on the tag name, as `git tag --list` matches) whose peeled commit is on the built revision's first-parent list; order them by that position.
2. For each doc and each tag, its version is the doc's newest commit at or before the tag's position, taken from the path's change list ([history.md](history.md#versions-of-a-doc)).
   That list keeps the commits that delete the path, which commits mode leaves out when it picks versions.
   Tags mode uses them to see that a doc was deleted at a tag.
   When the doc's newest change at or before the tag deletes its path, the tag gives the doc no version.
   Consecutive tags with the same version give one version, labelled with the first (oldest) of those tags.
3. The version's position is that tag's position, so [DSR-11](../behavior/site.md#rendering) resolution in a version at tag `v2` finds the target's version at `v2`; its id and short id stay the commit's, so URLs equal those of commits mode.
4. Whether commits after the newest tag are versions stays open ([behavior](../behavior/versioning-backends.md#not-decided-yet)).

**Default revision:** without `--ref` the git backend builds `HEAD`, the checked-out commit, whether or not the working tree is read (`--include-worktree`) ([build.md](../behavior/commands/build.md#what-the-build-does)).

**Symlinks:** the git backend tells a symlink by its tree entry's mode in a revision, and by the file itself in the working tree.
It looks up the target of a symlink under `docs/` in the tree of the built revision, or on disk when the working tree is read, which gives the rules of the [contract](#contract)'s **history** and **files** parts.

**Link patterns:** defaults `{source_url}/blob/{revision}/{path}` and `{source_url}/tree/{revision}/{path}`, with `{revision}` the built commit's full SHA.

### none backend

- Capabilities: no history, no revision, no working-copy version.
- History: one version per doc, read from disk under `docs/`, with short id and position fixed, no message.
  A symlink under `docs/` is left out.
  Core renders a versionless doc as it renders the code reference's entry page today: the latest page only, no `/v/` pages, picker, diffs or banner.
- Content key: a hash of the file's bytes (the hash is the builder's choice), so the cache works as for git.
- Files: the `code_dirs` directories and the non-Markdown files under `docs/` from disk (as `--include-worktree` reads them today), leaving out names starting with `.`.
  Symlinks under `docs/` and inside a code directory are given as the [contract](#contract)'s **files** part says.
- Repo file paths: the files on disk under the checked repo, without the symlinks under `docs/` that are left out of the files.
- Link patterns: none by default; `[versioning.none]` may set patterns, and one with `{revision}` is a settings problem.

## Runtime

### Start of every command

1. Stop when `--repo` names no directory, which the argument parser finds, and when the checked repo is a subdirectory of a git work tree: `docspecsite.cli.main` calls `docspecsite.git.Git.require_top_level` before the settings are read, whatever the settings say ([behavior/commands/](../behavior/commands/index.md#running-a-command)).
   Then `check`, `list` and `backlinks`, which read the docs from disk, stop when there is no `docs/`.
   `build` looks for `docs/` in the history it has loaded, since the built revision can have docs that the working tree lacks ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).
2. Read `docspecsite.toml` from disk through the root settings model ([docs-tooling.md](docs-tooling.md#configuration)).
   The `[versioning]` table's `backend` key is read there with the other top-level keys.
3. Select the backend ([Finding a backend](#finding-a-backend)) and let it parse its own table, with problems in that same form, so its problems join the other settings problems ([behavior/configuration.md](../behavior/configuration.md#versioning)).
4. Validate the options that depend on the backend: `--ref` (rejected when the backend takes no revision) and `--include-worktree` (ignored when the backend has no working-copy version).
   An invalid one is a command-line error, exit code 2, through the argument parser's usage error, as for `--parts`.
5. Run the command with the selected backend.

`build` prints the backend line of [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does) before the first page.

### Finding a backend

- **Registered names** come from `importlib.metadata.entry_points(group="docspecsite.versioning")`: each entry maps a name to a backend class.
  docspecsite registers its own `git` and `none` the same way, in `[project.entry-points."docspecsite.versioning"]` of its `pyproject.toml`, so built-in and third-party backends are found by one mechanism.
- **An import path** `package.module:Class` is resolved with `pkgutil.resolve_name`, the standard library's resolver for this `module:attribute` form (the form entry points use), without registering anything.
- **`auto`** asks each registered backend class whether it can handle the checked repo, through a class-level detection method that needs no settings: git, when the `git` program is found and the directory is the top level of a git work tree; a Mercurial plugin, when `.hg/` exists.
  The answers decide as [DSR-40](../behavior/versioning-backends.md#requirements) says; several give an error naming them (exit code 1).
  A built-in backend whose [Python optional dependencies](#terms) are not installed (its imports fail) is left out of `auto`; when named explicitly, the missing dependencies are its error.
  A subdirectory of a git work tree never reaches `auto`: step 1 of [Start of every command](#start-of-every-command) has stopped the command.
- **An explicit name or path is strict:** when the selected backend's own check that it can handle the repo fails, every command stops with an error ([DSR-40](../behavior/versioning-backends.md#requirements)).
- **An unknown name or a path that cannot be loaded** is a settings problem on `backend`, treated as [behavior/configuration.md](../behavior/configuration.md#versioning) says, so `check` reports it and stops, as for any invalid setting.
- Each backend class has a fixed **name**, the one it is registered under by its package; its settings table is `[versioning.<name>]`, also when it is loaded by import path.
  The table of another backend is not read, so it raises no warning.

## Settings and limits

- **`[versioning]` `backend`**: read with the top-level keys by the root settings model ([Start of every command](#start-of-every-command)), resolved in [Finding a backend](#finding-a-backend).
- **`[versioning.<name>]`**: parsed by the selected backend itself ([Contract](#contract)); keys and defaults in [behavior/configuration.md](../behavior/configuration.md#versioning).
- **`[versioning.git]` `versions` and `tag_pattern`**: read by the git history class ([git backend](#git-backend)).
- **`file_link` and `dir_link`**: defaults per backend ([git backend](#git-backend), [none backend](#none-backend)), filled in by core.

## Ways not taken

- **A low-level contract** (resolve, linear revisions, per-path changes, contents, staging, export) with history and version selection in core: smaller backends, but git-shaped, `none` would fake revisions, and tags would become a core feature ([DSS-0006](decisions/DSS-0006-history-level-backend-contract.md)).
- **Reading settings through the version control**: settings stay a light, file-only step read before any backend exists ([docs-tooling.md](docs-tooling.md#configuration)).
- **Backend command options**: options would change with the selected backend; settings tables cover the same needs.

## Interfaces

- Settings: [behavior/configuration.md](../behavior/configuration.md#versioning).
- Commands: `--ref` and `--include-worktree` per backend ([behavior/commands/](../behavior/commands/index.md)).
- Entry-point group `docspecsite.versioning`: name → backend class; a third-party package declares it in `[project.entry-points."docspecsite.versioning"]` of its `pyproject.toml`.

## Operational notes

- A built-in backend with Python dependencies ships them as Python optional dependencies, `docspecsite[<name>]`; git has none, since it only needs the `git` program, which the Docker image already installs.
- A third-party backend is installed next to docspecsite: in the prek hook's `additional_dependencies`, or in a project image built `FROM` docspecsite's image with the package added (the guide is [guides/using-docspecsite.md](../guides/using-docspecsite.md)).
- Each cache root of the build belongs to one backend name, so content keys of different backends never meet ([site/index.md](site/index.md#incremental-builds)).

## Decisions

- [DSS-0005 — Entry points for versioning backends](decisions/DSS-0005-entry-points-for-backends.md)
- [DSS-0006 — History-level backend contract with a layered git backend](decisions/DSS-0006-history-level-backend-contract.md)
- [DSS-0007 — git through its command line, not a git library](decisions/DSS-0007-git-command-line.md)

## See also

- [docs-tooling.md](docs-tooling.md) — the rest of docspecsite, which uses the history this doc describes.
- [meta/versioning.md](../meta/versioning.md) — the method's rules every backend follows.
