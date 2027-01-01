---
title: "BASE-0005: Semantic versions tied to public-interface compatibility, defined only by git tags"
summary: Releases get semantic versions tied to the compatibility of the project's public interface, defined only by Git tags.
layer: architecture
status: specified
date: 2026-11-16
components: [deploy]
tags: [adr, versioning, releases, semver]
related:
  - architecture/versioning.md
---

# BASE-0005: Semantic versions tied to public-interface compatibility, defined only by git tags

## Context

Releases need names, and what a version means has to be defined.
A project has a public interface that others depend on (an HTTP API, a library, a command line, a file format), so "incompatible change" is something a release can be judged by.
Package managers can bump a version in a project file but do not choose a scheme.

## Options considered

**Scheme**

1. **SemVer** (`v1.4.2`): MAJOR/MINOR/PATCH by compatibility.
   It is meaningful when something depends on you, but someone has to judge compatibility at each release.
2. **CalVer** (`v2026.11.0`): by release date.
   It is simple for continuously deployed apps, but says nothing about compatibility.
3. **No versions**, commit IDs only: releases and rollbacks have no names.

**Source of truth**

1. **The Git tag**, with the build deriving the version from it: nothing to edit per release, but a build needs the tag to know its version.
2. **A project file** (such as a package manifest), bumped and then tagged: two places to keep in sync.

## Decision

- **SemVer**, with MAJOR defined by incompatible changes to the project's public interface, because others depend on that interface.
  Before `v1.0.0`, incompatible changes bump MINOR.
- **The Git tag** `vMAJOR.MINOR.PATCH` on `main` is the only source of truth, so the version is set in one place.
  The build derives the version from it.
- Details: [versioning.md](../versioning.md).

## Consequences

- Whoever tags a release decides the bump by checking how the public interface changed since the last tag.
  A check can later flag a change that looks incompatible.
- No version-bump commits.
- How each project recognizes an incompatible change (e.g. a diff of a committed API schema) is part of its own architecture docs.
