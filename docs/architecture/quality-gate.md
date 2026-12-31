---
title: Quality gate
summary: How changes to docspecsite are checked on their way in — the review against the spec, commit hooks and the tests before a release.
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

[prek](https://github.com/j178/prek), a fast drop-in reimplementation of `pre-commit`, runs these checks on every commit.
[`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) says what each hook runs and for which files, and [prek's docs](https://prek.j178.dev/) how it works.

| Hook | Checks |
| -- | -- |
| `docs-check` | docspecsite's own docs, checked with the code being committed ([distribution.md](distribution.md#prek-hook)). |
| `mdformat` | Consistent Markdown, never re-wrapping lines ([BASE-0004](decisions/BASE-0004-mdformat-for-markdown.md)). |
| `no-fixed-config-dir` | The Claude Code config directory is written as `${CLAUDE_CONFIG_DIR:-~/.claude}`, never as a fixed path. |
| standard hygiene | Whitespace, YAML validity and large files. |
| `ruff-check`, `ruff-format` | Python style and common bugs ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)). |
| `pyrefly` | Python types ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)). |
| `uv-lock-check` | `uv.lock` matches `pyproject.toml`, dependency cooldown included ([DSS-0008](decisions/DSS-0008-dependency-cooldown.md)). |

Ruff and mdformat run in environments that prek creates.
`pyrefly` and `docs-check` need docspecsite's own dependencies, so they run through `uv run` on the host ([dev-environment.md](dev-environment.md)).
Not in a container: there they would miss git's temporary index of `git commit -a` or `git commit <paths>`, and fail in git worktrees, whose `.git` file points at a host path outside the mount.
A rebase does not run the hooks, so after one `prek run --from-ref <base> --to-ref HEAD` checks every file the branch changed.

The tests are not a hook: `docker compose run --rm test` takes a while, so it runs before handing a change over for review and before every release.
It also writes a coverage report ([dev-environment.md](dev-environment.md#services)), which no check reads: it shows whether tests ran the lines that a change adds or edits.

Commits whose message starts with `wip:` (work in progress) can get lighter handling by the hooks, such as skipping slow checks.
The project has no such check yet.
One that is added is a `commit-msg` hook, since only that stage sees the message: it skips a `wip:` commit and runs on every other one.
It gets no file names, so it checks the whole project and needs `always_run: true`.
`prek run` leaves out `commit-msg` hooks, so the checks before a release run such a check as a step of its own.

#### Ruff rule sets

The Ruff rules come from the template's Ruff base, which `pyproject.toml` extends with nothing of its own: [ruff-rules.md](ruff-rules.md) lists them and says what a project may change.
In import sorting, `docspecsite` is first-party, as the tests import it.

### Test groups

Each new test has one of three groups by importance, so that a reviewer can read the main ones first.
The group is a pytest marker on the test, and the tests of a group stand together in their file under its heading:

| Marker | Heading in the test file | Tests of |
| -- | -- | -- |
| `main_case` | `# ---- Main cases ----` | Normal use, security, or an edge case whose failure does real harm. |
| `side_case` | `# ---- Side cases ----` | What can happen in normal use, but does little harm when it fails. |
| `rare_case` | `# ---- Rare cases ----` | What happens only when someone breaks the setup on purpose. |

A test without a group is older than the groups, and gets one when a change edits it.
A rare case is not written by default, and one that stays has a comment that says why.

### Review (before commit)

Every change is reviewed against the docs it implements before it is committed: does the code do what its `specified` docs say, are statuses honest (`specified` → `implemented`), and does nothing contradict an `implemented` doc ([agents/working-from-specs.md](../agents/working-from-specs.md)).
Agent work gets two reviews, each in a fresh context: a spec review against the docs it implements, and a code review of the code itself ([step 6 of implementing a doc](../agents/working-from-specs.md#implementing-a-specified-doc)).
The spec review and the maintainer's review also read the project's [review checklist](review-checklist.md) of steps no tool can detect.
A change to a rule that docspecsite enforces also needs the matching change in the template's `docs/meta/`, synced into this repo's copy.
A change that alters behavior is also checked live — the changed command is run on a real docs tree and its output inspected — not only through its tests.

## See also

- [distribution.md](distribution.md#prek-hook) — the `docs-check` hook other repos use.
