---
title: The build command — scenarios
summary: Exact cases for `docspecsite build` — which revision and files it shows, what it warns about, and how the choice of renderer changes the site.
layer: scenarios
components: [site, code-reference]
tags: [cli, rendering]
related:
  - behavior/commands/build.md
  - behavior/configuration.md
  - behavior/site.md
  - architecture/docs-tooling.md
  - architecture/site/index.md
  - architecture/history.md
  - scenarios/commands/check.md
---

# The build command — scenarios

These scenarios pin down parts of `docspecsite build` in [The build command](../../behavior/commands/build.md#what-the-build-does).
The first is which [revision](../../behavior/glossary.md) a build shows when no `--ref` is given, with or without a preview of the working tree (the files as they are now on disk), built with `--include-worktree`.
The second is which code pages of such a preview link to their source.
The third is which link targets count as found, and how a body link (a link in a doc's text) whose target is not found is shown.
A case pins where an old version's link leads when its target was deleted at the time of that version and added again later.
Links to a sibling repo have cases of their own.
Further cases cover a symlink inside a code directory, unknown components in the `[code_components]` setting ([configuration.md](../../behavior/configuration.md#settings)), and which [renderer](../../behavior/site.md#renderers) draws the site.
With the standard renderer, further cases cover rebuilds that leave no page stale, what its [archive pages](../../behavior/site.md#archive-pages) show, the documentation tool's warnings and a failure inside that tool.

## Building what is checked out

When no `--ref` is given, a build shows the commit that is checked out, and a preview adds only the uncommitted changes as the working copy ([build.md](../../behavior/commands/build.md#what-the-build-does), the `--ref` and `--include-worktree` options).

```gherkin
Feature: Building what is checked out
  As a docs author
  I want a build to show the commit I have checked out
  So that the site matches the files I am working on, on any branch

  Background:
    Given a git repository checked out on the branch "feat/x"
    And two commits on "feat/x" only, not on "main", that change the doc "docs/guides/setup.md"

  Scenario: A build without --ref shows the checked-out commit
    When I build the site without --ref
    Then the versions of "guides/setup.md" include both commits of "feat/x"

  Scenario: A preview without uncommitted changes has no working copy
    Given no uncommitted changes
    When I build the site with --include-worktree and no --ref
    Then the versions of "guides/setup.md" include both commits of "feat/x"
    And no doc has a version marked as the uncommitted working copy

  Scenario: A preview shows only uncommitted changes as the working copy
    Given an uncommitted change to the doc "docs/guides/setup.md"
    When I build the site with --include-worktree and no --ref
    Then "guides/setup.md" has a version marked as the uncommitted working copy with that change
    And no other doc has one
```

### A preview measured against a named ref

With both `--ref` and `--include-worktree`, the working copy is everything in which the working tree differs from that ref ([build.md](../../behavior/commands/build.md#what-the-build-does), the `--ref` option).

```gherkin
Feature: A preview measured against a named ref
  As a docs author
  I want a preview with --ref to show everything my files change compared with that ref
  So that I can read all the changes of my branch against another one in one place

  Scenario: A preview with --ref shows the branch's commits as the working copy too
    Given a git repository checked out on the branch "feat/x"
    And a commit on "feat/x" only, not on "main", that changes the doc "docs/guides/setup.md"
    And an uncommitted change to the doc "docs/guides/usage.md"
    When I build the site with --ref main and --include-worktree
    Then the committed versions of "guides/setup.md" do not include the commit of "feat/x"
    And "guides/setup.md" has a version marked as the uncommitted working copy with the change of that commit
    And "guides/usage.md" has a version marked as the uncommitted working copy with the uncommitted change
    And no other doc has one
```

## Previewing the working tree

A code page whose file is new or changed in the working tree has no source links in a preview, and the pages of unchanged files keep theirs ([build.md](../../behavior/commands/build.md#what-the-build-does), the `--include-worktree` option).

```gherkin
Feature: Previewing the working tree
  As a docs author
  I want a preview of my working tree to link only to source that matches what it shows
  So that a source link never leads to code other than the code on the page

  Scenario: Code changed in the working tree gets no source links
    Given a project with "source_url" and "code_dirs" set
    And an uncommitted new module "pkg/new.py" and an uncommitted change to "pkg/a.py"
    And "pkg/b.py" is unchanged
    When I build the site with --include-worktree
    Then the code pages of "pkg.new" and "pkg.a" have no source links
    And the code page of "pkg.b" links each element to its source at the built revision
```

## Links whose target is not found

A body link whose target is not found gets the same marker, whatever the link names, such as a doc, an image, another file or a directory.
This goes for every body link other than a `code:` link; the marker is not used for the `related` and `redirect_to` entries of the front matter or for `Docs:` lines in code.
[build.md](../../behavior/commands/build.md#what-the-build-does) says which targets are found.
The marker is shown in every version, and the warning is given only for the latest version of the linking doc.

```gherkin
Feature: Links whose target is not found
  As a reader
  I want a link to something that does not exist to say so
  So that I am not sent to a page that is not there

  Scenario Outline: A link to a missing target
    Given the text of the latest version of a doc links to "<target>"
    And "<target>" does not exist in the built revision
    When I build the site
    Then the doc's page shows the link's text with a marker that its target is not found, and no link
    And the build warns about an unresolvable link

    Examples:
      | target              |
      | img/flow.png        |
      | missing.md          |
      | ../src/pkg/gone.py  |

  Scenario: An old version's link to a file that no longer exists
    Given the text of an old version of a doc links to "../src/pkg/old.py"
    And "src/pkg/old.py" was renamed after that version
    When I build the site
    Then that version's page shows the link's text with a marker that its target is not found, and no link

  Scenario: An old version's link to a deleted doc
    Given the text of an old version of doc X links to doc Y
    And the text of the latest version of doc X does not link to doc Y
    And doc Y was deleted after that version and is not in the built revision
    When I build the site
    Then that version's page shows the link's text with a marker that its target is not found, and no link
    And the build gives no warning about that link

  Scenario: A link to a symlinked doc is not found
    Given "docs/guides/alias.md" is committed as a symlink to "setup.md"
    And the text of the latest version of another doc links to "alias.md"
    When I build the site
    Then that doc's page shows the link's text with a marker that its target is not found, and no link
    And the build warns about an unresolvable link

  Scenario: An uncommitted doc template is not found in a preview
    Given an uncommitted new doc template "docs/meta/templates/note.md"
    And an uncommitted change that makes the text of the doc "docs/meta/index.md" link to "templates/note.md"
    When I build the site with --include-worktree
    Then the working copy version of "meta/index.md" shows that link's text with a marker that its target is not found, and no link
```

### A link to a doc deleted and added again

A link in an old version that was written while its target's path was deleted leads to the target's version from before the delete, when that path was added again later ([DSR-11](../../behavior/site.md#rendering)).

```gherkin
Feature: A link to a doc deleted and added again
  As a reader of an old version
  I want its link to a doc that was deleted then to show that doc as it last was
  So that I do not read a later doc that only reuses the path

  Scenario: An old version's link to a doc deleted then and added again later
    Given doc B is committed at commit B
    And doc B is deleted at commit C
    And doc B is added again at commit D
    And the text of a version of doc X from between commit C and commit D links to doc B
    When I build the site
    Then that link leads to doc B's version from commit B
```

### Uncommitted files in a preview

In a preview, a file under `docs/` that is not a Markdown file counts as found also when it is not committed yet ([build.md](../../behavior/commands/build.md#what-the-build-does), which targets are found).

```gherkin
Feature: Uncommitted files in a preview
  As a docs author
  I want a preview to find the images I have not committed yet
  So that I can check a new image on the site before I commit it

  Scenario: An uncommitted image is found in a preview
    Given an uncommitted new image "docs/guides/flow.png"
    And an uncommitted change that makes the doc "docs/guides/setup.md" link to "flow.png"
    When I build the site with --include-worktree
    Then the working copy version of "guides/setup.md" links to the image
    And it shows no marker that a target is not found
```

### Warnings for the latest version only

The warning about a link whose target is not found is given only for the latest version of the linking doc ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: Warnings about links for the latest version only
  As a docs author
  I want the build to warn only about links I can still fix
  So that old versions, which never change, do not fill the output with warnings

  Scenario: A link in an old version gives no warning
    Given the text of an old version of a doc links to "../src/pkg/old.py"
    And "src/pkg/old.py" was renamed after that version
    And the latest version of the doc does not link to it
    When I build the site
    Then the build gives no warning for that link
```

## Links to a sibling repo

A link to a listed repo beside the checked one becomes a link to that repo's web address, in every version of a doc ([build.md](../../behavior/commands/build.md#what-the-build-does), [configuration.md](../../behavior/configuration.md#sibling-repos)).

```gherkin
Feature: Links to a sibling repo on the site
  As a reader
  I want a link to a doc of a related repo to open that doc on the web
  So that I can follow it without a copy of that repo

  Scenario Outline: A link to a listed repo leads to its web address
    Given "[sibling_repos]" gives "example-core" the address "<address>"
    And the project has no "source_url"
    And the text of the latest version of "docs/import.md" links to "<link>"
    When I build the site
    Then that link leads to "<target>", with no marker
    And the build gives no warning about that link

    Examples:
      | address                                             | link                                             | target                                                                           |
      | https://github.com/example/example-core/blob/main   | ../../example-core/docs/setup.md#install         | https://github.com/example/example-core/blob/main/docs/setup.md#install          |
      | https://github.com/example/example-core/blob/main/  | ../../example-core/docs/setup.md#install         | https://github.com/example/example-core/blob/main/docs/setup.md#install          |
      | https://github.com/example/example-core/blob/main   | ../../example-core/docs/setup.md?plain=1#install | https://github.com/example/example-core/blob/main/docs/setup.md?plain=1#install  |
      | https://github.com/example/example-core/blob/main   | ../../example-core                               | https://github.com/example/example-core/blob/main                                |

  Scenario: An embedded image
    Given "[sibling_repos]" gives "example-core" the address "https://files.example.com/example-core"
    And the text of the latest version of "docs/import.md" embeds the image "../../example-core/docs/flow.png"
    When I build the site
    Then the page embeds the image from "https://files.example.com/example-core/docs/flow.png"
    And the build gives no warning about that image

  Scenario: A front-matter path to a listed repo
    Given "[sibling_repos]" lists "example-core"
    And the "related" field of the latest version of a doc names "../../example-core/docs/setup.md"
    When I build the site
    Then the doc's page does not list that path among its related docs

  Scenario: A target missing in the sibling repo gives no warning
    Given "[sibling_repos]" lists "example-core"
    And "example-core" is cloned, without a file "docs/gone.md"
    And the text of the latest version of a doc links to "docs/gone.md" of "example-core"
    When I build the site
    Then that link leads to the web address of "docs/gone.md"
    And the build gives no warning about that link

  Scenario: An old version uses today's setting
    Given the text of an old version of a doc links to "docs/setup.md" of "example-core"
    And "[sibling_repos]" lists "example-core" only since a later commit
    When I build the site
    Then that link on the old version's page leads to the web address of "docs/setup.md"

  Scenario: A link to a repo that is not listed
    Given "[sibling_repos]" does not list "example-core"
    And the text of the latest version of a doc links to "docs/setup.md" of "example-core"
    When I build the site
    Then the doc's page shows the link's text, with no link and no marker
    And the build warns that the link points outside the repository

  Scenario: An old version's link to a repo that is no longer listed
    Given the text of an old version of a doc links to "docs/setup.md" of "example-core"
    And the latest version of the doc does not link to it
    And "example-core" was removed from "[sibling_repos]"
    When I build the site
    Then that version's page shows the link's text, with no link and no marker
    And the build gives no warning about that link
```

## A symlink inside a code directory

The build leaves a symlink inside a code directory out of the code it reads from a revision ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: A symlink inside a code directory
  As a docs author
  I want a symlink in my code left out with a warning
  So that I know why its code is not in the code reference

  Scenario: The build leaves the symlink out and builds the rest
    Given a project with "code_dirs" set to "src" and the package "src/pkg"
    And "src/pkg/alias.py" is committed as a symlink to "util.py"
    When I build the site
    Then the build gives one warning, which names "src/pkg/alias.py"
    And the code reference has a page for "pkg.util" and none for "pkg.alias"
```

## Unknown components in code_components

Every component that the `[code_components]` setting gives must be in the repo's component list: `build` warns about an unknown one and leaves it out ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: Unknown components in code_components
  As a docs author
  I want a mistyped component in docspecsite.toml reported
  So that code pages never carry a component that has no page

  Background:
    Given a project whose "[code_components]" gives "example.api" the components "backend" and "backned"
    And "backend" is in the component list and "backned" is not

  Scenario: The build warns and leaves the unknown component out
    When I build the site
    Then the build warns on "docspecsite.toml" that "backned", a component of "example.api" in "code_components", is unknown and left out
    And the code pages of "example.api" show the component "backend" only

  Scenario: A docs-only build says nothing about it
    When I build only the docs part of the site
    Then the build gives no warning about "backned"
```

## Choosing the renderer

The `renderer` setting in the `[site]` section chooses the renderer that draws the site, and `--renderer` overrides it for one build: the option wins, then the setting, then the standard renderer, `sphinx` ([build.md](../../behavior/commands/build.md#what-the-build-does), the `--renderer` option; the setting: [configuration.md](../../behavior/configuration.md#site)).

```gherkin
Feature: Choosing the renderer
  As a docs author
  I want to choose which renderer draws my project's site, for the project and for one build
  So that I can keep the older renderer until the new site suits me, and compare both sites of the same docs

  Scenario: Without a setting or an option, the standard renderer draws the site
    Given a project whose "docspecsite.toml" has no "[site]" section
    When I build the site
    Then the site is drawn by the "sphinx" renderer

  Scenario: The setting chooses the renderer
    Given a project whose "[site]" section sets "renderer" to "internal"
    When I build the site
    Then the site is drawn by the "internal" renderer

  Scenario: The option wins over the setting
    Given a project whose "[site]" section sets "renderer" to "internal"
    When I build the site with --renderer sphinx
    Then the site is drawn by the "sphinx" renderer

  Scenario: Both sites of the same revision side by side
    When I build the site with --renderer internal into "site-internal"
    And I build the same revision with --renderer sphinx into "site-sphinx"
    Then both directories hold a page for every version of every doc
    And each holds only the files of its own build

  Scenario: An unknown renderer in the option is a command-line error
    When I build the site with --renderer mkdocs
    Then the build does not start
    And the exit code is 2

  Scenario: An unknown renderer in the setting stops the build
    Given a project whose "[site]" section sets "renderer" to "mkdocs"
    When I build the site
    Then the build stops with an error that names "site.renderer" and its allowed values "sphinx" and "internal"
    And the exit code is 1

  Scenario: The check reports an unknown renderer in the setting
    Given a project whose "[site]" section sets "renderer" to "mkdocs"
    When I run the check
    Then it reports a problem on "docspecsite.toml" that names "site.renderer" and its allowed values "sphinx" and "internal"

  Scenario: An unknown key in the site section
    Given a project whose "[site]" section has the key "theme"
    When I run the check
    Then it reports on "docspecsite.toml" that the setting "site.theme" is unknown

  Scenario: The build warns about an unknown key in the site section and goes on
    Given a project whose "[site]" section has the key "theme"
    When I build the site
    Then the build warns that the setting "site.theme" is unknown
    And the site is built

  Scenario: A site setting that is not a section
    Given a project whose "docspecsite.toml" sets "site" to "sphinx"
    When I run the check
    Then it reports on "docspecsite.toml" that "site" must be a table

  Scenario: The build stops on a site setting that is not a section
    Given a project whose "docspecsite.toml" sets "site" to "sphinx"
    When I build the site
    Then the build stops with an error that says "site" must be a table
    And the exit code is 1
```

### Building without the packages that draw the site

The packages that draw the site are an optional part of the install, and a build without them says what to install ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: Building without the packages that draw the site
  As a docs author
  I want a build without the packages that draw the site to tell me what to install
  So that I do not have to work it out from a Python error

  Background:
    Given docspecsite is installed without "docspecsite[site]"

  Scenario Outline: The build stops and names what to install
    Given the site was built into "site" by an install that has "docspecsite[site]"
    When I build the site into "site" with --renderer <renderer>
    Then the build prints one error line, which says to install "docspecsite[site]" or use the Docker image
    And the exit code is 1
    And "site" holds the files of the earlier build

    Examples:
      | renderer |
      | sphinx   |
      | internal |

  Scenario Outline: The other commands work
    When I run "docspecsite <command>"
    Then it gives the same output as an install that has "docspecsite[site]"

    Examples:
      | command                         |
      | check                           |
      | check --optional-checks code    |
      | list                            |
      | backlinks docs/guides/setup.md  |
```

### Rebuilding with the standard renderer

No page is stale after a rebuild ([DSR-24](../../behavior/site.md#building)).
Two builds of the same repo can run at the same time when each writes to an output directory of its own; two builds into the same output directory at the same time are not supported.
The files a build needs only while drawing are removed when it ends, and `.docspecsite-cache/` holds only the cache ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: Rebuilding with the standard renderer
  As a docs author
  I want a rebuild to show every change on every page it affects
  So that no page is stale after a change to a doc it links to

  Scenario: A changed heading reaches the pages that link to it
    Given the site was built with the "sphinx" renderer
    And the doc "docs/guides/usage.md" links to the heading "Install" of "docs/guides/setup.md"
    When the heading "Install" is removed from "docs/guides/setup.md"
    And I build the site again
    Then the build warns about the link to the heading, naming "docs/guides/usage.md" and the line of the link

  Scenario: A rebuild gives the same pages as the first build
    Given the site was built with the "sphinx" renderer into "site-a"
    When I build the site again into "site-b"
    Then every page in "site-b" is the same as in "site-a"

  Scenario: The page of an older version lists a version added since
    Given the doc "docs/guides/usage.md" has two versions
    And the site was built with the "sphinx" renderer
    When I commit a new version of "docs/guides/usage.md"
    And I build the site again
    Then the page of the oldest version of "docs/guides/usage.md" lists the new version in its version picker

  Scenario: A new version of a linked doc reaches the versions that link to it
    Given an older version of "docs/guides/setup.md" links to "docs/guides/usage.md"
    And "docs/guides/usage.md" has had no new version since that version of "docs/guides/setup.md"
    And the site was built with the "sphinx" renderer
    When I commit a new version of "docs/guides/usage.md"
    And I build the site again
    Then in that older version of "docs/guides/setup.md" the link leads to the version of "docs/guides/usage.md" from before my commit

  Scenario: A changed setting reaches the older versions
    Given an older version of "docs/guides/usage.md" links to the repo file "compose.yaml"
    And the site was built with the "sphinx" renderer
    When I change the "source_url" setting
    And I build the site again
    Then the page of that older version links "compose.yaml" under the new "source_url"

  Scenario: Changed code reaches the older versions
    Given an older version of "docs/guides/usage.md" holds the link "[the builder](code:example.build.SiteBuilder)"
    And the site was built with the "sphinx" renderer
    When I commit the code without the class "example.build.SiteBuilder"
    And I build the site again
    Then in that older version the link shows "the builder" with the marker that the element no longer exists

  Scenario: Two builds of the same repo into two output directories at the same time
    When I build the site with the "sphinx" renderer into "site-a"
    And while that build runs, I build the same repo with the "sphinx" renderer into "site-b"
    Then both builds succeed
    And each directory holds the whole site

  Scenario: A build leaves only its cache in the repo
    When I build the site with the "sphinx" renderer
    Then ".docspecsite-cache/" in the repo holds only the build's cache
    And none of the files the build needed only while drawing is left on disk
```

### Archive pages of the standard renderer

With the standard renderer, every version of a doc at its own address, the latest one too, and every diff are shown on an archive page: a top bar that leads back to the current docs, on an older version the old-version warning, the text or the diff, and none of the full page's ways through the whole site ([site.md](../../behavior/site.md#archive-pages)).

```gherkin
Feature: Archive pages of the standard renderer
  As a reader
  I want an older version to be plainly an old text, with a way back to the current one
  So that I do not take it for the current spec

  Background:
    Given the doc "docs/guides/usage.md" has two versions
    And the site was built with the "sphinx" renderer

  Scenario: An older version is shown on an archive page
    Given the older version of "docs/guides/usage.md" names "guides/setup.md" in "related"
    When I open the page of the older version of "docs/guides/usage.md"
    Then the page shows a top bar with the site's name and a link to the latest version of the doc
    And the page shows the old-version warning with the version's date and short revision id
    And the page shows the breadcrumb, the status, the components, the tags and the version picker
    And the page shows the Related panel

  Scenario: The top bar leads to the latest version
    Given I have opened the page of the older version of "docs/guides/usage.md"
    When I follow the link to the latest version of the doc
    Then I am on the page of the latest version of "docs/guides/usage.md"

  Scenario: The site's name leads to the home page
    Given I have opened the page of the older version of "docs/guides/usage.md"
    When I follow the site's name in the top bar
    Then I am on the docs' home page

  Scenario: An archive page lists the headings of its version
    Given the older version of "docs/guides/usage.md" has the sections "Install" and "Run"
    When I open the page of the older version of "docs/guides/usage.md"
    Then the page shows a Contents list with "Install" and "Run" above the text

  Scenario: The text of an older version looks as on a latest page
    Given the older version of "docs/guides/usage.md" holds a "mermaid" code block
    When I open the page of the older version of "docs/guides/usage.md"
    Then the page shows the code block as a diagram

  Scenario: An archive page has no ways through the whole site
    When I open the page of the older version of "docs/guides/usage.md"
    Then the page has no side bar and no search box
    And the page has no switch between the light and the dark look
    And the page has no links to the previous and the next doc

  Scenario: A diff is shown on an archive page
    When I open the diff of the latest version of "docs/guides/usage.md"
    Then the page shows a top bar with the site's name and a link to the latest version of the doc
    And the page shows the diff between the two versions
    And the page shows no old-version warning
    And the page has no side bar and no search box

  Scenario: The latest version keeps the full page
    When I open the page of the latest version of "docs/guides/usage.md"
    Then the page has the side bar and the search box
    And the page shows no old-version warning

  Scenario: The latest version's page at its own address is an archive page without the warning
    When I open the page that the latest version of "docs/guides/usage.md" has at its own address
    Then the page shows a top bar with the site's name and a link to the latest version of the doc
    And the page shows no old-version warning
```

### Warnings of the standard renderer

With the standard renderer, a warning of the documentation tool names the doc or code file and the line in it, and a warning about a doc is given only for its latest version ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: Warnings of the standard renderer
  As a docs author
  I want each warning of the documentation tool to name the file and line it is about
  So that I can find and fix the cause in my Markdown

  Scenario: A warning of the documentation tool names the doc and its line
    Given the doc "docs/guides/usage.md" links on line 12 to a heading that "docs/guides/setup.md" does not have
    When I build the site with the "sphinx" renderer
    Then the build prints a warning that starts with "warning: docs/guides/usage.md:12: "

  Scenario: A warning about a docstring names the code file and its line
    Given line 40 of "src/example/build.py", inside a docstring that starts on line 38, holds a role whose target is not found
    When I build the site with the "sphinx" renderer
    Then the build prints a warning that starts with "warning: src/example/build.py:40: "

  Scenario: Older versions give no warning of the documentation tool
    Given an older version of "docs/guides/usage.md" links to a heading that "docs/guides/setup.md" no longer has
    And the latest version of "docs/guides/usage.md" has no such link
    When I build the site with the "sphinx" renderer
    Then the build gives no warning about "docs/guides/usage.md"
```

### A failure inside the standard renderer

A failure of the documentation tool itself, even while it draws one page, stops the whole build with one error line, and the output directory is left as it was ([build.md](../../behavior/commands/build.md#what-the-build-does)).

```gherkin
Feature: A failure inside the standard renderer
  As a docs author
  I want a failed build to leave my last good site in place
  So that a broken build never leaves half a site behind

  Scenario: The build stops and keeps the earlier site
    Given the site was built into "site"
    And the documentation tool fails while drawing the next build
    When I build the site into "site" with the "sphinx" renderer
    Then the build prints one error line, which starts with "error: sphinx: "
    And the exit code is 1
    And "site" holds the files of the earlier build
```

## See also

- [behavior/commands/build.md](../../behavior/commands/build.md#what-the-build-does) — the `build` command, its options and its output.
- [architecture/history.md](../../architecture/history.md) — how the history, the working copy and link markers are built.
