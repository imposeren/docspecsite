---
title: The check command — scenarios
summary: Exact cases for what `docspecsite check` reports and how its options and settings change the result.
layer: scenarios
components: [checks, code-reference]
tags: [cli]
related:
  - behavior/check-warnings.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - behavior/docs-format.md
  - behavior/layers-and-doc-kinds.md
  - behavior/site.md
  - scenarios/commands/build.md
---

# The check command — scenarios

These scenarios pin down parts of `docspecsite check` in [The check command](../../behavior/commands/check.md#what-the-check-reports).
The first are the check's rules on which characters file and directory names under `docs/` may not contain, and how it takes a link to a directory ([DSR-20](../../behavior/commands/check.md#requirements)).
Then come the check's warnings and its `--strict` option, the problems in `docspecsite.toml` that stop the check, an unknown component in the `[code_components]` setting ([configuration.md](../../behavior/configuration.md#settings)), and docs whose page would take the address of a generated page.
The check's rules on a doc's title and on symlinks have scenarios of their own ([docs-format.md](../docs-format.md), [doc-symlinks.md](../doc-symlinks.md)).

## File and directory names

The check reports a name under `docs/` that contains `#`, `%` or `?`, since these characters have a meaning in web addresses and break links to the rendered page ([DSR-20](../../behavior/commands/check.md#requirements)).

```gherkin
Feature: Checking file and directory names
  As a docs author
  I want docspecsite to report names that cannot be linked to
  So that every doc can be reached from other docs and on the site

  Scenario Outline: A name with a character that breaks links
    Given a doc "docs/guides/<name>" listed in "docs/guides/index.md"
    When I run the check
    Then the check reports a problem on "docs/guides/<name>" saying that its name holds a character that breaks links to the rendered page

    Examples:
      | name     |
      | c#.md    |
      | 50%.md   |
      | faq?.md  |

  Scenario: A directory name with a question mark
    Given a directory "docs/what?" with an index.md
    When I run the check
    Then the check reports a problem on "docs/what?" saying that its name contains "#", "%" or "?"
```

## Links to a directory

A link to a directory leads to that directory's `index.md` on the site, so the check looks for the link's anchor in that `index.md` ([check.md](../../behavior/commands/check.md#what-the-check-reports)).

```gherkin
Feature: Checking links to a directory
  As a docs author
  I want the check to find a missing heading in a link to a directory
  So that such a link never leads to a place on the page that is not there

  Background:
    Given a directory "docs/guides" whose "index.md" has the heading "## Setup"

  Scenario Outline: A link to a heading of the directory's index passes
    Given the doc "docs/import.md" links to "<link>"
    When I run the check
    Then the check reports no problem for that link

    Examples:
      | link           |
      | guides/#setup  |
      | guides#setup   |

  Scenario Outline: A link to a heading the directory's index does not have
    Given the doc "docs/import.md" links to "<link>" on line 7
    When I run the check
    Then the check reports a problem on "docs/import.md:7" saying that "docs/guides/index.md" has no heading "#install"

    Examples:
      | link             |
      | guides/#install  |
      | guides#install   |
```

## Warnings in the check

The check prints its warnings after the problems, each with its level and kind, and exits with 0 when there is no problem and no warning at or above the run's fail-on.
`--strict` is the same as `--fail-on 1` ([check](../../behavior/commands/check.md#warnings), [Levels and fail-on](../../behavior/check-warnings.md#levels-and-fail-on)).
The warning in these cases is the one for `implemented` in a scenario doc's `status`, of the kind `front_matter.ignored_build_status` at level 2 ([DSR-53](../../behavior/docs-format.md#docs-without-a-build-status)).
The cases for levels, `fail_on` and the other warning kinds are in [check-warnings.md](../check-warnings.md).

```gherkin
Feature: Warnings in the check
  As a docs author
  I want the check to show warnings without failing, unless I ask it to
  So that a commit hook passes on them while CI can stop on them

  Scenario: A warning alone does not fail the check
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And no doc has a problem
    When I run the check
    Then the output is the warning line for "docs/scenarios/import.md", starting with "warning(level=2): front_matter.ignored_build_status: "
    And the exit code is 0

  Scenario: Warnings come after the problems
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And the doc "docs/guides/setup.md" has a broken link
    When I run the check
    Then the problem line for "docs/guides/setup.md" comes first, and the warning line after it
    And the exit code is 1

  Scenario: --strict makes a warning fail the check
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And no doc has a problem
    When I run the check with --strict
    Then the output is the warning line for "docs/scenarios/import.md", starting with "warning(level=2): front_matter.ignored_build_status: "
    And the exit code is 1

  Scenario: --fail-on 3 lets a warning of level 2 pass
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And no doc has a problem
    When I run the check with --fail-on 3
    Then the output is the warning line for "docs/scenarios/import.md"
    And the exit code is 0

  Scenario: --fail-on 2 fails on a warning of level 2
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And no doc has a problem
    When I run the check with --fail-on 2
    Then the output is the warning line for "docs/scenarios/import.md"
    And the exit code is 1

  Scenario: --strict passes without warnings or problems
    Given no doc has a problem or a warning
    When I run the check with --strict
    Then nothing is reported
    And the exit code is 0
```

## Invalid settings

When a setting is invalid, `check` reports only the settings problems and checks no doc ([check.md](../../behavior/commands/check.md#problems-in-the-settings), [configuration.md](../../behavior/configuration.md#what-an-invalid-setting-does)).

```gherkin
Feature: Invalid settings in the check
  As a docs author
  I want a wrong setting reported alone, by its name
  So that I fix the settings first and never read problems of docs checked against settings I did not write

  Background:
    Given a docs tree with a doc that has a broken link

  Scenario Outline: A settings problem names the setting and stops the check
    Given a "docspecsite.toml" with <setting>
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "<path>"
    And the broken link is not reported
    And the exit code is 1

    Examples:
      | setting                                              | path                              |
      | an unknown key "adr-prefix"                          | adr-prefix                        |
      | "toc_min_headings" set to the text "many"            | toc_min_headings                  |
      | an unknown key "line_lenght" in "check.warnings.text" | check.warnings.text.line_lenght   |
      | "external_adr_prefixes" with a second entry "dss"    | external_adr_prefixes[1]          |
      | a quoted key "text.line_length" in "check.warnings"  | check.warnings."text.line_length" |

  Scenario: A rule of a table is broken
    Given a "docspecsite.toml" whose "external_adr_prefixes" repeats its "adr_prefix"
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "external_adr_prefixes"
    And the broken link is not reported

  Scenario: A file that is not valid TOML
    Given a "docspecsite.toml" that is not valid TOML
    When I run the check
    Then the check reports one problem on "docspecsite.toml" without a setting's path, saying that the file is not valid TOML
    And the broken link is not reported
    And the exit code is 1

  Scenario: A file with a byte-order mark
    Given a "docspecsite.toml" that starts with a byte-order mark
    When I run the check
    Then the check reports one problem on "docspecsite.toml" saying that the file is not valid TOML
    And the exit code is 1

  Scenario: A file that cannot be read
    Given a "docspecsite.toml" that the check has no permission to read
    When I run the check
    Then the check reports one problem on "docspecsite.toml" without a setting's path, saying that the file cannot be read
    And the exit code is 1

  Scenario: Every invalid setting is reported
    Given a "docspecsite.toml" with an unknown key "theme" and "toc_min_headings" set to the text "many"
    When I run the check
    Then the check reports a problem for "theme" and a problem for "toc_min_headings"
    And no other problem is reported
```

## Unknown components in code_components

Every component that the `[code_components]` setting gives must be in the repo's component list: `check` reports an unknown one ([configuration.md](../../behavior/configuration.md#settings)).

```gherkin
Feature: Unknown components in code_components
  As a docs author
  I want a mistyped component in docspecsite.toml reported
  So that code pages never carry a component that has no page

  Background:
    Given a project whose "[code_components]" gives "example.api" the components "backend" and "backned"
    And "backend" is in the component list and "backned" is not

  Scenario: The check reports the unknown component
    When I run the check
    Then the check reports a problem on "docspecsite.toml" saying that "backned", a component of "example.api" in "code_components", is unknown
    And the problem says to add it to "architecture/components.md"
```

## Docs at the address of a generated page

A doc whose page would take the address of a page that either [renderer](../../behavior/site.md#renderers) generates is a problem, whatever the `renderer` setting ([check.md](../../behavior/commands/check.md#what-the-check-reports)).

```gherkin
Feature: Docs at the address of a generated page
  As a docs author
  I want the check to report a doc whose page would clash with a generated page of either renderer
  So that changing the renderer never breaks my site

  Scenario Outline: A doc at an address the standard renderer generates
    Given a project whose "[site]" section sets "renderer" to "<renderer>"
    And a doc "<doc>"
    When I run the check
    Then it reports that the page of "<doc>" would take the address of <page>

    Examples:
      | renderer | doc                    | page                       |
      | sphinx   | docs/search.md         | the search page            |
      | internal | docs/search.md         | the search page            |
      | internal | docs/genindex.md       | the general index          |
      | internal | docs/_static/notes.md  | the site's static files    |

  Scenario: A doc at the address of the status board, with the standard renderer
    Given a project whose "[site]" section sets "renderer" to "sphinx"
    And a doc "docs/status.md"
    When I run the check
    Then it reports that the page of "docs/status.md" would take the address of the status board

  Scenario: A doc at a code page address of the standard renderer
    Given a doc "docs/reference/code/pkg/api/index.md"
    When I run the check
    Then it reports that the page of "docs/reference/code/pkg/api/index.md" would take the address of the code reference pages
```

## Layers and doc kinds in the check

These cases pin down what `check` reports for the tables of [layers-and-doc-kinds.md](../../behavior/layers-and-doc-kinds.md) and for the docs read with them ([DSR-56](../../behavior/layers-and-doc-kinds.md#requirements), [check.md](../../behavior/commands/check.md#problems-from-layers-and-doc-kinds)).
The cases on how a rule set changes the rules of a doc are in [docs-format.md](../docs-format.md#layers-and-doc-kinds), and those on statuses in [status-notes.md](../status-notes.md#statuses-a-layer-or-doc-kind-allows).

```gherkin
Feature: Layers and doc kinds in the check
  As a docs author
  I want a wrong table or a clash between kinds reported by name
  So that I know which definition to fix

  Scenario: A project defines a layer and a kind
    Given a "docspecsite.toml" with "[layers.experiments]" and "[doc_kinds.experiment_log]"
    And docs that follow their rules
    When I run the check
    Then the check reports no problem and no warning
    And the exit code is 0

  Scenario: A project overrides a built-in layer
    Given a "docspecsite.toml" with "[layers.guides]" that sets required_fields = ["title", "summary", "layer", "status"]
    And a guide without "components", "tags" and "related"
    When I run the check
    Then the check reports no problem for the guide

  Scenario: Two kinds of equal priority clash
    Given "[doc_kinds.log]" with match = ["experiments/**"] and index_entry = "none"
    And "[doc_kinds.entry]" with match = ["experiments/*/log/**"] and index_entry = "folder"
    And a doc "docs/experiments/a/log/one.md" that both match
    When I run the check
    Then the check reports one problem on "docspecsite.toml"
    And it names "doc_kinds.log" and "doc_kinds.entry", the option "index_entry", the values "none" and "folder", and the doc "docs/experiments/a/log/one.md"
    And it says to change a match glob or to give one kind a higher priority
    And the docs are still checked, with the value of the kind defined later

  Scenario: A higher priority fixes the clash
    Given the two kinds above, and "priority = 1" on "doc_kinds.entry"
    When I run the check
    Then the check reports no kind conflict

  Scenario: A changed match glob fixes the clash
    Given the two kinds above, and "doc_kinds.log" now matching "experiments/*/notes/**" only
    When I run the check
    Then the check reports no kind conflict

  Scenario: Kinds that declare different fields do not clash
    Given two kinds that match the same doc and declare the fields "started" and "outcome"
    When I run the check
    Then the check reports no kind conflict

  Scenario: Two kinds that declare one field differently clash
    Given two kinds of equal priority that match the same doc and declare "fields.outcome" with different "values"
    When I run the check
    Then the check reports one problem that names both kinds and the option "fields.outcome"

  Scenario: A kind of lower priority is not looked at
    Given "doc_kinds.a" with priority 2, "doc_kinds.b" with priority 2 and the same value, and "doc_kinds.c" with priority 0 and another value
    When I run the check
    Then the check reports no kind conflict

  Scenario Outline: A wrong value of a declared field
    Given a kind that declares the field "outcome" as text with values ["accepted", "rejected"] and the field "started" as a date
    And a doc of the kind with <field> set to <value>
    When I run the check
    Then the check reports a problem on the doc that names "<field>", the value and what the field takes

    Examples:
      | field   | value        |
      | outcome | rejectd      |
      | outcome | 3            |
      | started | 2026-13-01   |
      | started | next week    |

  Scenario: A declared field that is absent is not checked
    Given the same kind and a doc of it without "outcome" and without "started"
    When I run the check
    Then the check reports no problem about those fields

  Scenario: A declared field is unknown in other docs
    Given the same kind and a doc of another kind with the field "outcome" set to "rejectd"
    When I run the check
    Then the check reports no problem about "outcome"

  Scenario Outline: An invalid table is a settings problem
    Given a "docspecsite.toml" with <setting>
    And a doc with a broken link
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "<path>"
    And the broken link is not reported
    And the exit code is 1

    Examples:
      | setting                                                          | path                              |
      | "layers" set to the text "experiments"                           | layers                            |
      | "[layers.experiments]" with the key "code_link"                  | layers.experiments.code_link      |
      | "[layers.experiments]" with the key "code-links"                 | layers.experiments.code-links    |
      | "[layers.experiments]" with a "match" list                       | layers.experiments.match          |
      | "[layers.experiments]" with code_links = "off"                   | layers.experiments.code_links     |
      | "[layers.experiments]" with build_tracked = "no"                 | layers.experiments.build_tracked  |
      | "[layers.Experiments]", a name with a capital letter             | layers                            |
      | "[layers.experiments]" with statuses ["Running"]                 | layers.experiments.statuses[0]    |
      | "[layers.experiments]" with related_owners ["nowhere"]           | layers.experiments.related_owners[0] |
      | "[layers.experiments]" with build_tracked = false and statuses ["specified"] | layers.experiments.statuses |
      | "[doc_kinds.log]" without "match"                                | doc_kinds.log.match               |
      | "[doc_kinds.log]" with match = "experiments/**" as text          | doc_kinds.log.match               |
      | "[doc_kinds.log]" with match = [""]                              | doc_kinds.log.match[0]            |
      | "[doc_kinds.log]" with match = ["/experiments/**"]               | doc_kinds.log.match[0]            |
      | "[doc_kinds.log]" with match = ["../a/**"]                       | doc_kinds.log.match[0]            |
      | "[doc_kinds.log]" with priority = "high"                         | doc_kinds.log.priority            |
      | "[doc_kinds.log.fields.title]", a method field                   | doc_kinds.log.fields.title        |
      | "[doc_kinds.log.fields.outcome]" with type = "number"            | doc_kinds.log.fields.outcome.type |
      | "[doc_kinds.log.fields.outcome]" with values = []                | doc_kinds.log.fields.outcome.values |
      | "[doc_kinds.log.fields.started]" with type = "date" and values   | doc_kinds.log.fields.started.values |

  Scenario: A project without tables gets the built-in definitions
    Given a "docspecsite.toml" with no "[layers.<name>]" and no "[doc_kinds.<name>]" table
    And docs that follow the method
    When I run the check
    Then the check reports no problem about layers or doc kinds, and exits with 0

  Scenario: A layer with no directory is not a problem
    Given a "[layers.experiments]" table and no "docs/experiments/" directory
    When I run the check
    Then the check reports no problem about the table
```

## See also

- [behavior/commands/check.md](../../behavior/commands/check.md#what-the-check-reports) — the `check` command, its options and its output.
