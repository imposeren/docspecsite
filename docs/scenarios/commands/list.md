---
title: The list command — scenarios
summary: Exact cases for the filter values that `docspecsite list` accepts.
layer: scenarios
components: [queries]
tags: [cli]
related:
  - behavior/commands/list.md
  - scenarios/commands/index.md
---

# The list command — scenarios

These scenarios pin down how `docspecsite list` treats the value of a filter in [The list command](../../behavior/commands/list.md#options-and-output).
Output into a pipe that closes early has its cases with what all commands share ([index.md](index.md#output-into-a-pipe-that-closes-early)).

## Values of the filters

`--status` and `--layer` take only the values that exist, and the other filters take any text ([list.md](../../behavior/commands/list.md#options-and-output)).

```gherkin
Feature: Values of the list filters
  As a docs author
  I want list to refuse a status or layer that does not exist
  So that I do not take a mistyped filter for "nothing left to do"

  Scenario Outline: A mistyped <filter>
    When I run "docspecsite list <filter> <value>"
    Then the command stops with a command-line error that names "<value>" and lists the valid values, such as "<valid>"
    And nothing is listed
    And the exit code is 2

    Examples:
      | filter   | value      | valid       |
      | --status | implmented | implemented |
      | --layer  | behaviour  | behavior    |

  Scenario: A status that a layer of the project allows
    Given a "docspecsite.toml" whose table "[layers.lab]" sets "statuses" to "planned" and "running"
    And no doc with the status "running"
    When I run "docspecsite list --status running"
    Then nothing is listed
    And the exit code is 0

  Scenario: A layer of the project's own
    Given a "docspecsite.toml" with the table "[layers.lab]"
    And no doc of the layer "lab"
    When I run "docspecsite list --layer lab"
    Then nothing is listed
    And the exit code is 0

  Scenario: A tag that no doc has
    When I run "docspecsite list --tag no-such-tag"
    Then nothing is listed
    And the exit code is 0
```

## See also

- [behavior/commands/list.md](../../behavior/commands/list.md) — the `list` command, its filters and its output.
