---
title: History model
summary: How docspecsite turns the history a versioning backend returns into the versions of each doc, resolves version-aware links between them, adds the working copy, and decides with one rule what is a doc and with another what a symlink under docs/ leads to.
layer: architecture
status: changed
code: [docspecsite.history, docspecsite.docs, docspecsite.symlinks, docspecsite.urls, docspecsite.query]
milestone: first-release
priority: must
components: [site, versioning, checks, queries]
tags: [versioning, git, history, links, symlinks]
related:
  - meta/versioning.md
  - behavior/versioning-backends.md
  - behavior/doc-symlinks.md
  - behavior/commands/build.md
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
It also holds the two rules every part asks: what a doc is, and what a symlink under `docs/` leads to.
The rules of the method it implements are in [meta/versioning.md](../meta/versioning.md); how a backend is chosen and what the git and `none` backends do is in [versioning-backends.md](versioning-backends.md).
Requirements are cited as `DSR-N` (docs system requirement), each linked to where it is defined.

## Versions of a doc

With the `none` backend each doc has one version from disk and no `/v/` pages.
The git backend, with `versions = "commits"` (the default), builds it as follows; `versions = "tags"` selects from the same lists ([versioning-backends.md](versioning-backends.md#git-backend)).

- Ordered version list: `git rev-list --first-parent <ref>` (linear, newest first).
- Change list of a path: the commits from that list that add, change or delete the path, from the whole history of the path (`git log --first-parent --format=%H%x00%cI%x00%s <ref> -- <path>`).
- Versions of a doc: the commits of its path's change list that add or change the path ([DSR-4](../behavior/versioning-backends.md#versions-of-a-doc), [DSR-5](../behavior/versioning-backends.md#versions-of-a-doc)).
  A commit that deletes the path is no version, so a path used again after a delete keeps its versions from before the delete ([DSR-6](../behavior/versioning-backends.md#versions-of-a-doc)).
- Content of a version: `git show <commit>:<path>`, decoded as UTF-8 with a leading byte order mark dropped, as `check` reads the working tree.
- Paths in git's output are kept as their bytes, so a name that is not valid UTF-8 still maps back to its file ([behavior/commands/](../behavior/commands/index.md#input-that-cannot-be-used)).
- git runs at the top level of the checked repo, and its `log` output is read with `--no-show-signature`, so a user's `log.showSignature` cannot put gpg output into it.

## Version-aware links

Version-aware link resolution ([DSR-11](../behavior/site.md#rendering)), in core and for every backend: in doc A's version X, a link to B resolves to B's newest version whose position in the backend's linear order is at or after X's position (i.e. not newer than X).
With git commits mode the position is the commit's place in the first-parent list.

- If B has none, link to B's latest and add a "newer doc" marker.
- A link written while B's path was deleted leads to B's version from before the delete, since the deleting commit is no version of B.
- A body link to a target that is not found is text with the "not found" marker, whatever kind of file it names (one marker, since the build cannot tell a deleted doc from a typo or a missing image); `related` and `redirect_to` entries and `Docs:` lines in code do not use this marker.
  [behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does) defines which targets are found.
- `SiteBuilder` puts the found repo file paths together and gives them to the `Resolver` (`docspecsite.urls`): the files of the built revision's tree and, with `--include-worktree`, the non-Markdown files under `docs/` that git sees in the working tree, both read by `Git`.
  The paths of the symlinks that lead to a doc, and of the symlinks and other files left out of the site are not among them; the files that a followed symlinked directory gives are, at their paths below the symlink ([site/index.md](site/index.md#output-layout)).
- The marker is shown in every version; the warning is given only for the latest version of the linking doc.

## Working copy

Uncommitted working-tree changes are rendered as an extra "working copy (uncommitted)" version only when `--include-worktree` is given (useful while writing; never in CI).
A working-tree file counts as changed when git hashes it, with its line-ending conversion and clean filters applied, to a blob other than the one in the ref's tree.
The `build` command in `docspecsite.cli` decides which revision is built when `--ref` is not given: `HEAD`, the checked-out commit, with or without `--include-worktree` ([behavior/commands/build.md](../behavior/commands/build.md#what-the-build-does)); `History` and `SiteBuilder` always get a ref.

## Symlinks in the history

A symlink is never a doc, whatever it leads to ([DSR-39](../behavior/doc-symlinks.md#on-the-site)), and `History` never returns one.
`Git` says of each path whether it is a symlink where it is read: in the built revision's tree (by the tree entry's mode, `120000`), in each change of the history and in the working tree.
From that, `History` leaves out a version in which the path is a symlink; a path that is a symlink at the built revision is no doc of the site, with no pages in any version; a path that is a regular file at the built revision keeps the versions in which it was one.
With `--include-worktree`, a path that is a symlink at the built revision but a regular doc in the working tree is a new uncommitted doc: it gets a working-copy version, its only version.
A path that is a regular doc at the built revision but a symlink in the working tree has no working-copy version, and its committed versions keep their pages.

## What a doc is

One "is a doc" rule in `docspecsite.docs` says what a doc is: a `.md` path under `docs/`, outside the doc templates, that is a regular file with no symlinked directory between it and `docs/`.
Every part that decides whether a path is a doc asks that one rule, and gives it what it knows about the path (the file on disk, or an entry of a tree):

- `History`, for the docs of the built revision, of each change and of the working tree;
- `DocSet`, for the docs that `check`, `list` and `backlinks` read;
- the check's link check (`LinkCheck`), for whether a link's target is a doc, and its index check, for the children an index lists;
- `SiteBuilder`'s copying of the docs files and the `Resolver`'s found files, where a file under `docs/` that is not a doc or a doc template is a file to copy;
- the path lookup of the `backlinks` command, in `docspecsite.query`.

That lookup takes the path as written, relative to `docs/`, and follows no link below the repository root: `..` is worked out on the path's text, and a path that leaves `docs/` that way is no doc.
An absolute path may reach the root itself through symlinks (a shell's working directory below a symlinked parent directory): its shortest ancestor that is the root stands for it.
A `docs/` directory that is itself a symlink is outside this design.

## Following a symlink

One rule says what a symlink under `docs/` leads to, for `check` (whether the symlink is a problem, and its hint) and for the docs files `SiteBuilder` copies; [behavior/doc-symlinks.md](../behavior/doc-symlinks.md#how-a-symlink-is-followed) defines it and shows it as a diagram.
The rule gives one of five kinds (out of the repo, nothing, a doc, a directory, another file) from the end of the symlink's chain alone, never from the symlink's own name.
A chain of symlinks is followed while every step stays inside the repo: a target that is absolute or outside the repo gives "out of the repo", and one that does not exist, or a path already passed on the way from `docs/`, gives "nothing", so no loop of symlinks makes the check or the build run forever ([DSR-39](../behavior/doc-symlinks.md#symlink-loops)).
The symlinks inside a directory that a symlink leads to are followed by the same rule, with the paths already passed carried along; from them and the `.md` files there, the rule also says whether the directory has a doc inside.
The target is looked up where the part reads its other files: on disk for `check`, and for `SiteBuilder` where it copies the docs files from ([site/index.md](site/index.md#output-layout)).

`check` reports each symlink that leads out of the repo, to nothing, to a doc or to a directory with a doc inside once, with its target read from the link, and skips the symlinks inside `docs/meta/templates/`, as it skips templates in every check.
It never reads outside the repo, and takes its kinds and the hint from the rule for following a symlink.
A reported directory is one problem; inside a directory that is not reported, a symlink that leads out of the repo or to nothing is reported at its path below the directory's symlink.
The index check takes no symlink as a directory that needs an `index.md` or as a child to list, and the link check gives a link to a symlink that leads to a doc, to a reported directory or to a `.md` file inside a symlinked directory its own message ([behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports)).

## Where these rules live

The rules on symlinks, found targets and the default revision are stated here, and the rule on changed code files in [code-reference.md](code-reference.md#code-at-the-built-revision), for the parts that hold them today.
The backend contract keeps the same rules in its rows, for the git parts of `History` and `Git` as the git backend ([versioning-backends.md](versioning-backends.md#contract)).

## See also

- [versioning-backends.md](versioning-backends.md) — the backend contract, and the git and `none` backends this history comes from.
- [meta/versioning.md](../meta/versioning.md) — the method's rules on versions, redirects and history.
- [site/index.md](site/index.md) — how the build turns these versions into pages.
- [behavior/doc-symlinks.md](../behavior/doc-symlinks.md) — symlinks under `docs/`, in plain words.
