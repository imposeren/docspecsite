---
title: Distribution — the Docker image and the prek hook
summary: How other repos get docspecsite — the runtime Docker image, the docs-check prek hook, and how a project pins both.
layer: architecture
status: changed
milestone: later
priority: should
components: [distribution]
tags: [docker, prek, releases, distribution]
related:
  - behavior/distribution.md
  - architecture/versioning.md
  - architecture/dev-environment.md
  - architecture/quality-gate.md
  - architecture/versioning-backends.md
  - architecture/decisions/DSS-0002-single-python-toolchain.md
  - architecture/decisions/DSS-0013-site-packages-as-an-extra.md
  - guides/using-docspecsite.md
---

# Distribution — the Docker image and the prek hook

Other repos use docspecsite in two ways, both taken straight from this repo at a release tag, with no registry: a Docker image for `list`, `build` and any other command, and a prek hook that runs `docspecsite check` on every commit.
A project pins one release tag for both.
What projects can rely on is in [behavior/distribution.md](../behavior/distribution.md), whose requirements this doc cites as `DSR-N` (docs system requirement); how releases are named is in [versioning.md](versioning.md).

## Requirements fulfilled

- [Building and serving through a Docker image built from a release tag](../behavior/distribution.md#requirements) (DSR-22): [Docker image](#docker-image).
- [The check as a prek hook pinned to a release tag](../behavior/distribution.md#requirements) (DSR-21): [prek hook](#prek-hook).
- [Few packages, each for a stated reason, and a new one a recorded decision](../behavior/distribution.md#requirements) (DSR-23): the reasons are kept in [docs-tooling.md](docs-tooling.md#dependencies), and which install has the optional packages is in [Docker image](#docker-image) and [prek hook](#prek-hook).

## Building blocks

### Docker image

The `Dockerfile` at the repo root has two targets.
The default, `runtime` (the last stage), is the image other repos use for `list`, `build` and any other command ([DSR-22](../behavior/distribution.md#requirements)):

- Base: the official uv image; uv installs Python from `.python-version` ([DSS-0002](decisions/DSS-0002-single-python-toolchain.md)), plus `git` from Debian.
- `docspecsite` is installed from the locked dependencies as a regular (non-editable) package into `/opt/venv`, without the development group and with the `site` extra ([DSS-0013](decisions/DSS-0013-site-packages-as-an-extra.md)), so the image holds both renderers.
- The vendored Mermaid bundle is in `/opt/docspecsite-vendor`, named by `DOCSPECSITE_VENDOR_DIR`.
- The entrypoint is `docspecsite` and the working directory is `/repo`.
  `git config --system --add safe.directory /repo` is set, so the image works for any user ID.

The image holds the built-in backends; a project that uses a third-party backend builds its own image `FROM` this one with the backend's package added ([versioning-backends.md](versioning-backends.md#operational-notes)).
A project builds it with docker compose straight from this repo's git URL at a release tag (`build: context: https://github.com/imposeren/docspecsite.git#vX.Y.Z`) and bind-mounts its own repo at `/repo`; no registry is involved.
Only `src/` and the files uv installs from are copied into the image (`.dockerignore`).

The `dev` target shares the base (Python, git, Mermaid) and installs every dependency group, with docspecsite editable from `/repo`.
It also installs the CA certificates that git needs to fetch a dependency from its repo.
docspecsite's own `compose.yaml` runs its tests, lint, type check and docs from the `dev` target ([dev-environment.md](dev-environment.md)).

### prek hook

`.pre-commit-hooks.yaml` defines one hook, `docs-check`: `docspecsite check` with `language: python`, so prek installs docspecsite from this repo at the pinned tag into an environment of its own, with its dependencies but without the `site` extra, which `check` never imports ([DSS-0013](decisions/DSS-0013-site-packages-as-an-extra.md)).
prek installs from `pyproject.toml`, not from `uv.lock`, so a package that the image also holds may have another version in the hook: a package pinned to an exact version in `pyproject.toml` matches, the others may be newer than the image's.
A third-party backend is added to the hook's environment through `additional_dependencies`.
It runs on every commit (`always_run`, no file names passed) ([DSR-21](../behavior/distribution.md#requirements)).
`check` reads the whole `docs/` tree and the [listed outside files](check-warnings.md#listed-outside-files), not the staged files, so it needs no file names.
A commit that only deletes or renames a doc can break links in the docs that stay ([DSR-6](../behavior/versioning-backends.md#versions-of-a-doc)).
prek passes no deleted files to a hook, so a `files:` filter would skip exactly that commit.

## Interfaces

### How other repos use docspecsite

A project pins one docspecsite release tag in two places, kept equal: the `rev` of the hook repo in `.pre-commit-config.yaml`, and the tag in the `docs` service's build context in `compose.yaml`.
Its settings are in its own `docspecsite.toml`.
Step by step: [guides/using-docspecsite.md](../guides/using-docspecsite.md).
How releases are named: [versioning.md](versioning.md).

docspecsite checks its own docs with its own source, not a release: its `.pre-commit-config.yaml` runs `uv run docspecsite check` ([quality-gate.md](quality-gate.md)).

## See also

- [behavior/distribution.md](../behavior/distribution.md) — what projects get, in plain words.
- [guides/using-docspecsite.md](../guides/using-docspecsite.md) — setting docspecsite up in a project, step by step.
- [dev-environment.md](dev-environment.md) — the `dev` image and working on docspecsite itself.
