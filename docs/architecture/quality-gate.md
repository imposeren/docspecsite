---
title: Quality gate
summary: How changes to docspecsite are checked — review against the spec before commit, prek hooks on commit (Ruff, strict Pyrefly, mdformat, and docspecsite checking its own docs from source), and the full test suite before a release.
layer: architecture
status: implemented
milestone: first-release
priority: must
components: [quality-gate]
tags: [quality, git-hooks, review, python]
related:
  - architecture/decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md
  - architecture/decisions/DSS-0003-ruff-and-strict-pyrefly.md
  - architecture/decisions/DSS-0004-pytest-for-tests.md
  - architecture/dev-environment.md
  - architecture/ruff-rules.md
  - guides/contributor-setup.md
---

# Quality gate

docspecsite follows the template's quality gate: **review** before a change is committed, **prek** hooks when committing ([BASE-0002](decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md), an [architecture decision record](../meta/glossary.md#adr)).
CI is not set up for docspecsite yet; until it is, the full checks below run before every release ([versioning.md](versioning.md#releasing)).

## Building blocks

### prek (on commit)

[prek](https://github.com/j178/prek) reads the standard `.pre-commit-config.yaml`. Hooks:

| Hook | Runs | Purpose |
| -- | -- | -- |
| `docs-check` | `uv run docspecsite check`, from this repo's source, on every commit ([distribution.md](distribution.md#prek-hook) says why) | Checks docspecsite's own docs with the code being committed. |
| `mdformat` | mdformat on Markdown, with compact tables and front matter passed through ([BASE-0004](decisions/BASE-0004-mdformat-for-markdown.md)), as the list below the table says | Consistent Markdown; never re-wraps lines. |
| `no-fixed-config-dir` | a pattern check over text files | The Claude Code config directory is written as `${CLAUDE_CONFIG_DIR:-~/.claude}`, never as a fixed path. |
| standard hygiene | prek's built-in hooks: trailing whitespace, EOF newline, YAML validity, large files |  |
| `ruff-check`, `ruff-format` | Ruff lint (with import sorting) and format ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)) | Python style and common bugs. |
| `pyrefly` | `uv run pyrefly check`, strict ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)) | Python types. |
| `uv-lock-check` | `uv lock --check`, when `pyproject.toml` or `uv.lock` is staged | `uv.lock` matches `pyproject.toml`, dependency cooldown included: a lock written by a uv too old to read `[tool.uv]` is rejected ([DSS-0008](decisions/DSS-0008-dependency-cooldown.md)). |

The `mdformat` row in detail:

- Its settings are in `.mdformat.toml`.
- It skips the doc templates in `docs/meta/templates/` and a branch's working notes in `notes/` ([meta/structure.md](../meta/structure.md#outside-docs)), which are not docs.

Where hooks run:

- Ruff and mdformat run in environments that prek creates and pins itself; the Ruff hook's version is kept equal to the Ruff pin in `pyproject.toml`.
- `pyrefly` and `docs-check` need docspecsite's own dependencies, so they run through `uv run` on the host ([dev-environment.md](dev-environment.md)).
  Not in a container: there they would miss git's temporary index of `git commit -a` or `git commit <paths>`, and fail in git worktrees, whose `.git` file points at a host path outside the mount.

The tests are not a hook: `docker compose run --rm test` takes a while, so it runs before handing a change over for review and before every release.

`pre-commit` hooks run on what a commit stages, and a `commit-msg` hook checks the whole project (below).
`git rebase -i` (squash, fixup) does not run them; after a rebase, `prek run --from-ref <base> --to-ref HEAD` checks every file the branch changed.

Commits whose message starts with `wip:` (work in progress) can get different handling by the hooks, such as not running every check.
The project has no such check yet.
One that is added is a `commit-msg` hook, since only that stage sees the message: it skips a `wip:` commit and runs on every other one.
It gets no file names, so it checks the whole project and needs `always_run: true`.
`prek run` leaves out `commit-msg` hooks, so the checks before a release run such a check as a step of its own.
`prek install` installs the `commit-msg` hook next to `pre-commit` (`default_install_hook_types` in [`.pre-commit-config.yaml`](../../.pre-commit-config.yaml)).
Hooks that name no stage do not run a second time there (`default_stages` in the same file).

#### Ruff rule sets

The Ruff rules come from the template's Ruff base, which `pyproject.toml` extends with nothing of its own: [ruff-rules.md](ruff-rules.md) lists them and says what a project may change.
In import sorting, `docspecsite` is first-party, as the tests import it.

### Review (before commit)

Every change is reviewed against the docs it implements before it is committed: does the code do what its `specified` docs say, are statuses honest (`specified` → `implemented`), and does nothing contradict an `implemented` doc ([agents/working-from-specs.md](../agents/working-from-specs.md)).
Agent work gets two reviews, each in a fresh context: a spec review against the docs it implements, and a code review of the code itself ([step 6 of implementing a doc](../agents/working-from-specs.md#implementing-a-specified-doc)).
A change to a rule that docspecsite enforces also needs the matching change in the template's `docs/meta/`, synced into this repo's copy.
A change that alters behavior is also checked live — the changed command is run on a real docs tree and its output inspected — not only through its tests.

## See also

- [distribution.md](distribution.md#prek-hook) — the `docs-check` hook other repos use.
