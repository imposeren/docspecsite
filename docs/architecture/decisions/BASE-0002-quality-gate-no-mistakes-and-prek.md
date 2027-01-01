---
title: "BASE-0002: Quality gate — review before commit, prek on commit, CI after push"
summary: Changes are reviewed against their specs before they are committed, and automatic checks back the review up, with no push gate.
layer: architecture
status: specified
milestone: later
priority: must
date: 2026-11-16
components: [quality-gate]
tags: [adr, quality, agents]
related:
  - architecture/quality-gate.md
---

# BASE-0002: Quality gate — review before commit, prek on commit, CI after push

## Context

The project is documentation-driven and developed largely with AI agents.
We need (a) fast deterministic checks — especially the docs checks for front matter, links and indexes — and (b) review that understands intent, e.g. "does this code match its spec?", before code reaches the shared remote.

## Options considered

1. **`pre-commit` only** — the original of the config format and the hooks that `prek` also uses, but deterministic only, Python-based and slower.
2. **`prek`** — drop-in `pre-commit` replacement (same config), single fast binary, but also deterministic only.
3. **CI-only review** (e.g. hosted PR review bots) — runs on every push, whatever a contributor skipped locally, but feedback arrives after pushing, and it ties review to a vendor.
4. **`no-mistakes`** — local git-proxy remote running review/test/docs/lint stages with a coding agent in a disposable worktree, auto-fixing mechanical issues, then pushing and opening the PR.
5. **Review before commit** — the change is reviewed against its specs (an agent review in a fresh context, then the maintainer) before it is committed, with `prek` on commit and CI after the push.
   Nothing technical enforces the review.

## Decision

`prek` (2) for commit-time hooks, and review before commit (5).
`prek` runs the same hooks as `pre-commit`, faster and from a single binary.
The review before commit judges a change against its spec before the code reaches the shared remote, which CI-only review cannot do.
CI reruns `prek` as the backstop.
`no-mistakes` (4) was set up and tried on a throwaway branch, then dropped:

- Every change is already reviewed against its specs before it is committed, so the review, test and docs stages of `no-mistakes` repeated checks that had already run.
- What it added beyond that — checking a change live, and running in a clean worktree — is done without it: live checks are part of review, and agents use a Git worktree or a fresh-context reviewer.
- It cost a background daemon, Git 2.40+, workarounds for its handling of `CLAUDE_CONFIG_DIR`, and a script to get past its guard against rewritten history (amend, squash).
- It is not enforced anyway: pushing straight to `origin` skips it, so CI stays the real backstop.

Design: [quality-gate.md](../quality-gate.md).

## Consequences

- Contributors install one host tool for the gate (`prek`).
- A new project has no CI and usually adds it later, so until then nothing reruns the hooks and the tests unless someone runs them by hand ([quality-gate.md](../quality-gate.md#ci-after-push)).
- Review is a step of the workflow, not a mechanism: nothing technical stops an unreviewed push, and CI catches only what `prek` and the tests check.
- If agents later push without the maintainer reviewing each change, a push gate is reconsidered through a new ADR.
