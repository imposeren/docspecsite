---
title: "COV-0001: diff-cover for the coverage of changed lines"
summary: Which changed lines the tests ran is checked with `diff-cover`, run by hand on the host with `uvx`.
layer: architecture
status: implemented
milestone: foundation
priority: should
date: 2026-12-31
components: [quality-gate, dev-environment]
tags: [adr, quality, tests, coverage]
related:
  - architecture/quality-gate.md
  - architecture/dev-environment.md
---

# COV-0001: diff-cover for the coverage of changed lines

Which of a branch's changed lines no test ran is checked with `diff-cover`, on the coverage report that a run of the full test suite writes.
The check runs by hand on the host with `uvx`, at a pinned version.

## Context

Passing tests do not show that they ran the lines a branch changes.
A coverage report does, but it covers the whole project, so someone has to compare it with the branch's changes.
The project can be in any language, and a new project has no CI ([quality-gate.md](../quality-gate.md#ci-after-push)), so the check must read the reports of different test tools and run on a contributor's machine.
It should need no server and no outside account, and leave little for each project to maintain.

## Options considered

The tool:

1. **`diff-cover`**: it reads four report formats (Cobertura, Clover, JaCoCo and LCOV), runs locally with one command, and needs no server and no CI.
   But it needs `uv` where it runs, and the network when `uv` has not cached it yet.
2. **A total threshold of the test tool**, such as `--fail-under` of `coverage.py`: it needs no extra tool.
   But it measures the whole project and not the change, and each language has its own.
3. **A hosted service with patch coverage**, such as Codecov or Coveralls: it shows the result in the pull request, with history.
   But it needs CI, which a project usually gets later, and an outside account.
4. **SonarQube's coverage of new code**: it comes together with other code checks in one report.
   But it needs a server.

Where the check runs:

1. **On the host with `uvx`**: one pinned command works in every language, with no image or service to keep, and nothing is added to `compose.yaml`.
   But `uv` joins the host tools, and a report written in a container must hold paths that also lead to the files on the host.
2. **As a Docker Compose service with the repo at `/repo`**: the check then runs like the project's other tools, and the host needs no `uv`.
   But it adds an image with Git and `diff-cover` and a service to keep.

## Decision

`diff-cover`, run on the host with `uvx`: it is the only one of the four tools that measures the change itself with no server, no account and no CI.
How to run it is in the section "Coverage of changed lines" of [quality-gate.md](../quality-gate.md).

The check runs on the host with `uvx`, which departs from [BASE-0003](BASE-0003-docker-compose-as-entry-point.md): there, the project's tools are Docker Compose services, and only `prek` runs on the host.
The check gets this exception because it is one pinned command that is the same in every language, and nothing that is built or released depends on it.
A service would need an image with Git and `diff-cover`, kept in each project's own `compose.yaml`.

## Consequences

- Whoever runs the check needs `uv` on the host, and the network the first time.
- The report must name files by paths that lead to them from the repo root, also when the tests run in a container.
- A later pin does not reach an existing project, which raises it by hand in `CLAUDE.md` and in the section "Coverage of changed lines" of [quality-gate.md](../quality-gate.md).
- The way back is a Docker Compose service that runs the same command with the repo at `/repo`.
  A new ADR then supersedes this one, the command changes in those two files, and `uv` leaves the host tools.
- This ADR comes with the template's coverage option: only projects that named a coverage report hold it.
