# docspecsite — Claude Code guide

docspecsite checks a repo's docs against the docs-driven method and renders every version of every doc from git history as a static site; projects use it through a prek hook and a Docker image pinned to a release tag. Repo: https://github.com/imposeren/docspecsite.

**This project is documentation-driven: `docs/` is the spec. Code follows docs.**

## Start here

- Doc map: `docs/index.md`.
  Agent guide: `docs/agents/index.md` (read it before non-trivial work).
- Read **summaries first** and go deeper only as needed: `docs/agents/reading-strategy.md`.
- The same part of the system lives at the **same relative path** in each layer: `docs/behavior/…` (what), `docs/scenarios/…` (exact cases, Gherkin), `docs/architecture/…` (how), plus decisions in `docs/architecture/decisions/`.
- The module pages of `docs/reference/code/` are **generated** during the build from the code and docstrings, and the hand-written `index.md` is the entry page.
  Link to them with `code:<dotted.path>`.
- Glossaries: `docs/meta/glossary.md` (doc terms), `docs/behavior/glossary.md` (docspecsite terms), `docs/architecture/glossary.md` (technical).
  Spell out or link terms on first use.
- Step-by-step procedures: `docs/guides/`.
- Milestones: `docs/roadmap.md` (docs carry `milestone` + `priority`, except scenario docs and glossaries).
  Its last row, `later`, holds what is not prioritized.
- Nothing is built from a `draft` or `parked-draft` doc (`docs/meta/lifecycle.md#drafts`).
- Releases: before you make a release tag, do the steps of `docs/architecture/versioning.md#releasing` in order.
  Do not copy how an earlier tag was made: some of them skipped the step that sets `version`.
- How docs are written: `docs/meta/index.md`.
  Templates: `docs/meta/templates/`.
  `docs/meta/` and `docs/agents/` are a copy of the template's; change them in the template first, then sync them here.
- ADRs are numbered `<PREFIX>-NNNN`.
  This repo's prefix is `DSS` (`adr_prefix` in `docspecsite.toml`), and the ADRs that come from the template, such as `BASE-*`, have the prefixes listed in `external_adr_prefixes` (`docs/meta/structure.md#adr-ids`).
- A rule that docspecsite enforces lives in two places: the rule in the template's `docs/meta/`, the enforcement here (`docs/architecture/quality-gate.md#review-before-commit`).

## Hard rules

`docs/agents/index.md#hard-rules` holds the full form of the rules on specs, deleting docs, `status`, technical decisions and committing.
The rules on front matter, links and reviews name the doc that owns them.
The short form here is what every session needs at once.

01. Docs before (or with) code, and code must not contradict an `implemented` doc.
02. **Delete or rename a doc only when the task says so.**
    When the task does not say whether a redirect doc stays in the doc's place, ask.
    The commit message and the links to the doc follow `docs/meta/versioning.md#deleting-and-renaming`.
03. Write docs as the target state in present tense, except in a `draft` or `parked-draft` doc (`docs/meta/lifecycle.md#drafts`).
    No TODOs, change requests or bug reports in docs.
04. Keep `status` honest: `specified` = to do, `changed` = to do over an older form, `implemented` = true in the code.
    A partly built doc lists several and gives the sections that differ status notes (`docs/meta/lifecycle.md#partly-built-docs`).
05. A technical choice not covered by an ADR (architecture decision record, in `docs/architecture/decisions/`) → write an ADR with `status: proposed` and ask.
06. Every doc has front matter (`title, summary, layer, status, components, tags, related`), as `docs/meta/front-matter.md` says.
    Scenario docs and glossaries have no build status (`docs/meta/lifecycle.md#docs-without-a-build-status`).
    Components come from `docs/architecture/components.md`.
07. Body links are relative to the file, and front-matter paths are relative to `docs/`.
    All links must resolve (`docs/meta/linking.md`).
08. Don't commit unless asked.
    Each commit becomes a permanent doc version, so subjects for doc changes describe the spec change (`spec: …`).
