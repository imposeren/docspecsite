---
title: Docs project in a repo subdirectory (removed)
summary: Removed; docspecsite works only on a repo's top level, never on a docs project in a subdirectory of a larger repo.
layer: behavior
status: redirect
components: []
tags: []
related: []
redirect_kind: removed
reason: docspecsite is for simple repos whose docs project is the whole repo, so a docs project in a repo subdirectory is not supported and its requirement DSR-37 is retired.
---

# Docs project in a repo subdirectory (removed)

Removed, and nothing replaces it: docspecsite works only on a repo's top level ([Running a command](commands/index.md#running-a-command)).
docspecsite is for simple repos whose docs project is the whole repo, so a subdirectory of a git repository stops every command with an error, and requirement DSR-37 is retired.
