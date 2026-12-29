---
title: The check command
summary: The `check` command — what it validates in a project's docs, what it reports, and what makes it fail.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
code: [docspecsite.cli, docspecsite.check.Checker, docspecsite.check.Checker.check_kind_conflicts, docspecsite.links.TextLinks]
components: [checks, cli, code-reference, versioning]
tags: [cli, checks]
related:
  - scenarios/code-reference.md
  - scenarios/commands/check.md
  - scenarios/check-warnings.md
  - behavior/commands/index.md
  - behavior/commands/build.md
  - behavior/docs-format.md
  - behavior/doc-symlinks.md
  - behavior/status-notes.md
  - behavior/code-reference.md
  - behavior/configuration.md
  - behavior/layers-and-doc-kinds.md
  - behavior/distribution.md
  - behavior/versioning-backends.md
  - behavior/requirements.md
  - behavior/check-warnings.md
  - architecture/docs-tooling.md
  - architecture/history.md
  - guides/using-docspecsite.md
---

# The check command

`docspecsite check` validates the docs in the working tree (the files as they are now on disk) and prints each problem it finds on its own line, with a hint on how to fix it when there is one.
It also checks the links, the title and the text of the Markdown files outside `docs/` that the project lists.
An optional check adds the references in the code; warnings point at what deserves a look without breaking a rule.
The exit code says whether there were problems, or warnings at a level that the run's fail-on threshold makes fail.

## Requirements

> **Changed, not built yet.** Every `web-api:` link is reported as a problem, since there is no HTTP API reference for it to resolve to.
> In a listed outside file, only the links are checked.
> This second part is due in the doc's own milestone, not in the one below.
> **Milestone:** `web-api-reference`

