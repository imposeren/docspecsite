---
title: History model
summary: How docspecsite builds its model of the docs and their versions from the history that a versioning backend returns.
layer: architecture
status: changed
code: [docspecsite.history, docspecsite.docs, docspecsite.links, docspecsite.symlinks, docspecsite.urls, docspecsite.query]
milestone: later
priority: should
components: [site, versioning, checks, queries]
tags: [versioning, git, history, links, symlinks]
related:
  - meta/versioning.md
  - behavior/versioning-backends.md
  - behavior/doc-symlinks.md
  - behavior/commands/build.md
  - behavior/commands/check.md
  - behavior/site.md
  - scenarios/commands/build.md
  - architecture/versioning-backends.md
  - architecture/site/index.md
  - architecture/decisions/DSS-0006-history-level-backend-contract.md
  - architecture/decisions/DSS-0007-git-command-line.md
---

# History model

docspecsite's core works on the version history that the selected versioning backend returns ([versioning-backends.md](versioning-backends.md#contract)).
This doc says how that history becomes the versions of each doc, how a link in one version finds the version of its target, and when the working copy is a version of its own.
It also holds the two rules every part asks: what a doc is, and which file a symlink leads to.
The rules of the method it implements are in [meta/versioning.md](../meta/versioning.md); how a backend is chosen and what the git and `none` backends do is in [versioning-backends.md](versioning-backends.md).
Requirements are cited as `DSR-N` (docs system requirement), each linked to where it is defined.

## Context and scope