09. Before handing code over for review or proposing a commit, run the commit hooks (`prek run` on the staged change) and the tests, get it reviewed in a fresh context against the docs it implements and the triggered items of `docs/architecture/review-checklist.md`, and its code reviewed separately, and check behavior changes live (`docs/agents/working-from-specs.md#implementing-a-specified-doc`, "Review before a commit").
    Say if the review was skipped, and why.
10. Before removing, reverting or rewriting something done for the work under way (in this session or in this branch's earlier commits) because a rule or an instruction seems to call for it, stop and ask.
    An undo the user asks for covers what was done only for the reason they name.
    A fix that is right on its own stays.

## Design and planning (superpowers skills)

Design → specs → plan, as in `docs/agents/working-from-specs.md#designing-before-specifying`, which overrides the skills' defaults.
An idea goes to a draft doc only when the user asks, and an agent may propose it (`docs/agents/working-from-specs.md#sharing-a-draft-or-an-idea`).
A plan for work that touches two or more docs in one layer, or sections of a partly built doc starts with a task brief from the `task-collector` agent (`docs/agents/working-from-specs.md#preparing-a-task-brief`).
Design notes and plans go to the branch's `notes/<topic>/` folder (`docs/agents/working-from-specs.md#designing-before-specifying`), never `docs/superpowers/`.

## Commands (via docker compose; see docs/architecture/dev-environment.md)

```
docker compose run --rm test                               # tests (pytest arguments may follow)
docker compose run --rm lint                               # ruff check
docker compose run --rm format                             # ruff format
docker compose run --rm typecheck                          # pyrefly, strict
docker compose run --rm docs-check                         # validate docs (from this source)
docker compose run --rm docs check --optional-checks code  # also validate references in the code (if the project uses it)
docker compose run --rm docs list --status specified       # what's left to do
docker compose run --rm docs list --status changed         # what's left to redo
docker compose run --rm docs-build && docker compose up docs-serve   # site on http://127.0.0.1:8071
docker compose build dev                                   # after a change to pyproject.toml or uv.lock
docker build -t docspecsite:runtime .                      # the image other repos build
prek run                                                   # commit hooks on the staged change
```

Commit hooks run `pyrefly` and `docspecsite check` through `uv run` on the host; `uv run <tool>` is also a faster shortcut for the commands above.

- When a change edits an older test without a group, move the test into its group's section and mark it.
  The groups are in `docs/architecture/quality-gate.md#test-groups`, and their markers are registered in `pyproject.toml`.

Coverage report: `.coverage-reports/coverage.xml`, written by a run of the full suite (`docker compose run --rm test` without arguments, set in `compose.yaml` and `pyproject.toml`).

Lines that need no test:

- `assert_never` branches, which only an impossible value reaches.
- The bodies of `Protocol` methods, which never run.

Summary of [Coverage of changed lines](docs/architecture/quality-gate.md#coverage-of-changed-lines) (open it only if you need a fact missing here): after a run of the full suite, run `uvx diff-cover==12.0.0 .coverage-reports/coverage.xml --compare-branch=main --include-untracked` from the repo root.
It lists the changed lines that no test ran, only in files that the report contains.
The output `No lines with coverage information in this diff.` means that the branch changes no measured line, or that the paths in the report are wrong.

Status: the `check`, `list`, `backlinks` and `build` commands, the code reference, the Docker image and the prek hook work. The HTTP API reference is specified but not built.

## Agents and skills

- The `spec-writer` agent writes the spec in every layer: behavior, scenarios, UI and architecture docs, `proposed` ADRs, and external platform facts (no code).
- The `task-collector` agent writes the task brief that starts a plan: the docs to build, acceptance criteria, ADRs, open questions, proposed defaults and a reading list (docs only, no code).
- `/new-doc` scaffolds a doc at the right mirrored path with valid front matter.
- `grammar-check` skill — before documents are handed to the user, run it on them.
