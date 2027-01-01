---
title: Set up your machine to contribute
summary: One-time setup for working on docspecsite itself — Docker, `uv`, `prek` and the commit hooks — and the Docker Compose commands used every day.
layer: guides
status: implemented
milestone: first-release
priority: should
components: [quality-gate, dev-environment]
tags: [guide, setup]
related:
  - architecture/dev-environment.md
  - architecture/quality-gate.md
  - agents/claude-code-setup.md
---

# Set up your machine to contribute

After this guide, you can run docspecsite's tests and tools from its source and your commits run the project's hooks.
Why the setup looks like this: [architecture/dev-environment.md](../architecture/dev-environment.md) and [architecture/quality-gate.md](../architecture/quality-gate.md).

## Before you start

- Docker Engine with Compose v2, and Git.
- [`uv`](https://docs.astral.sh/uv/): the `pyrefly` and `docs-check` commit hooks run through it, its `uvx` runs the [coverage check](../architecture/quality-gate.md#coverage-of-changed-lines), and it runs every other command natively too (`uv run pytest`, `uv run docspecsite check`, …).
- [Claude Code](https://claude.com/claude-code), for agent-assisted work ([agents/claude-code-setup.md](../agents/claude-code-setup.md)).

## Steps

1. Install [`prek`](https://github.com/j178/prek) (a single binary).
2. In the repo, run `printf 'UID=%s\nGID=%s\n' "$(id -u)" "$(id -g)" >> .env` once, so containers run as your user ([why](../architecture/dev-environment.md#services)).
3. Run `docker compose build dev`: builds the dev image with the pinned Python and the locked dependencies.
4. Run `uv sync`, then `prek install`: the hooks' environment, and the commit hooks from `.pre-commit-config.yaml`, for each hook type that its `default_install_hook_types` lists.
5. Only if you use Claude Code: put the Pyrefly version that the project pins on your `PATH` ([why](../architecture/decisions/PYRF-0001-pyrefly-language-server.md)).
   Pyrefly finds the project's `.venv`, which `uv sync` creates, on its own, and that gives it the installed libraries.
   There are two ways to put Pyrefly on the `PATH`:
   - From the project's own virtual environment, with [`direnv`](https://direnv.net): write the lines `source_up` and `PATH_add .venv/bin` to `.envrc` in the repo (gitignored), and run `direnv allow`.
     It applies when Claude Code starts in the project directory.
   - Globally, also for sessions started elsewhere: `uv tool install pyrefly==<pinned version>`.

## Daily use

- `docker compose run --rm test` runs the tests; `lint`, `typecheck` and `docs-check` are the other checks, and `docker compose run --rm docs <command>` runs docspecsite itself from the source ([architecture/dev-environment.md](../architecture/dev-environment.md#services)).
- Commit as usual, and the hooks run automatically.
- Before committing, run the tests and get the change reviewed against its docs ([architecture/quality-gate.md](../architecture/quality-gate.md#review-before-commit)).
- Before a branch is merged and before a release, run the [full checks](#full-checks).
- To read the docs as a site: `docker compose run --rm docs-build && docker compose up docs-serve`, then open http://127.0.0.1:8071.
  `docker compose run --rm docs build --include-worktree` shows uncommitted edits.
- After a change to `pyproject.toml` or `uv.lock`, run `docker compose build dev` again.
- After a rebase, run `prek run --from-ref <base> --to-ref HEAD`, which checks every file that the branch changed ([why](../architecture/quality-gate.md#prek-on-commit)).

## Full checks

Until the project has [CI](../architecture/quality-gate.md#ci-after-push), run these by hand before a branch is merged and before a release:

- Every commit hook on all files, with `prek run --all-files`.
- The full test suite, with `docker compose run --rm test` without arguments.

A release has more checks, in [Releasing](../architecture/versioning.md#releasing).

## Check that it worked

- `docker compose run --rm test` passes, and `prek run --all-files` runs every hook and passes on a clean checkout.

## If something goes wrong

- Hooks fail on files you didn't touch: run `prek run --all-files` on a clean `main` to see whether the problem is already there.
- A command fails with an import error after a dependency change: the dev image is out of date; run `docker compose build dev`.
- A docs command stops with "Permission denied" for a file in `site/` or `.docspecsite-cache/`, or one of those folders belongs to another user: the container ran under another user ID than yours.
  Add the two lines to `.env` as in [Steps](#steps), give those folders back with `sudo chown -R "$(id -u):$(id -g)" <folder>`, and run the command again.
