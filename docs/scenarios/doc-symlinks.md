---
title: Symlinked docs — scenarios
summary: Exact cases for symlinks under docs/ — which ones are a check problem and left out of the site, which are allowed, and what a version or a preview does with one.
layer: scenarios
components: [checks, site]
tags: [checks, versioning]
related:
  - behavior/doc-symlinks.md
  - behavior/commands/check.md
  - behavior/commands/build.md
---

# Symlinked docs — scenarios

These scenarios pin down [Symlinked docs](../behavior/doc-symlinks.md): which symlinks (files that only point to another file or directory) are allowed under `docs/`, and what the check and the site do with them.

## Allowed and other symlinks

A symlink may only lead to a file in the repo that is not a `.md` file ([DSR-39](../behavior/doc-symlinks.md#requirements)).

```gherkin
Feature: Allowed and other symlinks
  As a docs author
  I want to share images through symlinks, and to be told about any other symlink
  So that every doc has its own text and its own history

  Scenario Outline: Any other symlink is one check problem, and the site leaves it out
    Given "docs/<symlink>" is committed as a symlink to "<target>", which is <what the target is>
    When I run the check
    Then the check reports one problem on "docs/<symlink>" and none below it
    And the problem names "<target>" and says which symlinks are allowed
    And its hint offers to link to the doc in the text, to move the file to the symlink's place and put a symlink at the file's old place, or to remove the symlink
    When I list the docs
    Then no path at or below "<symlink>" is listed
    And asking for the backlinks of "docs/<symlink>" says it is not a doc
    When I build the site
    Then the site has nothing at or below "<symlink>"
    And the build gives one warning that names "docs/<symlink>"

    Examples:
      | symlink         | target            | what the target is                    |
      | guides/alias.md | setup.md          | a doc                                 |
      | img             | ../static/img     | a directory with only an image        |
      | guides/flow.png | /srv/img/flow.png | an absolute path                      |
      | guides/old.png  | gone.png          | a path that does not exist            |
      | guides/a.png    | b.png             | a symlink that points back to "a.png" |

  Scenario Outline: A symlink that leads to another file is allowed, and the site gets that file
    Given "docs/<symlink>" is committed as a symlink to "<target>", which is <what the target is>
    When I run the check
    Then the check reports no problem for "docs/<symlink>"
    When I build the site
    Then the site's "<symlink>" is the file "<file>", not the text of the link
    And the build gives no warning for "docs/<symlink>"

    Examples:
      | symlink         | target                   | what the target is                       | file                 |
      | guides/alias.md | flow.png                 | the image "docs/guides/flow.png"         | docs/guides/flow.png |
      | guides/logo.png | ../../static/current.png | a symlink to the image "static/logo.png" | static/logo.png      |
```

## Versions and previews

A doc counts as deleted where its path is a symlink ([On the site](../behavior/doc-symlinks.md#on-the-site)), and a preview looks for a symlink's target in the working tree ([How a symlink is followed](../behavior/doc-symlinks.md#how-a-symlink-is-followed)).

```gherkin
Feature: Symlinks in versions and previews
  As a docs author
  I want versions only where a doc had its own text, and previews that show my files as they are now
  So that no page stands for a link in place of a doc

  Scenario: A version in which the path is a symlink is left out
    Given a commit that adds "docs/guides/setup.md" as a symlink to "install.md"
    And a later commit that replaces the symlink with a regular file
    When I build the site
    Then "guides/setup.md" has one version: the commit that made it a file

  Scenario: A preview reads a symlinked image from the working tree
    Given "docs/guides/flow.png" is committed as a symlink to "../../static/flow.png"
    And an uncommitted change to "static/flow.png"
    When I build the site with --include-worktree
    Then the site's "guides/flow.png" is the changed image
```

## See also

- [behavior/doc-symlinks.md](../behavior/doc-symlinks.md) — DSR-39, the rule on symlinks under `docs/`.
- [commands/build.md](commands/build.md#links-whose-target-is-not-found) — a link to a symlink that the build leaves out.
