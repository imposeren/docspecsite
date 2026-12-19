---
title: The check command
summary: The `check` command — what it validates (DSR-20), hints under problems (DSR-51), the code check (DSR-36), warnings with their levels, `--fail-on`, `--strict` and exit codes.
layer: behavior
status: [implemented, changed, specified]
milestone: first-release
priority: must
code: [docspecsite.cli]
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
---

# The check command

`docspecsite check` validates the docs in the working tree (the files as they are now on disk) and prints each problem it finds on its own line, with a hint on how to fix it when there is one.
An optional check adds the references in the code; warnings point at what deserves a look without breaking a rule.
The exit code says whether there were problems, or warnings at a level that the run's fail-on threshold makes fail.

## Requirements

> **Changed, not built yet.** Every `web-api:` link is reported as a problem: there is no HTTP API reference for it to resolve to.
> DSR-20's rules on the front-matter schema, `layer`, indexes and code links are read from each doc's rule set ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md)).

These requirements are part of the [DSR-n](../../meta/glossary.md#dsr-n) numbering listed in [requirements.md](../requirements.md).

- **DSR-20** A check command validates:

  - front-matter schema, by the rule set of the doc's layer and doc kinds ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md));
  - `layer` names a defined layer and matches the directory;
  - every directory whose rule set asks for an `index.md` has one that lists each direct child doc whose `index_entry` is `folder`, and each child directory, with a description in its `## Docs in this folder` section ([meta/structure.md](../../meta/structure.md#every-directory-has-an-indexmd), [layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)), where a symlink is neither a directory that needs an `index.md` nor a child that an index lists ([DSR-39](../doc-symlinks.md#requirements));
  - all links (body, `related`, `redirect_to`, `code:`, `web-api:`) resolve, except `code:` links in a doc with `code_links = "unchecked"` ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)), where a `code:` link resolves by the lookup rules of [DSR-34](../code-reference.md#requirements), which count the inherited members that the `inherited_members` setting lists ([configuration.md](../configuration.md#code-reference)), where a body link to a directory is a link to its `index.md`, and an anchor in it names a heading there ([check](#what-the-check-reports));
  - components are in the project's component list or the shared ones ([meta/vocabulary.md](../../meta/vocabulary.md));
  - no `#`, `%` or `?` in file or directory names under `docs/` ([meta/structure.md](../../meta/structure.md#naming)) and no file name under `docs/` that is not valid UTF-8 ([Input that cannot be used](index.md#input-that-cannot-be-used));
  - no symlink under `docs/` that leads out of the repo, to nothing, to a doc or to a directory with a doc inside, whatever the symlink's own name ([DSR-39](../doc-symlinks.md#requirements));
  - every doc is readable UTF-8;
  - every doc has its title in its place ([DSR-52](../docs-format.md#requirements));
  - no doc's page takes the URL of a generated page ([architecture/site/index.md](../../architecture/site/index.md#output-layout)).

  It also checks that a partly built doc's statuses and its status notes agree ([DSR-44](../status-notes.md#requirements) to [DSR-46](../status-notes.md#requirements)), and that a doc whose rule set's `related_owners` list is not empty names the docs it gives cases for ([DSR-53](../docs-format.md#docs-without-a-build-status)).
  Doc templates are not docs and are not checked ([meta/structure.md](../../meta/structure.md#outside-docs)).
  The code is not checked: specs may change before it does ([meta/linking.md](../../meta/linking.md#code-links)).
  Deletes and renames under `docs/` are not checked: a doc may be deleted or renamed ([DSR-6](../versioning-backends.md#versions-of-a-doc)), and links to it from the docs that stay are checked like any other link.

- **DSR-51** A problem may carry a **hint**: a line right under the problem that says how to fix it in this case, such as which value to add and the text of the field as it then reads ([check](#what-the-check-reports)).
  The problem line always has the same form, so scripts can match it; the wording of the hint differs from case to case, and `check --no-hints` leaves hints out.
  In problems and hints, every piece of exact text (a value, a field name, a status note text, a heading, text to write, a path to create) is in double quotes; the path that says where the problem is stays unquoted.

- **DSR-36** A **code check**, run on demand once an implementation is done, validates the code's references: `Docs:` docstring lines point at existing docs (and headings, with an anchor), Sphinx roles in docstrings point at code the code reference shows, and docstrings hold no `code:` links, since docstrings refer to code with roles only ([DSR-34](../code-reference.md#requirements)).

How projects run the check before each commit and in CI is in [distribution.md](../distribution.md) ([DSR-21](../distribution.md#requirements)).

## What the check reports

Each problem is printed on its own line as `docs/<path>:<line>: <message>`, or as `<file>:<line>: <message>` for a problem outside `docs/` (such as a `Docs:` line in code found by the `code` check).
The line number, with its colon, is left out only when the problem concerns the whole file, such as an invalid `docspecsite.toml` (`docspecsite.toml: <message>`).
A problem may carry a hint, which says how to fix this particular problem: it is printed on its own line right under the problem, indented by two spaces and starting with `hint: `.
The problem line always has the same form, so a script can match it, while the wording of the hint changes from case to case; `--no-hints` leaves the hint lines out, for scripts that read the output ([DSR-51](#requirements)).
In problems and hints, every piece of exact text is in double quotes: a value, a field name, a status note text, a heading (as written in the file: with its `#` marks, or, for a heading underlined with `===` or `---`, its first line), text to write, a path to create.
The path at the start of the line, which only says where the problem is, stays unquoted.

A doc that cannot be read, or that is not valid UTF-8, is a problem on that doc, and the other docs are still checked.
Other input the check cannot use, such as a file name that is not valid UTF-8, is one problem each ([Input that cannot be used](index.md#input-that-cannot-be-used)).
A doc whose page would take the URL of a generated page is a problem too: an index page, the status board, a page of the code reference or of an old version, the search page, the general index, or a file the site needs to look and work right (the full list of such doc paths: [architecture/site/index.md](../../architecture/site/index.md#output-layout)).
The check looks at the generated pages of both [site renderers](../site.md#renderers), whatever the `renderer` setting, so a change of renderer never makes a doc's page clash with a generated one.
The problem names the generated pages the doc's page would clash with: the tag pages, the component pages, the status board, the code reference pages, the version pages of another doc (named by that doc's path), the search page, the general index or the site's static files.

A file or directory under `docs/` whose name contains `#`, `%` or `?` is a problem on that path, which says that these characters break links to the rendered page ([meta/structure.md](../../meta/structure.md#naming)).

A [symlink](../glossary.md) (a file that only points to another file or directory) under `docs/` is judged by what it leads to in the end, never by its own name ([DSR-39](../doc-symlinks.md#requirements), [doc-symlinks.md](../doc-symlinks.md#how-a-symlink-is-followed)).
It is a problem when it leads out of the repo, to nothing, to a doc (a `.md` file) or to a directory with a doc inside.
The problem is reported on the symlink, names the target in the form the symlink stores it, and says where the symlink leads.
The hint depends on where that is ([doc-symlinks.md](../doc-symlinks.md#what-the-check-reports)), and a hint names its paths from the repo root:

- a symlink that leads to a doc inside `docs/`: the hint offers to link to that doc in the text instead, and to remove the symlink;
- one that leads to a doc outside `docs/`: the hint offers to move the doc to the symlink's place, and to put the symlink at the doc's old place instead;
- one that leads to nothing (a target that does not exist, or a loop of symlinks): the hint offers to remove the symlink, since its target does not exist;
- one that leads out of the repo, such as through an absolute path (one that starts at the root of the file system): no hint;
- one that leads to a directory outside `docs/` with a doc inside: the hint offers to move the directory, as for a doc outside `docs/`.

A symlink that leads to a directory inside `docs/` with a doc inside gets the hint for a doc inside `docs/`, with that directory's path.
A symlink is not a doc, and nothing reached through one is.
Neither is checked any further as a doc (the check looks at what a symlink leads to only to decide the problem and its hint).
The check treats these symlinks in their own way:

- A symlinked directory with a doc inside is one problem: nothing inside it is reported.
- A symlink that leads to another file, such as an image, or to a directory with no doc inside is not a problem; a symlink inside such a directory is reported at its path below it when it leads out of the repo or to nothing.
- A symlink inside `docs/meta/templates/` is not reported, since doc templates are not checked.

A symlink is never a directory that needs an `index.md`, and never a child that an `index.md` lists, whatever it leads to.

A link to a symlink, from a doc's text or from its front matter, is a broken link in the cases below.
The problem names the target by its path from the repo root, such as `docs/guides/alias.md`, and says which case it is:

- a symlink that leads to a doc;
- a symlink that leads to a directory with a doc inside;
- a `.md` file inside a symlinked directory, which is not a doc.

Any other link to a symlink, or to a file reached through one, is checked like every other link, and resolves when what it leads to is there: a link to a symlink that leads to another file or to a directory with no doc inside, or to a file that is not a doc inside a symlinked directory, which the site copies even when the check reports the directory ([build](build.md#what-the-build-does)).
A link to a symlink that leads out of the repo or to nothing is broken like a link to a file that does not exist.

A body link to a directory, written with or without a trailing `/` (`guides/` or `guides`), is a link to that directory's `index.md`, as on the site and in [backlinks](backlinks.md).
An anchor in it, such as `guides/#setup`, must be a heading of that `index.md`, and the problem when it is not names the anchor and the `index.md`.

A heading made only of punctuation has no anchor, so a link meant for it is reported as a link to a heading that does not exist.

A doc's title, its first level-1 heading (`# Import`, or `Import` underlined with `===`), must come right after the front matter, and a doc has no other level-1 heading ([DSR-52](../docs-format.md#requirements)).
These rules give two problems; they are not checked in a doc whose front matter is missing or does not load.
Text between the front matter and the title, an HTML comment included, is a problem on the line where that text starts.
A doc without a title is a problem on the line where the text after the front matter starts, or on the doc's first line when there is no such text.
Both give the same problem, which says that the doc does not start with its title heading.
With text before the title, the hint offers to move that text below the title, or to remove it.
When the doc has no title, the hint offers to add one right after the front matter: the front matter's `title` as a level-1 heading, such as `# Import`, or a level-1 heading without a given text when the front matter has no `title`.
Each level-1 heading after the title, in either style, is a problem on its line, which names the heading and says that a doc has only one level-1 heading, its title.
The hint offers to write it one level lower, such as `## Export` for `# Export`.

In a [partly built doc](../status-notes.md), whose `status` is a list of statuses, the check reports each case listed in [DSR-46](../status-notes.md#requirements):

- on the doc's first line, a problem with the `status` field:
  - a status listed twice;
  - `draft`, `parked-draft`, `deprecated` or `redirect` combined with other statuses;
  - a listed status that no status note gives;
- on the status note's line, a problem with a status note:
  - one whose status is not in `status`;
  - one that gives the status its section already has;
  - a second one in a section;
  - one right under the doc's title;
  - any in a doc with a single status.

Each of these problems names the statuses involved and carries a hint ([DSR-46](../status-notes.md#requirements)).
Then stderr gets the number of problems, when there are problems, and the number of warnings, when there are warnings.
With warnings only, just the number of warnings is printed.

`--optional-checks` names the optional checks to run, separated by commas without spaces.
The optional checks are docspecsite's own: `code`.
Any other name, or an empty list, is a command-line error whose message lists the available checks.
The `code` check (`--optional-checks code`) checks the code in the settings' `code_dirs`, from the working tree: each `Docs:` line and Sphinx role in a docstring is a problem on its code file and line when its target is not found.
A role whose target is another package's name, such as `pathlib.Path` or a name built into Python such as `ValueError`, is passed over ([DSR-34](../code-reference.md#requirements)).
The code check gives a problem in these cases:

- a role whose target is not found: the problem names the role as written;
- a `Docs:` line that names a doc that does not exist: the problem names the missing doc;
- a `Docs:` line that names a heading its doc does not have: the problem names the anchor and the doc.

It finds the target of a role by the rules of [DSR-34](../code-reference.md#requirements), as the site does.
A role whose target matches several elements by the end of their dotted paths is a warning of the kind `code.ambiguous_role` on its code file and line, which names the role's target and lists the elements it matches.
A `code:` link in a docstring is a problem on its code file and line, whatever its target, which is not looked up: docstrings refer to code with roles only ([DSR-34](../code-reference.md#requirements)), and the problem says so.
The hint offers the link's target written in the `:obj:` role, which finds an element of any kind, such as `` :obj:`example.build.SiteBuilder`  ``.
For a link with nothing after `code:`, such as `[see](code:)`, the hint offers to write a role that names the code element, or to remove the link.
A package name found in more than one code directory is a problem naming the package and its directories, and the code is then not checked.
Without `code_dirs` the code check adds nothing.

The problems in `docspecsite.toml` are given with each setting in [configuration.md](../configuration.md#settings); an unknown component in `[code_components]` is reported by every `check` whose settings are valid, with or without the `code` check.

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
The warnings come after all the problems, sorted by path, then line, then message.
A warning without a line number comes before the warnings with lines of the same path.
The warning count counts only the printed warnings, so the warnings of a kind that is off are not in it.
The other commands print their warnings with a plain `warning: ` before them; only `check` names the level and the kind.

`--fail-on <n>` sets the run's fail-on, a whole number of 0 or more, and `--strict` is a short form of it.
Which fail-on a run takes, what `--fail-on 0` and `--strict` do, and which kinds are off are in [Levels and fail-on](../check-warnings.md#levels-and-fail-on).
Whatever the fail-on, the warnings and the counts are printed the same way.
Both options are meant for CI, as `build --strict` is.

The exit code is 0 when there is no problem and no warning at or above the run's fail-on, and 1 otherwise.

### Problems from layers and doc kinds

> **Not built yet.**

Each doc is checked against the rule set of its layer and doc kinds ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#how-a-docs-rule-set-is-worked-out)).
With the built-in definitions, the results are those of the method.
Where a project's tables or the built-in ones change a rule, these are the cases, in the order of the doc's front matter and then of its text:

- **`layer`.** A doc whose `layer` field does not name a layer that is defined, or does not match its directory, gets a problem that lists the defined layers in order.
  For a doc below a directory that no layer definition names, the hint says to define the layer in `docspecsite.toml` as `[layers.<directory>]`.
- **`status`.** A single value that the doc's `statuses` option does not allow and that is not `redirect` is a problem on the doc's first line, which lists the allowed values.
- **A list item in `status`.** A value in a list that the doc does not allow is a problem that names the value and lists what is allowed.
  In a doc that is not build-tracked, the build statuses are left out first ([DSR-53](../docs-format.md#docs-without-a-build-status)): a custom status next to one is not a list item problem, and what is left that is not exactly one allowed status is a problem on the doc's first line, such as `status: [running, paused]`.
- **Required fields.** A field in the doc's `required_fields` that the front matter does not have is a problem that names the field.
  A layer or kind that drops a field from the list, such as `status` for the scenarios layer, makes it optional there.
  A field that is present is still checked for its type.
- **Missing front matter.** A doc without a front-matter block is a problem, unless its rule set has `front_matter = "optional"`.
  A block that does not load is a problem under both values.
- **Code links.** A `code:` link or a `code` entry that names no code element is a problem, unless the rule set has `code_links = "unchecked"`.
- **Indexes.** A doc must be listed in its directory's `index.md`, unless its rule set has `index_entry = "none"`.
  A directory needs an `index.md` only when the rule set of the path `<directory>/index.md` has `index_entry = "folder"` ([layers-and-doc-kinds.md](../layers-and-doc-kinds.md#the-rule-options)).
- **A declared field.** A value of a field declared under `fields` that is not a date, is not text, or is not one of the declared `values` is a problem on the doc that names the field, the value and what the field takes.
- **A kind conflict.** Two doc kinds that give one option different values for a doc, with the same priority, are one problem on `docspecsite.toml` that names both kinds, the option (a field as `fields.<field>`), the two values and the first doc, by path, that both match, and says to change a glob or to give one kind a higher `priority`.
  `check` goes on and checks the docs, with the value of the kind defined later ([Kind conflicts](../layers-and-doc-kinds.md#kind-conflicts)).

A wrong table is an invalid setting: `check` reports its problems and checks no doc ([Problems in the settings](#problems-in-the-settings)).
A kind conflict is not an invalid setting, since it is found while the docs are read.

### Docs without a build status

> **Changed, not built yet.** The check reads which docs these are, and which docs must name owners in `related`, from the doc's rule set.

In a [doc without a build status](../../meta/lifecycle.md#docs-without-a-build-status), the check ignores what [DSR-53](../docs-format.md#docs-without-a-build-status) says it ignores.
It can report the warning below, and in a doc whose rule set's `related_owners` list is not empty, such as a scenario doc, also the problem below, both on the doc's first line.
A `status` field that holds `implemented`, as a single value or in a list, gets a warning of the kind `front_matter.ignored_build_status`, at the level that [check-warnings.md](../check-warnings.md#front_matterignored_build_status) gives.
In every doc that is not build-tracked, the warning says that the value is ignored, since the doc has no build status: nobody keeps the value true, and it can mislead a reader.

The problem is for docs whose rule set's `related_owners` list is not empty, which are the scenario docs with the built-in definitions: a `related` front-matter field that names no doc of the owner layers (behavior and ui, for scenario docs) with a build status that is neither `deprecated` nor `redirect`.
The problem says so, and its hint offers to add to `related` docs of the doc's `related_owners` layers whose rules the doc gives cases for.
When the `related` field names a doc of those layers that is `deprecated`, the hint also offers to write `status: deprecated` if they are all deprecated.

## See also

- [Scenarios](../../scenarios/commands/check.md) — exact cases for file names, links to a directory, warnings and unknown components in the check.
- [check-warnings.md](../check-warnings.md) — the warning kinds, their levels and limits, and what each one measures.
- [docs-format.md](../docs-format.md) — the rules on a doc's title and on docs without a build status that the check enforces.
- [doc-symlinks.md](../doc-symlinks.md) — how the check judges a symlink under `docs/`.