These requirements are part of the [DSR-n](../../meta/glossary.md#dsr-n) numbering listed in [requirements.md](../requirements.md).

- **DSR-20** A check command validates:

  - front-matter schema, by the rule set of the doc's layer and doc kinds ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md));
  - `layer` names a defined layer and matches the directory;
  - every directory whose rule set asks for an `index.md` has one that lists each direct child doc whose `index_entry` is `folder`, and each child directory, with a description in its `## Docs in this folder` section ([meta/structure.md](../../meta/structure.md#every-directory-has-an-indexmd), [layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)):
    - A draft need not be listed when the project sets `index_must_list_drafts = false` ([configuration.md](../configuration.md#check)).
  - all links (body, `related`, `redirect_to`, `code:`, `web-api:`) resolve:
    - A `code:` link resolves by the lookup rules of [DSR-34](../code-reference.md#requirements), which count the inherited members that the `inherited_members` setting lists ([configuration.md](../configuration.md#code-reference)).
    - A `code:` link in a doc with `code_links = "unchecked"` is an exception: it need not resolve ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)).
    - An anchor in a body link names a heading of the Markdown file that the link leads to, also when that file lies outside `docs/` ([check](#what-the-check-reports)).
    - A link to a sibling repo is an exception: it follows DSR-57 below.
  - components are in the project's component list or the shared ones ([meta/vocabulary.md](../../meta/vocabulary.md));
  - no `#`, `%` or `?` in file or directory names under `docs/` ([meta/structure.md](../../meta/structure.md#naming)) and no file name under `docs/` that is not valid UTF-8 ([Input that cannot be used](index.md#input-that-cannot-be-used));
  - only allowed symlinks under `docs/` ([DSR-39](../doc-symlinks.md#requirements));
  - every doc is readable UTF-8;
  - every doc has its title in its place ([DSR-52](../docs-format.md#requirements));
  - no doc's page takes the URL of a generated page ([architecture/site/index.md](../../architecture/site/index.md#output-layout)).

  It also checks that a partly built doc's statuses and its status notes agree ([DSR-44](../status-notes.md#requirements) to [DSR-46](../status-notes.md#requirements)), that milestone notes name known milestones and priorities ([DSR-58](../status-notes.md#requirements)), and that a doc whose rule set's `related_owners` list is not empty names the docs it gives cases for ([DSR-53](../docs-format.md#docs-without-a-build-status)).
  Doc templates are not docs and are not checked ([meta/structure.md](../../meta/structure.md#outside-docs)).
  The code is not checked: specs may change before it does ([meta/linking.md](../../meta/linking.md#code-links)).
  Deletes and renames under `docs/` are not checked: a doc may be deleted or renamed ([DSR-6](../versioning-backends.md#versions-of-a-doc)), and links to it from the docs that stay are checked like any other link.

- **DSR-51** A problem may carry a **hint**: a line right under the problem that says how to fix it in this case, such as which value to add and the text of the field as it then reads ([check](#what-the-check-reports)).
  The problem line always has the same form, so scripts can match it; the wording of the hint differs from case to case, and `check --no-hints` leaves hints out.
  In problems and hints, every piece of exact text (a value, a field name, a status note text, a heading, text to write, a path to create) is in double quotes; the path that says where the problem is stays unquoted.

- **DSR-36** A **code check**, run on demand once an implementation is done, validates the code's references: `Docs:` docstring lines point at existing docs (and headings, with an anchor), Sphinx roles in docstrings point at code the code reference shows, and docstrings hold no `code:` links, since docstrings refer to code with roles only ([DSR-34](../code-reference.md#requirements)).

- **DSR-57** The text of a doc or of a [listed outside file](#files-outside-docs) may link to a file or folder of a [sibling repo](../glossary.md) that the project lists in `[sibling_repos]` ([configuration.md](../configuration.md#sibling-repos)).
  Such a link never fails the check as a problem: a target that is not found is a warning, and only where the sibling repo is cloned ([Links to a sibling repo](#links-to-a-sibling-repo)).
  A link to a sibling repo that is not listed is a problem.

- **DSR-59** The check also covers the Markdown files outside `docs/` that the project's settings list ([Files outside docs](#files-outside-docs)).
  A broken link or anchor in them, a title that is not in its place and a second level-1 heading fail the check like those in a doc.
  A `code:` link is an exception: only its form is checked, and its target is not looked up.
  These files get the text warnings of a doc too ([DSR-55](../check-warnings.md#requirements)).
  Their front matter is never checked, and no other command reads them.

How projects run the check before each commit and in CI is in [distribution.md](../distribution.md) ([DSR-21](../distribution.md#requirements)).

## What the check reports

> **Changed, not built yet.** The two title problems say "doc" in place of "file", and the hint for a doc without any title to offer has another wording.

Each problem is printed on its own line as `docs/<path>:<line>: <message>`, or as `<file>:<line>: <message>` for a problem outside `docs/`, such as one in a [listed outside file](#files-outside-docs) or in a `Docs:` line that the `code` check finds.
The line number, with its colon, is left out only when the problem concerns the whole file, such as an invalid `docspecsite.toml` (`docspecsite.toml: <message>`).
Equal problems, and equal warnings, are printed once.
A problem may carry a hint, which says how to fix this particular problem: it is printed on its own line right under the problem, indented by two spaces and starting with `hint: `.
The problem line always has the same form, so a script can match it, while the wording of the hint changes from case to case; `--no-hints` leaves the hint lines out, for scripts that read the output ([DSR-51](#requirements)).
In problems and hints, every piece of exact text is in double quotes: a value, a field name, a status note text, a heading (as written in the file: with its `#` marks, or, for a heading underlined with `===` or `---`, its first line), text to write and a path to create.
The path at the start of the line, which only says where the problem is, stays unquoted.

A doc that cannot be read, or that is not valid UTF-8, is a problem on that doc, and the other docs are still checked.
Other input the check cannot use, such as a file name that is not valid UTF-8, is one problem each ([Input that cannot be used](index.md#input-that-cannot-be-used)).
A doc whose page would take the URL of a generated page is a problem too: an index page, the status board, a page of the code reference or of an old version, the search page, the general index, or a file the site needs to look and work right (the full list of such doc paths: [architecture/site/index.md](../../architecture/site/index.md#output-layout)).
The check looks at the generated pages of both [site renderers](../site.md#renderers), whatever the `renderer` setting, so a change of renderer never makes a doc's page clash with a generated one.
The problem names the generated pages the doc's page would clash with: the tag pages, the component pages, the status board, the code reference pages, the version pages of another doc (named by that doc's path), the search page, the general index or the site's static files.

A file or directory under `docs/` whose name contains `#`, `%` or `?` is a problem on that path, which says that these characters break links to the rendered page ([meta/structure.md](../../meta/structure.md#naming)).

A [symlink](../glossary.md) (a file that only points to another file or directory) under `docs/` that is not allowed is one problem, on the symlink ([doc-symlinks.md](../doc-symlinks.md#what-the-check-reports)).

An anchor in a body link to a Markdown file of the repo must be a heading of that file, whether the file is a doc or lies outside `docs/`.
When it is not, the problem names the anchor and the file.
A Markdown file here is one whose name ends in `.md`, also when it is a symlink to a file.
When the headings of the file cannot be read, a link with an anchor is a problem that names the anchor, the file and the reason, and a link without an anchor passes.

A body link to `docs/` or a directory in it, written with or without a trailing `/` (`guides/` or `guides`), is a link to that directory's `index.md`, as on the site and in [backlinks](backlinks.md).
An anchor in it, such as `guides/#setup`, must be a heading of that `index.md`, and when it is not, the problem names the anchor and the `index.md`.
An anchor in a link to a directory outside `docs/` is not looked up.

A heading made only of punctuation has no anchor, so a link meant for it is reported as a link to a heading that does not exist.

The rules on a title ([DSR-52](../docs-format.md#requirements)) give two problems, with the same wording for a doc and for a [listed outside file](#files-outside-docs):

- **The file does not start with its title heading.**
  The problem is on the line where the text after the front matter starts, or on the file's first line when there is no such text.
  With text before the title, the hint offers to move that text below the title, or to remove it.
  Without a title, the hint offers to add one:
  - For a doc whose front matter has a `title`, it is that title as it is, such as `# Import`, right after the front matter.
  - For every other file, it is a `#` title heading without a given text, at the top, after any front matter.
- **A second level-1 heading.**
  Each one after the title is a problem on its line, which names the heading.
  The hint offers to write it one level lower, such as `## Export` for `# Export`.

The check reports each case of [DSR-46](../status-notes.md#requirements) with a hint, on the doc's first line or on the line of a [status note](../../meta/glossary.md#status-note), as DSR-46 says.

Then stderr gets the number of problems, when there are problems, and the number of warnings, when there are warnings.
With warnings only, just the number of warnings is printed.

`--optional-checks` names the optional checks to run, separated by commas without spaces.
The optional checks are docspecsite's own: `code`.
Any other name, or an empty list, is a command-line error whose message lists the available checks.
The `code` check (`--optional-checks code`) checks the code in the settings' `code_dirs`, from the working tree: each `Docs:` line and Sphinx role in a docstring is a problem on its code file and line when its target is not found.
A role whose target is not found is passed over when [DSR-34](../code-reference.md#requirements) leaves it as plain text, such as `pathlib.Path` or `ValueError`.
The code check gives a problem in these cases:

- a role whose target is not found: the problem names the role as written;
- a `Docs:` line that names a doc that does not exist: the problem names the missing doc;
- a `Docs:` line that names a heading its doc does not have: the problem names the anchor and the doc.

It finds the target of a role by the rules of [DSR-34](../code-reference.md#requirements), as the site does.
A role whose target matches several elements by the end of their dotted paths is a warning of the kind `code.ambiguous_role` on its code file and line, which names the role's target and lists the elements it matches.
A `code:` link in a docstring is a problem on its code file and line, whatever its target, which is not looked up: docstrings refer to code with roles only ([DSR-34](../code-reference.md#requirements)), and the problem says so.
The hint is the same for every such link: refer to code with a role, such as `` :meth:`.attempt` ``.
[Code that cannot be loaded](index.md#code-that-cannot-be-loaded) is one problem, and the code is then not checked.
Without `code_dirs` the code check adds nothing.

The problems in `docspecsite.toml` are given with each setting in [configuration.md](../configuration.md#settings); an unknown component in `[code_components]` is reported by every `check` whose settings are valid, with or without the `code` check.

### Links to a sibling repo

A [sibling link](../glossary.md) is a link in the text of a doc or of a [listed outside file](#files-outside-docs) whose path leads exactly one level above the checked repo's folder, then into another folder there.
In `docs/guides/setup.md`, `../../../example-core/docs/index.md#install` is a link to the sibling repo `example-core`.
It may name any file or folder of that repo, not only its docs, or the repo's folder itself, as `../../../example-core` does.
An embedded image is treated like any other link.
The paths in the front matter, such as those in the `related` field, name only docs of the checked repo.

What the check says depends on the sibling repo:

- **Not listed in `[sibling_repos]`**: a problem, which says that the link points outside the repository.
  Its hint names the `sibling_repos` setting.
- **Listed and cloned**, that is, its folder is there beside the checked repo's folder: the check looks up the file or folder and, for a Markdown file, the heading that the link's anchor names.
  An anchor in a link to a folder is not looked up.
  What is not found is a warning of the kind [`link.sibling_target`](../check-warnings.md#linksibling_target).
- **Listed and not cloned**, as is usual in CI: nothing is looked up and nothing is printed.

A symlink in the sibling repo is followed wherever it leads: the rules of [doc-symlinks.md](../doc-symlinks.md) are for the checked repo only.
Any other link that leaves the repo is the same problem as a link to a repo that is not listed, without the hint.
Examples are a link to the parent folder itself, such as `../../..` in `docs/guides/setup.md`, and one that leads two or more levels above the checked repo's folder.

### Files outside docs

> **Changed, not built yet.** Only the links of these files are checked, and an entry that gives no file is never reported.

A project can have Markdown files outside `docs/` checked, such as its `CLAUDE.md`.
It lists them in the `files_outside_docs` setting, whose entries are path globs ([configuration.md](../configuration.md#check)).
A **listed outside file** is a Markdown file of the checked repo that is not below `docs/` and that one of these entries matches.
It is not a doc, and only the checks that this section names run on it.

Which files are read:

- Every file in the working tree that an entry matches is read, also one that the version control ignores or does not track.
- A symlink to a file, and a file in a symlinked folder, is read like any other file.
- `**` matches in every folder, `.git` and `.venv` included.
  So a project writes entries that start at the folders it means, such as `tools/**/*.md`.
- `**` does not go into a symlinked folder, so an entry names such a folder itself, as `tools/agents/*.md` does when `tools/agents` is a symlink.
- A file that several entries match under the same path is read once.
- A file that cannot be read, or that is not valid UTF-8, is one problem on that file, and the other files are still checked.
  A symlink that leads to nothing is such a file.
- A folder that cannot be read is passed over without a message when an entry with a wildcard leads into it.

These are not read, also when an entry matches them:

- A path below `docs/`.
- A file whose name does not end in `.md`.
- A folder.

An entry of the setting may give no file to check:

- **An entry without a wildcard** (`*`, `?` or `[`), such as `CLAUDE.md`, is then a problem on `docspecsite.toml`, without a line number.
  It gives no file when the path it names does not exist, lies in a folder that cannot be read, or is one of those that are not read.
  The problem names the entry and its place in the setting, and the hint offers to name a Markdown file outside `docs/` or to use a wildcard.
  The names are compared as the file system compares them, so on Linux `claude.md` gives no file when the file is `CLAUDE.md`.
- **An entry with a wildcard**, such as `tools/**/*.md`, is not reported.
  So a file that may be absent is listed with a wildcard, as in `CLAUDE.local*.md`.

These hold for every entry:

- Each entry is judged by itself, so one gives a file also when another gives the same file.
- An entry that names a file that cannot be read gives a file, and only the file has a problem.
- An entry that gives no file is not an invalid setting: the docs and the other listed outside files are still checked.

What is checked in a listed outside file:

- **Its links and embedded images**, as the list below says.
- **Its title**, by the rules of [DSR-52](../docs-format.md#requirements).
  In a file without a front-matter block, the title comes at the start of the file.
  The title is checked whatever the front matter is.
  The problems and their hints are in [What the check reports](#what-the-check-reports).
- **Its text and its size**, by the kinds `text.*` and `doc.size` of [check-warnings.md](../check-warnings.md#the-warning-kinds), with the limits and levels that hold for docs.

What is not checked:

- Its front matter.
  A front-matter block at the start of the file is skipped, also when it is not valid YAML, and a file may have none.
- What only a doc has, such as a status, a layer, components, docs named in the `related` field, an entry in an index and the rules on file names.

The [rule options](../layers-and-doc-kinds.md#the-rule-options) of layers and doc kinds are for docs only, so `body_checks = false` does not turn these checks off.
A project that wants no title check for a file leaves the file out of the setting.

Line numbers count from the start of the file.

The links and embedded images in the file's text are read as in the text of a doc.
A path in backticks is not a link.
What each link gives:

- **A relative link** starts at the folder of the path that the entry matched.
  For a symlink, that is the folder in which the symlink lies.
  A target that does not exist is a problem.
  The target may be any file or folder of the repo, including a doc and a file that the version control ignores.
- **An anchor** is looked up as [What the check reports](#what-the-check-reports) says, and a link that is only an anchor, such as `#setup`, names a heading of the file itself.
- **A `code:` link** is not looked up, since no page of the site shows the file that the link is in.
- **A link of a wrong form** is a problem: an empty link, a `code:` link with nothing after `code:`, an unknown scheme, a `web-api:` link or an absolute path.
  A `web-api:` link is one of them because there is no HTTP API reference to look it up in.
- **A link that leaves the repo** gives what the section [Links to a sibling repo](#links-to-a-sibling-repo) says.
- **A web link** is not looked up.

The problems and warnings are printed and counted together with those of the docs, in the order that [Warnings](#warnings) gives.

### Problems in the settings

`check` reads `docspecsite.toml` first.
When any setting is invalid, `check` reports each invalid setting as a problem on `docspecsite.toml`, fails, and stops: it checks no doc, so its output holds the settings problems and nothing else ([DSS-0011](../../architecture/decisions/DSS-0011-pydantic-settings-for-settings.md#context)).
The unknown component in `[code_components]` is not one of them, since finding it needs the docs' component list.
It is reported when the settings are valid.

The cases and the form of each problem are in [configuration.md](../configuration.md#what-an-invalid-setting-does).

### Warnings

A warning is something the check found that does not break a rule but deserves a look, such as an ignored value that can mislead a reader ([DSR-53](../docs-format.md#docs-without-a-build-status)) or a line that holds too many sentences.
Every warning belongs to a warning kind and carries that kind's level ([DSR-54](../check-warnings.md#requirements)).
The kinds, their levels and limits, and what each one reports are in [check-warnings.md](../check-warnings.md#the-warning-kinds).

Each warning is printed on its own line, without a hint, as a problem line with `warning(level=<n>): <kind>: ` before it, such as `warning(level=2): text.line_length: docs/behavior/commands/check.md:39: <message>`.

A warning about a whole file, such as an oversized doc, has no line number.
The warnings come after all the problems.
The problems, and then the warnings, are sorted by the path as printed, then line, then message, so `docs/setup.md` stands among the other paths that start with `docs/`.
One without a line number comes before those with lines of the same path.
The warning count counts only the printed warnings, so the warnings of a kind that is off are not in it.
The other commands print their warnings with a plain `warning: ` before them.
Only `check` names the level and the kind.

`--fail-on <n>` sets the run's fail-on, a whole number of 0 or more, and `--strict` is a short form of it.
The section [Levels and fail-on](../check-warnings.md#levels-and-fail-on) says which fail-on a run takes, what `--fail-on 0` and `--strict` do, and which kinds are off.
The files that a kind is off for are in [Off for some paths](../check-warnings.md#off-for-some-paths).
Whatever the fail-on, the warnings and the counts are printed the same way.
Both options are meant for CI, as `build --strict` is.

The exit code is 0 when there is no problem and no warning at or above the run's fail-on, and 1 otherwise.

### Problems from layers and doc kinds

Each doc is checked against the rule set of its layer and doc kinds ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out)).
With the built-in definitions, the results are those of the method.
Where a project's `[layers.<name>]` and `[doc_kinds.<name>]` tables or the built-in ones change a rule, these are the cases, in the order of the doc's front matter and then of its text:

- **`layer`.** A doc whose `layer` field does not name a layer that is defined, or does not match its directory, gets a problem that lists the defined layers in order.
  For a doc below a directory that no layer definition names, the hint says to define the layer in `docspecsite.toml`, with the text to write in double quotes (`[layers.<directory>]`).
- **`status`.** A single value that the doc's `statuses` option does not allow and that is not `redirect` is a problem on the doc's first line, which lists the allowed values.
  In a doc that is not build-tracked, so is everything that [DSR-53](../docs-format.md#docs-without-a-build-status) does not accept, such as `status: [running, paused]`.
- **A list item in `status`.** In a build-tracked doc, a value in a list that the doc does not allow is a problem that names the value and lists what is allowed.
- **Required fields.** A field in the doc's `required_fields` that the front matter does not have is a problem that names the field.
  A layer or kind that drops a field from the list, such as `status` for the scenarios layer, makes it optional there.
  A field that is present is still checked for its type.
- **Missing front matter.** A doc without a front-matter block is a problem, unless its rule set has `front_matter = "optional"`.
  A block that does not load is a problem under both values.
- **Code links.** A `code:` link or a `code` entry that names no code element is a problem, unless the rule set has `code_links = "unchecked"`.
- **Indexes.** A doc must be listed in its directory's `index.md`, unless its rule set has `index_entry = "none"`.
  A project may also let an index leave out its drafts ([configuration.md](../configuration.md#check)).
  A directory needs an `index.md` only when the rule set of the path `<directory>/index.md` has `index_entry = "folder"` ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)).
- **A declared field.** A value of a field declared under `fields` that the field does not take, or a field given with no value, is a problem on the doc that names the field, the value and what the field takes.
- **A kind conflict.** Two doc kinds that give one option different values for a doc, with the same priority, are one problem on `docspecsite.toml` that names both kinds, the option, the two values and a doc that both match, and says to change a glob or to give one kind a higher `priority`.
  `check` goes on and checks the docs, with the value of the kind defined later ([Kind conflicts](../layers-and-doc-kinds.md#kind-conflicts)).

A wrong table is an invalid setting: `check` reports its problems and checks no doc ([Problems in the settings](#problems-in-the-settings)).
A kind conflict is not an invalid setting, since it is found while the docs are read.

### Docs without a build status

[DSR-53](../docs-format.md#docs-without-a-build-status) says what the check ignores in a doc without a build status, and which docs a doc must name in `related`.
It gives a warning and a problem, each on the doc's first line:

- **An ignored `implemented`**: a warning of the kind [`front_matter.ignored_build_status`](../check-warnings.md#front_matterignored_build_status), which says that the value is ignored, since the doc has no build status, and can mislead a reader.
- **A `related` field that names no doc the `related_owners` rule asks for**: a problem that names the layers in the doc's `related_owners` list.
  Its hint offers to add the docs of those layers whose rules the doc gives cases for.

## See also

- [Scenarios](../../scenarios/commands/check.md) — exact cases for what the check reports.
- [check-warnings.md](../check-warnings.md) — the warning kinds, their levels and limits, and what each one measures.
- [docs-format.md](../docs-format.md) — the rules on a doc's title and on docs without a build status that the check enforces.
- [doc-symlinks.md](../doc-symlinks.md) — which symlinks are allowed under `docs/`.
