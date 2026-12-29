---
title: Commands
summary: What the docspecsite commands share, such as the repo they work on and input they cannot use, with a doc for each of `check`, `list`, `backlinks` and `build`.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
code: [docspecsite.cli]
components: [cli, versioning, checks, queries, site]
tags: [cli, checks, rendering]
related:
  - scenarios/commands/index.md
  - behavior/commands/check.md
  - behavior/commands/list.md
  - behavior/commands/backlinks.md
  - behavior/commands/build.md
  - behavior/configuration.md
  - behavior/versioning-backends.md
  - behavior/limits.md
  - behavior/requirements.md
  - architecture/docs-tooling.md
---

# Commands

docspecsite is used through one command line with four commands: `check` validates the docs, `list` and `backlinks` answer queries about them, and `build` renders the site.
This doc gives what the commands share: how they are run, the list of commands, input that cannot be used, code that cannot be loaded and output into a pipe that closes early.
Each command's options, output and exit codes are in a doc of its own.

## Running a command

> **Changed, not built yet.** Git is the only version control.
> **Milestone:** `later`, `should`

`docspecsite [--repo DIR] <command> [options]` works on the docs of one repo: the current directory, or `DIR` given with `--repo` (the [checked repo](../glossary.md)).
docspecsite works only on a repo's top level: `docs/` and `docspecsite.toml` are at the top of the checked repo, never in a subdirectory of a larger repo.
Git submodules and repositories nested inside the checked repo are not supported.

