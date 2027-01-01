---
title: Quality gate
summary: How changes to docspecsite are checked on their way into the project, by people, agents and automatic checks.
layer: architecture
status: [implemented, specified]
milestone: first-release
priority: must
components: [quality-gate]
tags: [quality, git-hooks, review, python]
related:
  - architecture/decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md
  - architecture/decisions/DSS-0003-ruff-and-strict-pyrefly.md
  - architecture/decisions/DSS-0004-pytest-for-tests.md
  - architecture/decisions/COV-0001-diff-cover-for-changed-lines.md
  - architecture/dev-environment.md
  - architecture/ruff-rules.md
  - guides/contributor-setup.md
---

# Quality gate

docspecsite follows the template's quality gate: **review** before a change is committed, and **`prek`** hooks when committing ([BASE-0002](decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md), an [architecture decision record](../meta/glossary.md#adr)).
[**CI**](#ci-after-push) after the push becomes the third checkpoint once docspecsite adds it.

## Building blocks

### prek (on commit)

[`prek`](https://github.com/j178/prek), a fast drop-in reimplementation of `pre-commit`, runs these checks on every commit.
[`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) says what each hook runs and for which files, and [`prek`'s docs](https://prek.j178.dev/) say how it works.

| Hook | Checks |
| -- | -- |
| `docs-check` | docspecsite's own docs, checked with the code being committed ([distribution.md](distribution.md#prek-hook)). |
| `mdformat` | Consistent Markdown, never re-wrapping lines ([BASE-0004](decisions/BASE-0004-mdformat-for-markdown.md)). |
| `no-fixed-config-dir` | The Claude Code config directory is written as `${CLAUDE_CONFIG_DIR:-~/.claude}`, never as a fixed path. |
| standard hygiene | Whitespace, YAML validity and large files. |
| `ruff-check`, `ruff-format` | Python style and common bugs ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)). |
| `pyrefly` | Python types ([DSS-0003](decisions/DSS-0003-ruff-and-strict-pyrefly.md)). |
| `uv-lock-check` | `uv.lock` matches `pyproject.toml`, dependency cooldown included ([DSS-0008](decisions/DSS-0008-dependency-cooldown.md)). |

Ruff and `mdformat` run in environments that `prek` creates.
`pyrefly` and `docs-check` need docspecsite's own dependencies, so they run through `uv run` on the host ([dev-environment.md](dev-environment.md)).
Not in a container: there they would miss git's temporary index of `git commit -a` or `git commit <paths>`, and fail in git worktrees, whose `.git` file points at a host path outside the mount.
A rebase does not run the hooks.
[The setup guide](../guides/contributor-setup.md#daily-use) has the command that checks the files of a rebased branch.

The tests are not a hook: `docker compose run --rm test` takes a while, so it runs before handing a change over for review and in the [full checks](../guides/contributor-setup.md#full-checks).
It also writes the report for the [coverage of changed lines](#coverage-of-changed-lines).

Commits whose message starts with `wip:` (work in progress) can get lighter handling by the hooks, such as skipping slow checks.
The project has no such check yet.
One that is added is a `commit-msg` hook, since only that stage sees the message: it skips a `wip:` commit and runs on every other one.
It gets no file names, so it checks the whole project and needs `always_run: true`.
`prek run` leaves out `commit-msg` hooks, so such a check is a step of its own in the [full checks](../guides/contributor-setup.md#full-checks) and, once the project has it, in CI.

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

### Coverage of changed lines

A run of the full suite writes a coverage report, `.coverage-reports/coverage.xml`, which says which lines the tests ran.
A run of a part of the tests does not write it, because it would show lines as missed that other tests cover.
The `test` service writes it with `pytest-cov` when no arguments follow, and measures only `src/docspecsite` ([dev-environment.md](dev-environment.md#services)).

The paths in the report lead to each file from the repo root, such as `src/docspecsite/check.py`.
A path inside a container, such as `/repo/src/docspecsite/check.py`, is not found on the host, so `relative_files` in `pyproject.toml` makes `pytest-cov` write relative ones.

`diff-cover` compares the report with the branch's changed lines ([COV-0001](decisions/COV-0001-diff-cover-for-changed-lines.md)).
Run it from the repo root:

```
uvx diff-cover==12.0.0 .coverage-reports/coverage.xml --compare-branch=main --include-untracked
```

It runs no tests.
It lists the changed lines that no test ran, only in files that the report contains.
The output `No lines with coverage information in this diff.` has two possible causes: the branch changes no measured line, or the paths in the report are wrong.
A file with a wrong path is left out without a message, so after a change to how the report is written, check once that the output names a changed file.

No commit hook and no CI step reads the report.
Which lines need a test, and when the check is run: [agents/working-from-specs.md](../agents/working-from-specs.md#coverage-of-changed-lines).

### Review (before commit)

Every change is reviewed against the docs it implements before it is committed: does the code do what its `specified` docs say, are statuses honest (`specified` → `implemented`), and does nothing contradict an `implemented` doc ([agents/working-from-specs.md](../agents/working-from-specs.md))?
Agent work gets two reviews, a spec review and a code review, each in a fresh context, as [Implementing a `specified` doc](../agents/working-from-specs.md#implementing-a-specified-doc) describes.
The spec review and the maintainer's review also read the project's [review checklist](review-checklist.md) of steps no tool can detect.
A change to a rule that docspecsite enforces also needs the matching change in the template's `docs/meta/`, synced into this repo's copy.
A change that alters behavior is checked through its tests and also live: the changed command is run on a real docs tree, and its output is inspected.

### CI (after push)

> **Not built yet.**
> **Milestone:** `later`

CI (continuous integration) reruns the `prek` hooks and the tests on every push, as the backstop for anything committed without them.
The CI system is the project's own choice, recorded in an ADR.

Until docspecsite has CI, the [full checks](../guides/contributor-setup.md#full-checks) are run by hand.

## See also

- [distribution.md](distribution.md#prek-hook) — the `docs-check` hook other repos use.
