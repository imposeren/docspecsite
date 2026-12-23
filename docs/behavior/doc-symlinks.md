---
title: Symlinked docs
summary: Which symlinks are allowed under docs/, and what the check, the listings and the site do with the others.
layer: behavior
status: implemented
milestone: hardening
priority: must
components: [checks, site]
tags: [requirements, checks, versioning]
related:
  - behavior/requirements.md
  - behavior/commands/check.md
  - behavior/commands/build.md
  - behavior/commands/backlinks.md
  - scenarios/doc-symlinks.md
  - architecture/history.md
---

# Symlinked docs

A [symlink](glossary.md) is a file that only points to another file or directory.
Under `docs/`, a symlink may only lead to a file in the repo that is not a `.md` file, such as an image that is also used outside the docs.
Any other symlink is one check problem, and the site leaves it out.

A doc reached through a symlink would show the history of the link, not of its text.
This is a limit of docspecsite, not a rule of the docs method ([meta/](../meta/index.md)), which says nothing about symlinks.

## Requirements

This requirement is part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-39** A symlink under `docs/` is allowed when it leads to an existing file inside the repo, in `docs/` or outside it, whose name does not end in `.md`.
  The symlink's own name does not matter.
  Every other symlink is a check problem: one that leads to a `.md` file, to a directory, out of the repo or to nothing.
  A symlink is never a doc: `list` leaves it out, `backlinks` says that it is not a doc, and it has no pages.

## How a symlink is followed

When a symlink leads to another symlink, that one is followed too, as long as every step is a relative path inside the repo.
A target that is an absolute path, outside the repo or missing leads to no file, and neither do symlinks that point to each other.
Following always ends.

The check looks for the target in the working tree (the files as they are now on disk).
The build looks for it where it reads the other files: in the built [revision](glossary.md), or in the working tree for a preview with `--include-worktree`.

## What the check reports

Each symlink that is not allowed is one problem, reported on the symlink.
The check does not look inside a directory that a symlink leads to.
The message and the hint are the same for all of them:

- The message names the target as the symlink stores it, such as `../../vendor/shared.md`, and says that a symlink under `docs/` may only lead to a file in the repo that is not a `.md` file.
- The hint offers to link to the doc in the text instead, to move the file to the symlink's place and put a symlink at the file's old place, or to remove the symlink.

## On the site

The site gets the file that an allowed symlink leads to, never the text of the link.
The build leaves out every other symlink, with one warning that names it.

Where the path of a doc is a symlink, in a commit or in the working tree of a preview, the doc counts as deleted there ([build.md](commands/build.md#what-the-build-does) says what a preview then shows).

## See also

- [scenarios/doc-symlinks.md](../scenarios/doc-symlinks.md) — exact cases.
- [check.md](commands/check.md#requirements) — DSR-20, everything the check validates.
