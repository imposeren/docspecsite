---
title: The build command
summary: The `build` command, which renders the static site, with its options, its output and how it fails.
layer: behavior
status: changed
milestone: later
priority: should
code: [docspecsite.cli]
components: [site, cli, code-reference, versioning]
tags: [cli, rendering]
related:
  - scenarios/commands/build.md
  - behavior/commands/index.md
  - behavior/commands/check.md
  - behavior/layers-and-doc-kinds.md
  - behavior/site.md
  - behavior/code-reference.md
  - behavior/doc-symlinks.md
  - behavior/configuration.md
  - behavior/versioning-backends.md
  - behavior/requirements.md
  - behavior/distribution.md
  - architecture/docs-tooling.md
  - architecture/site/index.md
  - architecture/history.md
  - architecture/versioning-backends.md
---

# The build command

`docspecsite build` renders the static site; with version control, from the history of a [ref](../glossary.md), by default the commit that is checked out.
Its options choose the revision, the output directory, the parts of the site, the [site renderer](../site.md#renderers) (the part of docspecsite that draws the pages) that draws it and a preview of the working tree, and `--strict` makes it fail on any error or warning, for CI.
Without `--strict`, an error that concerns one page leaves that page out and the rest of the site is still built; with it, the build stops at the first page error and writes nothing.

## What the build does

The build needs the packages that draw the site, which the Docker image has and a plain install of `docspecsite` does not ([DSR-23](../distribution.md#requirements)).
Without them, with either renderer, the build stops before it draws anything and leaves the output directory as it was, with exit code 1 and this error line on stderr, in which `<module>` is the first Python module that was not found:
`docspecsite build: the packages that draw the site are not installed (no module named <module>). Install docspecsite[site] or use the Docker image`.

The site is written to `--out` (default `site/`, relative to the current directory).
Files of the previous build that are no longer produced are removed; nothing else in the directory is touched.
No page of the site is stale ([DSR-24](../site.md#building)).
The files the build needs only while drawing are kept in a new folder of the system's temporary files, one for each build, which the build removes when it ends.
The build's cache is kept in `.docspecsite-cache/` in the checked repo: what one build has drawn and a later build can use again, so that building again takes less time; that folder holds nothing else.
The cache only saves time: a page with a part from the cache is the same page as one drawn without the cache.
`.docspecsite-cache/` can be deleted whenever no build is running; the next build then draws everything again.
Two builds of the same repo can run at the same time when each writes to an output directory of its own; two builds into the same output directory at the same time are not supported.

The first line on stderr names the backend in use, and says so when `auto` picked it.

- `--ref` names the [revision](../glossary.md) whose history gives the versions; its code gives the code reference.
  With git it is a branch, tag or commit, and the history is its [main line of history](../glossary.md).
  With git, the default is the commit that is checked out now (`HEAD` in git), on whichever branch, so that the site shows what you have checked out.
  With both `--include-worktree` and a `--ref`, the working copy is everything in which the working tree differs from that ref.
  With `none`, giving `--ref` is a command-line error.
  The settings always come from the working tree's `docspecsite.toml` ([configuration.md](../configuration.md)).
- `--include-worktree` adds uncommitted doc changes on top of the built revision as a version marked as the uncommitted working copy, and reads the code and the files under `docs/` from the working tree.
  A doc deleted only in the working tree keeps its committed versions and has no working-copy version, and a doc that only the working tree has gets the working-copy version alone.
  A code page whose file is new or changed in the working tree has no source links (the links from each code element to its source file on the repo's web host), since the built revision does not hold the code it shows; the pages of unchanged files keep theirs.
  It is meant for previews while writing, never for CI (continuous integration, the automatic checks and builds on a server).
  With `none` it is accepted and changes nothing: the docs, the code and the files under `docs/` are always read from disk.
- `--parts` names the parts to build, separated by commas without spaces: `docs`, `code` ([DSR-35](../site.md#rendering)).
  Without it, every part the repo has is built: `docs`, and `code` when `code_dirs` is set.
  An unknown part, or an empty list, is a command-line error; `code` without `code_dirs` stops the build before it starts.
  When the `docs` part is built and the built revision has no file under `docs/`, the build stops before it starts, with exit code 1 and the line `docspecsite build: no docs/ in <dir> at <ref>` on stderr, in which `<dir>` is the full path of the checked repo and `<ref>` is `HEAD` when no `--ref` is given.
  With `--include-worktree`, a file under `docs/` in the working tree that git does not ignore is enough, and without one the line is the same.
  With `none`, `docs/` is looked for on disk, and the line ends after `<dir>`.
- `--renderer` names the [renderer](../site.md#renderers) that draws the site: `sphinx` or `internal`.
  It wins over the `renderer` setting ([configuration.md](../configuration.md#site)), which applies when the option is not given; without either, the renderer is `sphinx`.
  An unknown name is a command-line error.
  Building the same revision once with each renderer, into two output directories, gives both sites of the same docs side by side.
- `--strict` stops at the first page error without writing anything, and turns every warning into an error.
  It is meant for CI.
  Warnings come only from the parts being built, so `--parts docs --strict` does not fail on docstrings.

A docs-only build (`--parts docs`):

- shows `code:` links, in every version of a doc, as their text in code style, with no link and no marker;
- lists no code modules on component pages, and leaves the code reference's entry page out of `llms.txt` (which lists docs only, in every build);
- leaves out the code reference's entry page; links to it are text;
- links a file of the code part (such as an image under `reference/code/`) on the repository host, as a repo file outside `docs/` is linked.

A code-only build (`--parts code`):

- writes the code reference and its entry page, which is also the site's root page;
- has no index pages and no `llms.txt`; the breadcrumb above the code reference, component labels and status badges are text;
- links `Docs:` lines, the lists of docs that describe a module and the entry page's backlinks to the doc's Markdown file on the repo host at the built revision, through the backend's [link pattern](../glossary.md) ([DSR-42](../versioning-backends.md#requirements)), or shows the doc's path as text when there is no link pattern to use (without `source_url`, or with `none` and no pattern set) or for a doc not in the built revision (with `--include-worktree`);
- links a file of the docs part (such as an image a doc uses) on the repository host, as a repo file outside `docs/` is linked.

Code reference pages link each element to its source file at the built revision (with git, the built commit), through the `source_url` setting ([configuration.md](../configuration.md#settings)); for pages built with `--include-worktree`, see that option above.
Without `source_url`, a link pattern that uses `{source_url}` gives no link: code reference pages have no source links and body links to repo files are plain text, and `build` warns once about the missing setting.
When `code_dirs` is set, it warns at the start of the build, and only when the `code` part is built.
When `code_dirs` is not set, it warns at the first repo link it turns into plain text in the latest version of a doc, naming that version and link; links in older versions become plain text without a warning.

Without `--strict`, an error stays local to its page: a doc version, diff, code page or index page that cannot be built is left out, and the rest of the site is still built.
Each such error is printed on stderr as `error: <page>: <message>`; warnings (such as an unresolvable link) are printed as `warning: <message>`.
A doc whose page would take the URL of a generated page (which `check` reports) is such an error for the doc's page; the generated page is kept.
With the `sphinx` renderer, the warnings of the documentation tool it is built on, such as a link to a heading that does not exist, are build warnings too, so `--strict` turns them into errors.
Such a warning names where its cause is, followed by the tool's own message:

- in a doc, the doc and the line in it, `warning: docs/guides/usage.md:12: <message>`, or only the doc when the tool gives no line, `warning: docs/guides/usage.md: <message>`;
- in a docstring or on a page of the code reference, the code file and the line in it, `warning: src/example/build.py:40: <message>`, or only the code file when the tool gives no line;
- nowhere in particular: `warning: <message>`.

A warning never names a file that docspecsite writes for the tool while drawing.
As for an unresolvable link, a warning about a doc is given only for its latest version: older versions and diffs give no such warning.
A failure of that tool itself, even while it draws one page (rather than a problem it reports as a warning), stops the whole build with one error line, `error: sphinx: <exception class>: <message>`, where `<exception class>` names the kind of failure.
The exit code is 1, and the output directory is left as it was.
It is the same with `--strict`: that one error line is all the build prints for the failure.
Such a failure does not stay local to its page because the tool draws all its pages in one run: after a failure inside it, no page of that run can be trusted, and none can be left out alone.

A symlink under `docs/` that is not allowed, with its target looked up where the build reads its other files, is left out, with one warning that names it.
An allowed one reaches the site as the file it leads to ([doc-symlinks.md](../doc-symlinks.md#on-the-site)).

A body link (a link in a doc's text) whose target is not found is shown as its text with a marker that its target is not found.
The marker is for body links only: a `code:` link has markers of its own, and the marker is not used for the `related` and `redirect_to` entries of the front matter or for `Docs:` lines in code.
The marker is shown in every version; the warning (an unresolvable link) is given only for the latest version of the linking doc.
A `code:` link to an element the code reference does not show gets the markers and the warning of [DSR-13](../code-reference.md#requirements).
A doc without a front-matter block gets a page as [site.md](../site.md#renderers) says.
A target is **found** when it is a doc of the site, or a file that the [versioning backend](../glossary.md) provides for the build.
Such a file is:

- a file in the built revision;
- with `--include-worktree`, also a file under `docs/` in the working tree that is not a Markdown file (so a doc template that is not committed yet is not found: it is not a doc, and the site does not copy it);
- with `none`, a file on disk.

A symlink or other file under `docs/` that the build leaves out is not found, so a link to it shows the marker.

A [sibling link](../glossary.md) to a repo listed in `[sibling_repos]` becomes a link to the web address set there, followed by the path in the sibling repo and the link's query (`?…`) and anchor, as written in the doc ([configuration.md](../configuration.md#sibling-repos)).
A link to the sibling repo's folder itself leads to the address as it is set.
The link is the same in every version of a doc, has no marker and needs no `source_url`.
An embedded image gets its address in the same way, so the site shows the picture only when the address in `[sibling_repos]` serves the files themselves, not a web page about each file.
The build never looks into the sibling repo, so it does not warn about a target that is missing there.
A sibling link to a repo that is not listed is shown as its text, without a marker, and an embedded image keeps its address as written in the doc.
For the latest version of the doc, the build warns about it with the message of [the check's problem](check.md#links-to-a-sibling-repo).
A `related` or `redirect_to` path that leaves the repo is left out of the page's links, also when it leads to a listed sibling repo.
For the latest version of the doc, the build warns that it points outside the repository.

[Code that cannot be loaded](index.md#code-that-cannot-be-loaded) is one warning, and the code reference is then built without modules.
Other input the build cannot use, such as a file name that is not valid UTF-8, is one warning each, and the build leaves it out ([Input that cannot be used](index.md#input-that-cannot-be-used)).

The code read from a ref is the files exactly as they are committed.
When the `code` part is built, an unknown component in `[code_components]` is a warning on `docspecsite.toml`, which names the key and the unknown component and says that it is ignored, and the code pages leave that component out.

A symlink inside a code directory, whatever it leads to, is left out of the code read from a ref, with one warning that names it.
Code read from disk, by the check, with `--include-worktree` or with `none`, includes what such a symlink leads to.

The last line counts the pages built, of them those the renderer drew in this build and those it took from its cache, and, apart from them, the pages that failed (left out of the site).
With the `sphinx` renderer, the pages counted are the doc, version, diff, index and code pages, not the search page or the other pages and files the documentation tool adds on its own.
Those counted as taken from its cache are the [archive pages](../site.md#archive-pages) it took from its cache.
The failed pages are those left out by an error that concerns one page.

The exit code is 0 when every page was built, 1 when a page failed or the build could not start (for example a `docspecsite.toml` that cannot be read, is not valid TOML or has an invalid setting), and 2 for an unknown ref and the other command-line errors.
An unknown setting in `docspecsite.toml` is a warning ([configuration.md](../configuration.md#what-an-invalid-setting-does)).

## See also

- [Scenarios](../../scenarios/commands/build.md) — exact cases for what the build shows and warns about.
- [site.md](../site.md) — what the site shows, and [code-reference.md](../code-reference.md) — the code reference it renders.
- [architecture/history.md](../../architecture/history.md) — how the history, the working copy and link markers are built.
