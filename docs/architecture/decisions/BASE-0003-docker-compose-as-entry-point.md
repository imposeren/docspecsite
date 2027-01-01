---
title: "BASE-0003: docker compose as the single entry point"
summary: The project's services and tools run through Docker Compose, so that the same commands work on any machine and in CI.
layer: architecture
status: implemented
milestone: foundation
priority: must
date: 2026-11-16
components: [dev-environment]
tags: [adr, docker, compose]
related:
  - architecture/dev-environment.md
---

# BASE-0003: docker compose as the single entry point

## Context

The project should be runnable on any machine and in CI with the same commands, and the same artifacts should be what is released.

## Options considered

1. **Host-native tooling** (language toolchains, local databases) — fastest iteration, but drifts between machines and CI.
2. **Dev containers** — good IDE integration, but tied to specific editors.
3. **Docker Compose services** for every task — one definition used by humans, agents and CI, but Docker becomes mandatory, and file ownership in bind mounts must be handled.

## Decision

Option 3: the same commands then work on any machine and in CI, while host-native toolchains drift and dev containers depend on the editor.
`compose.yaml` defines tool services (docs) and the application stack.
Native toolchains stay optional for speed and IDE support.
The commit hooks are the exception: `prek` runs them on the host ([BASE-0002](BASE-0002-quality-gate-no-mistakes-and-prek.md)), because it creates each hook's environment itself, so a commit needs no container and no language toolchain.
This costs one more host tool.
The way back is a Docker Compose service that runs the same hooks.
Design: [dev-environment.md](../dev-environment.md).

## Consequences

- Docker is mandatory for contributors.
- File ownership in bind mounts must be handled (containers run as host UID/GID).