The rules on symlinks, found targets and the default revision are stated here, and the rule on changed code files in [code-reference.md](code-reference.md#code-at-the-built-revision).
The backend contract keeps the same rules in its **capabilities**, **history**, **files** and **repo file paths** parts, which the git code of `History` and `Git` implements as the git backend ([versioning-backends.md](versioning-backends.md#contract)).

## Requirements fulfilled

- [Versions per doc from the main line of history](../behavior/versioning-backends.md#versions-of-a-doc) (DSR-4, DSR-5, DSR-6): [Versions of a doc](#versions-of-a-doc).
- [Names that are not valid UTF-8](../behavior/commands/index.md#input-that-cannot-be-used): [Versions of a doc](#versions-of-a-doc), paths kept as bytes.
- [Links in old versions](../behavior/site.md#rendering) (DSR-11): [Version-aware links](#version-aware-links).
- [What the build does](../behavior/commands/build.md#what-the-build-does): [Version-aware links](#version-aware-links), [Links to sibling repos](#links-to-sibling-repos) and [Working copy](#working-copy).
- [Requirements](../behavior/commands/check.md#requirements) (DSR-57): [Links to sibling repos](#links-to-sibling-repos).
- [Links to a sibling repo](../behavior/commands/check.md#links-to-a-sibling-repo): [Links to sibling repos](#links-to-sibling-repos).
- [Requirements](../behavior/doc-symlinks.md#requirements) (DSR-39): [Symlinks in the history](#symlinks-in-the-history), [What a doc is](#what-a-doc-is) and [Following a symlink](#following-a-symlink).
- [How a symlink is followed](../behavior/doc-symlinks.md#how-a-symlink-is-followed): [Following a symlink](#following-a-symlink).
- [What the check reports](../behavior/doc-symlinks.md#what-the-check-reports): [Following a symlink](#following-a-symlink).
- [On the site](../behavior/doc-symlinks.md#on-the-site): [Symlinks in the history](#symlinks-in-the-history) and [Following a symlink](#following-a-symlink).

## Building blocks

### Versions of a doc

With the `none` backend each doc has one version from disk and no `/v/` pages.
The git backend, with `versions = "commits"` (the default), builds it as follows; `versions = "tags"` selects from the same lists ([versioning-backends.md](versioning-backends.md#git-backend)).

- Ordered version list: `git rev-list --first-parent <ref>` (linear, newest first).
- Change list of a path: the commits from that list that add, change or delete the path, from the whole history of the path (`git log --first-parent <ref> -- <path>`).
- Versions of a doc: the commits of its path's change list that add or change the path ([DSR-4](../behavior/versioning-backends.md#versions-of-a-doc), [DSR-5](../behavior/versioning-backends.md#versions-of-a-doc)).
  A commit that deletes the path is no version, so a path used again after a delete keeps its versions from before the delete ([DSR-6](../behavior/versioning-backends.md#versions-of-a-doc)).
- Content of a version: `git show <commit>:<path>`, decoded as UTF-8 with a leading byte order mark dropped, as `check` reads the working tree.
- Paths in git's output are kept as their bytes, so a name that is not valid UTF-8 still maps back to its file ([behavior/commands/](../behavior/commands/index.md#input-that-cannot-be-used)).
- git runs at the top level of the checked repo, and its `log` output is read with `--no-show-signature`, so a user's `log.showSignature` cannot put gpg output into it.

### Version-aware links

Version-aware link resolution ([DSR-11](../behavior/site.md#rendering)), in core and for every backend: in doc A's version X, a link to B resolves to B's newest version whose position in the backend's linear order is at or after X's position (i.e. not newer than X).
With git commits mode the position is the commit's place in the first-parent list.

- When B has no such version, the link leads to B's latest with the marker of a newer doc ([DSR-11](../behavior/site.md#rendering)).
- A link written while B's path was deleted leads to B's version from before the delete, since the deleting commit is no version of B.
- A body link whose target is not found gets the marker that its target is not found, by the rules and the found targets of [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does); the build cannot tell a deleted doc from a typo or a missing image, so there is one marker.
- `SiteBuilder` puts the found repo file paths together and gives them to the `Resolver` (`docspecsite.urls`): the files of the built revision's tree and, with `--include-worktree`, the non-Markdown files under `docs/` that git sees in the working tree, both read by `Git`.
  The paths of symlinks and other files under `docs/` left out of the site are not among them ([site/index.md](site/index.md#output-layout)).
- The `Resolver` gives the marker in every version, and the warning only for the latest version of the linking doc.

### Links to sibling repos

> **Milestone:** `first-release`, `must`
> Only the link element is not built yet: `DocLinks` classifies the links itself.

The link element of `docspecsite.links` ([The link check](docs-tooling.md#the-link-check)) classifies every body link by its form alone, without the settings, so it gives a `SiblingRef` for a [sibling link](../behavior/glossary.md) whether or not the repo is listed.
The link element, and `DocLinks` for a doc, hand these out apart from the local links, so `DocSet` and `backlinks` never see them.
The `[sibling_repos]` setting is applied in two places:

- `LinkCheck` looks the target up on disk, in the folder beside the checked repo's root.
  It first tests whether the sibling repo's folder exists and skips the link when it does not.
  It reads headings only when the target is a Markdown file.
  It follows symlinks there as the file system does, without the rule of `docspecsite.symlinks` ([Following a symlink](#following-a-symlink)).
  A miss is a warning of the kind `link.sibling_target`.
  It is the only part that reads a sibling repo, and it reads only the listed ones.
- `PageLinks` turns the link into a web address from the setting alone, for every version, so a build needs no clone.
  It is told whether a path comes from the doc's text or its front matter, and gives a sibling repo's web address only to links in the text ([What the build does](../behavior/commands/build.md#what-the-build-does)).

The message for a repo that is not listed is written once, in `docspecsite.links`, for both.

### Working copy

With `--include-worktree`, uncommitted working-tree changes are an extra version, marked as the uncommitted working copy ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)).
A working-tree file counts as changed when git hashes it, with its line-ending conversion and clean filters applied, to a blob other than the one in the ref's tree.
The `build` command in `docspecsite.cli` decides which revision is built when `--ref` is not given: `HEAD`, the checked-out commit, with or without `--include-worktree` ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)); `History` and `SiteBuilder` always get a ref.

### Symlinks in the history

`History` never returns a symlink as a doc.
`Git` says of each path whether it is a symlink where it is read: in the built revision's tree (by the tree entry's mode, `120000`), in each change of the history and in the working tree.
From that, `History` leaves out versions and docs as [behavior/doc-symlinks.md](../behavior/doc-symlinks.md#on-the-site) says.

### What a doc is

One "is a doc" rule in `docspecsite.docs` says what a doc is: a `.md` path under `docs/`, outside the doc templates, that is a regular file.
The parts that read `docs/` from disk do not enter a symlinked directory.
These parts ask that one rule, and each gives it what it knows about the path (the file on disk, or an entry of a tree):

- `History`, for the docs of the built revision, of each change and of the working tree;
- `DocSet`, for the docs that `check`, `list` and `backlinks` read;
- `SiteBuilder`'s copying of the docs files and the `Resolver`'s found files, where a file under `docs/` that is not a doc or a doc template is a file to copy;
- the path lookup of the `backlinks` command, in `docspecsite.query`.

The check's link check (`LinkCheck`) does not ask it: it looks only at a target's path and at whether a file is there.

The path lookup of `backlinks` takes the path as written, relative to `docs/`: `..` is worked out on the path's text, and a path that leaves `docs/` that way is no doc.
An absolute path may reach the root itself through symlinks (a shell's working directory below a symlinked parent directory): its shortest ancestor that is the root stands for it.
A `docs/` directory that is itself a symlink is outside this design.

### Following a symlink

One rule in `docspecsite.symlinks` follows a symlink, as [behavior/doc-symlinks.md](../behavior/doc-symlinks.md#how-a-symlink-is-followed) says, and gives the file or directory at the end of its chain, or nothing.
It never reads outside the repo.
Two parts use it:

- `check` uses it to tell whether a symlink under `docs/` is allowed ([DSR-39](../behavior/doc-symlinks.md#requirements));
- `SiteBuilder` copies the file it gives, and leaves out, with a warning, each symlink that is not allowed where the build looks its target up ([site/index.md](site/index.md#output-layout)).

## See also

- [versioning-backends.md](versioning-backends.md) — the backend contract, and the git and `none` backends this history comes from.
- [meta/versioning.md](../meta/versioning.md) — the method's rules on versions, redirects and history.
- [site/index.md](site/index.md) — how the build turns these versions into pages.
- [behavior/doc-symlinks.md](../behavior/doc-symlinks.md) — symlinks under `docs/`, in plain words.