A command stops before it reads the settings in the cases below.
Each gives one message on stderr (the command's error output), in which `<dir>` is the full path of the checked repo:

- **`DIR` is not a directory**, because nothing is there or because it is a file: a command-line error (below) that says `not a directory: <DIR>`, with exit code 2.
  An empty `DIR` (for example from an unset variable in a script) is the same error, and it says `not a directory: "" (an empty path)`.
- **The checked repo is a subdirectory of a git repository**, whatever the `backend` setting: exit code 1 and the line below, in which `<top>` is the full path of the repository's top level.
  `docspecsite: <dir> is inside a git repository but not at its top level: run docspecsite from <top>`
- **The checked repo has no `docs/` directory**, for `check`, `list` and `backlinks`: exit code 1 and the line `docspecsite: no docs/ in <dir>`.
  A symlink named `docs` is not such a directory, whatever it leads to.
  `build` looks for `docs/` in the revision it builds ([build.md](build.md#what-the-build-does)).

At a repo's top level, every command reads `docspecsite.toml` from disk first ([configuration.md](../configuration.md)), then picks the [versioning backend](../glossary.md), the part of docspecsite that reads the project's version control ([versioning-backends.md](../versioning-backends.md)).
These stop every command with an error and exit code 1: a backend chosen by name that cannot read the checked repo (such as `git` outside a git repository), and `auto` finding more than one backend that recognizes it.
`list`, `build` and `backlinks` also stop when `backend` names no installed backend; `check` reports that as a problem ([configuration.md](../configuration.md#versioning)).
`docspecsite --version` prints the installed version.
A command-line error (an unknown option, or an option value that is not valid, such as an unknown name in `--parts` or `--optional-checks`) stops the command before it starts, with a usage message on stderr and exit code 2.

- `check [--optional-checks C,…] [--no-hints] [--fail-on N | --strict]`: Runs every check ([DSR-20](check.md#requirements), [DSR-33](../docs-format.md#requirements)) on the working tree (the files as they are now on disk).
  Its options are listed below the list.
- `list [--layer L] [--status S] [--component C] [--tag T] [--milestone M] [--priority P] [--format text|json]`: Prints the docs that match every given filter, from the working tree ([DSR-17](list.md#requirements)).
- `backlinks <path> [--format text|json]`: Prints the docs that link to `<path>` through body links, `related`, `redirect_to` or `superseded_by`, from the working tree ([DSR-28](backlinks.md#requirements)).
- `build [--ref REF] [--out site] [--parts P,…] [--renderer R] [--include-worktree] [--strict]`: Renders the static site with the chosen [renderer](../site.md#renderers); with version control, from the history of a [ref](../glossary.md), by default the commit that is checked out ([DSR-7](../site.md#rendering) … [DSR-19](../code-reference.md#requirements)).

The options of `check`:

- `--no-hints` leaves out the hint lines under the problems ([DSR-51](check.md#requirements)).
- `--fail-on N` makes warnings at level `N` or above fail the check, and `--strict` is `--fail-on 1` ([check](check.md#warnings)).
- `--optional-checks` adds the optional checks it names ([check](check.md#what-the-check-reports), [DSR-36](check.md#requirements)).

## Input that cannot be used

> **Changed, not built yet.** The check reads no listed outside files.

Input that docspecsite cannot use never ends a command with an error trace.
The cases below are the ones docspecsite handles; for text that is not UTF-8, anything else is outside what it supports ([limits.md](../limits.md#text-that-is-not-utf-8)).
`check` gives one problem and `build` one warning, each naming the file (with the line, when there is one) and the reason; that thing is left out, and the rest goes on.
The build's warning also says that the thing is left out.

The known cases, each with what its reason says:

- A link with nothing after `code:`, such as `[see](code:)`, in the text of a doc or of a [listed outside file](check.md#files-outside-docs): the `code:` link has no target.
  In a doc, it is shown as its text, with no link and no marker.
  `build` warns about it only for the doc's latest version, as for an unresolvable link.
  In a docstring, every `code:` link is a problem of the code check, whatever comes after `code:` ([check.md](check.md#what-the-check-reports)).
- A file under `docs/`, a doc or any other file, whose name is not valid UTF-8: the name is not valid UTF-8, which breaks links to the rendered page.
  The build gives it no page and does not copy it; `list` still lists such a doc, and `backlinks` finds no links to it, since a link is text and cannot name it.
  Wherever such a name is printed, each byte that is not UTF-8 shows as `\x` and two hex digits, such as `docs/guides/caf\xe9.md`.
  Outside `docs/`, such as in the code, a file is read under its name as it is.
- A listed outside file that is not valid UTF-8: the text is not valid UTF-8 ([Files outside docs](check.md#files-outside-docs)).
  Only `check` reads such a file.
- A commit subject that is not valid UTF-8: shown with `�` in place of each invalid byte sequence, with no problem or warning.

## Code that cannot be loaded

In the cases below, none of the project's code is loaded.
One message says that the code cannot be loaded and names the first cause found:

- a package directly inside a code directory whose own `__init__.py` is not valid Python or not valid UTF-8 ([limits.md](../limits.md#text-that-is-not-utf-8));
- a package name found in more than one code directory: the message names the package and its directories;
- a package directory directly inside a code directory whose name is not a valid Python package name, such as `src/a.b`: the message names the directory;
- a package directly inside a code directory whose `__init__.py` makes it a namespace package with the one-line form `__import__("pkgutil").extend_path(…)` or `__import__("pkg_resources").declare_namespace(…)`: the message names the package;
- a path in `code_dirs` that is a symlink or lies below one, whatever the symlink leads to, also with `--include-worktree`: the message names the path and says that it leads through a symlink and that `code_dirs` must name the real directory.
  Below a symlink, a build from a ref finds no code and gives no message.

The message is a problem in [`check`](check.md#what-the-check-reports) and a warning in [`build`](build.md#what-the-build-does).

## Output into a pipe that closes early

When the program that reads the output of `list` or `backlinks` stops reading early, as in `docspecsite list | head -1`, the command stops writing, prints no error trace, and exits with the exit code it would have had anyway.

## Docs in this folder

- [The check command](check.md) — The `check` command: what it validates in a project's docs, what it reports, and what makes it fail.
- [The list command](list.md) — The `list` command, which prints the docs that match given filters (DSR-17).
- [The backlinks command](backlinks.md) — The `backlinks` command, which prints the docs that link to a given doc (DSR-28).
- [The build command](build.md) — The `build` command, which renders the static site.

## See also

- [Scenarios](../../scenarios/commands/index.md) — exact cases for what the commands share.
