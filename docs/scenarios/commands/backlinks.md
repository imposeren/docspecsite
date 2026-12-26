---
title: The backlinks command — scenarios
summary: Exact cases for which links `docspecsite backlinks` lists and how it treats its input.
layer: scenarios
components: [queries]
tags: [cli]
related:
  - behavior/commands/backlinks.md
  - behavior/configuration.md
  - scenarios/commands/index.md
---

# The backlinks command — scenarios

These scenarios pin down cases of `docspecsite backlinks` in [The backlinks command](../../behavior/commands/backlinks.md#options-and-output): a path that names a doc template (a template is not a doc), links to a sibling repo, and the project's settings.
Output into a pipe that closes early has its cases with what all commands share ([index.md](index.md#output-into-a-pipe-that-closes-early)).

## Backlinks of a doc template

A doc template is not a doc, so `backlinks` does not look it up ([backlinks.md](../../behavior/commands/backlinks.md#options-and-output)).

```gherkin
Feature: Backlinks of a path that is not a doc
  As a docs author
  I want backlinks to tell me when a path names no doc
  So that I do not take an empty list for "nothing links to it"

  Scenario: A doc template is not a doc
    Given the doc template "docs/meta/templates/behavior-doc.md"
    When I ask for the backlinks of "docs/meta/templates/behavior-doc.md"
    Then the command says that "docs/meta/templates/behavior-doc.md" is not a doc
    And the exit code is 2
```

## Links to a sibling repo

A link to a doc of another repo is not a link to the doc at the same path in this one ([backlinks.md](../../behavior/commands/backlinks.md#options-and-output)).

```gherkin
Feature: Backlinks leave out links to a sibling repo
  As a docs author
  I want backlinks to list only links to the doc I ask about
  So that a doc of another repo at the same path is not taken for it

  Scenario: A link to the same path in a sibling repo
    Given the text of "docs/import.md" links to "../../example-core/docs/setup.md"
    And no other doc links to "docs/setup.md"
    When I ask for the backlinks of "docs/setup.md"
    Then no doc is listed
    And the exit code is 0
```

## Settings of the project

`backlinks` reads `docspecsite.toml` like `list` does ([backlinks.md](../../behavior/commands/backlinks.md#options-and-output), [configuration.md](../../behavior/configuration.md#what-an-invalid-setting-does)).

```gherkin
Feature: Backlinks read the project's settings
  As a docs author
  I want backlinks to tell me when the settings are wrong
  So that I do not take a list made with other settings than mine for the real one

  Scenario: An invalid setting stops the command
    Given a "docspecsite.toml" whose "toc_min_headings" is the text "many"
    When I ask for the backlinks of "docs/index.md"
    Then the command stops with an error that names "toc_min_headings"
    And the exit code is 1

  Scenario: An unknown setting is a warning
    Given a "docspecsite.toml" with a key "theme" that no setting has
    When I ask for the backlinks of "docs/index.md"
    Then the command warns that "theme" is an unknown setting and ignores it
    And the backlinks are printed
    And the exit code is 0
```

## See also

- [behavior/commands/backlinks.md](../../behavior/commands/backlinks.md) — the `backlinks` command, its options and its output.
