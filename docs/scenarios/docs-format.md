---
title: Docs format — scenarios
summary: Exact cases for the format of a doc and for how its place in `docs/` decides the rules it is checked by.
layer: scenarios
components: [checks]
tags: [checks]
related:
  - behavior/docs-format.md
  - behavior/commands/check.md
  - scenarios/status-notes.md
  - behavior/layers-and-doc-kinds.md
  - behavior/status-notes.md
  - behavior/check-warnings.md
  - architecture/docs-tooling.md
  - architecture/statuses.md
---

# Docs format — scenarios

These scenarios pin down rules of [Docs format](../behavior/docs-format.md) and of [Layers and doc kinds](../behavior/layers-and-doc-kinds.md): where a doc's title is, what sets apart the docs without a [build status](../meta/glossary.md#build-status), which statuses an ADR ([architecture decision record](../meta/glossary.md#adr)) may have, and how a doc's layer and kinds choose its rules.
The problems and hints the check gives are in [check.md](../behavior/commands/check.md#what-the-check-reports).
The other rules of the docs format are pinned down by [commands/check.md](../behavior/commands/check.md) and the tests.

## A doc's title

These cases pin down the rule on a doc's title, [DSR-52](../behavior/docs-format.md#requirements).

```gherkin
Feature: Checking a doc's title
  As a docs author
  I want docspecsite to check that each doc starts with its title and has only one
  So that every doc's title is where readers and tools look for it

  Scenario Outline: A doc with its title in its place passes
    Given a doc whose front matter is followed by a blank line and <text>
    And the doc has no other level-1 heading
    When I run the check
    Then the check reports no problem for the doc

    Examples:
      | text                                                               |
      | the heading "# Import"                                             |
      | the line "Import" underlined with "==="                            |
      | the heading "# Import", then a block quote with the line "# Example" |

  Scenario Outline: A doc that does not start with its title
    Given a doc "docs/import.md" whose front matter ends on line 8
    And <text>
    When I run the check
    Then the check reports a problem on "docs/import.md:<line>" saying that the file does not start with its title heading
    And its hint is to <hint>

    Examples:
      | text                                                                                | line | hint                                                  |
      | its line 9 is "Some text" and its line 11 is "# Import"                             | 9    | move this text below "# Import", or remove it         |
      | its line 9 is "<!-- generated -->" and its line 11 is "# Import"                    | 9    | move this text below "# Import", or remove it         |
      | its line 9 is "## Details", with the front matter title "Import" and no level-1 heading | 9 | add the title "# Import" right after the front matter |
      | its line 9 is "## Details", with no front matter title and no level-1 heading       | 9    | add a "#" title heading at the top, after any front matter |
      | it has the front matter title "Import" and no text after the front matter           | 1    | add the title "# Import" right after the front matter |

  Scenario Outline: A second level-1 heading
    Given a doc "docs/import.md" with the title "# Import"
    And its line 20 is <heading>
    When I run the check
    Then the check reports a problem on "docs/import.md:20" saying that <name> is a second level-1 heading, while a file has only one, its title
    And its hint is to write it as "## Export"

    Examples:
      | heading                                   | name       |
      | the heading "# Export"                    | "# Export" |
      | "Export", underlined with "===" on line 21 | "Export"   |

  Scenario: The first level-1 heading is the title even after other text
    Given a doc with status "implemented"
    And its text after the front matter starts with "Some text"
    And its later heading "# Import" is followed by "> **Not built yet.**"
    When I run the check
    Then the check reports that the file does not start with its title heading
    And it reports that the status note is right under the doc's title

  Scenario: The title is not checked when the front matter does not load
    Given a doc whose front matter is not valid YAML
    And the doc has no level-1 heading
    When I run the check
    Then the check reports the front matter problem
    And it reports no problem about the doc's title

  Scenario: A page without a title shows the front matter title
    Given a doc with the front matter title "Import" and no level-1 heading
    When I build the site
    Then the doc's page shows "Import" as its heading
```

## Docs without a build status

These cases pin down which docs have no build status and what docspecsite ignores in them ([DSR-53](../behavior/docs-format.md#docs-without-a-build-status)).
How `list` and `llms.txt` show a doc without a status is in [status-notes.md](status-notes.md#listing-partly-built-docs), and how its entry on a component's page looks is in [status-notes.md](status-notes.md#partly-built-docs-on-the-site).
Every scenario doc in this section's cases names a current behavior doc in its `related` front-matter field.

```gherkin
Feature: Ignoring the build status of scenario docs and glossaries
  As a docs author
  I want docspecsite to read a scenario doc or a glossary as if it had no build status, milestone, priority or status notes
  So that neither claims anything about the code

  Scenario Outline: An agreed doc without a status passes
    Given a doc "<doc>" without "status", "milestone" or "priority"
    When I run the check
    Then the check reports no problem and no warning for the doc

    Examples:
      | doc                                 |
      | docs/scenarios/import.md            |
      | docs/behavior/glossary.md           |
      | docs/behavior/glossary/sub/terms.md |

  Scenario Outline: Other docs need a status
    Given a doc "<doc>" without "status"
    When I run the check
    Then the check reports that the required field "status" is missing

    Examples:
      | doc                           |
      | docs/behavior/import.md       |
      | docs/behavior/glossary-old.md |

  Scenario Outline: A scenario doc may be a draft, deprecated or a redirect
    Given a scenario doc with status <status>
    When I run the check
    Then the check reports no problem about the doc's status

    Examples:
      | status         |
      | draft          |
      | [draft]        |
      | parked-draft   |
      | [parked-draft] |
      | deprecated     |
      | redirect       |

  Scenario Outline: An implemented status gives one warning
    Given a doc "<doc>" with status <status>
    When I run the check
    Then the output for the doc is one "front_matter.ignored_build_status" warning line for "<doc>:1", at level 2
    And the warning says that "implemented" in "status" is ignored, since the doc has no build status

    Examples:
      | doc                       | status                 |
      | docs/scenarios/import.md  | implemented            |
      | docs/scenarios/import.md  | [implemented]          |
      | docs/scenarios/import.md  | [implemented, changed] |
      | docs/scenarios/import.md  | [draft, implemented]   |
      | docs/behavior/glossary.md | implemented            |

  Scenario Outline: Other build statuses are ignored without a warning
    Given a doc "<doc>" with status <status>
    When I run the check
    Then the check reports no problem and no warning for the doc

    Examples:
      | doc                       | status               |
      | docs/scenarios/import.md  | specified            |
      | docs/scenarios/import.md  | changed              |
      | docs/scenarios/import.md  | [specified, changed] |
      | docs/behavior/glossary.md | specified            |

  Scenario Outline: What is left of the status is the doc's status
    Given a doc "<doc>" with status <status>
    When I run the check
    Then the check reports no problem and no warning for the doc
    When I list the docs with status draft
    Then the doc is listed with the status draft

    Examples:
      | doc                      | status             |
      | docs/scenarios/import.md | [draft, specified] |
      | docs/glossary.md         | draft              |

  Scenario Outline: A status written with no value is still a problem
    Given a scenario doc "docs/scenarios/import.md" whose front matter has the line <line>
    When I run the check
    Then the check reports a problem that lists the statuses the doc allows

    Examples:
      | line         |
      | "status:"    |
      | "status: []" |

  Scenario Outline: A milestone, a priority and status notes are ignored
    Given a doc "<doc>" with milestone "someday", which the roadmap does not list, and priority "high"
    And the first note line right after its title is "> **Built.**"
    And one of its sections starts with "> **Not built yet.**"
    When I run the check
    Then the check reports no problem and no warning for the doc

    Examples:
      | doc                       |
      | docs/scenarios/import.md  |
      | docs/behavior/glossary.md |
```

```gherkin
Feature: Ignored values in listings and on the site
  As a docs author
  I want listings and the site to show a scenario doc as if it had no build status, milestone or priority
  So that no view suggests that its cases are built or planned on their own

  Background:
    Given a scenario doc "docs/scenarios/import.md" with status implemented, milestone "later" and priority "must"

  Scenario Outline: list does not find the doc by an ignored value
    When I list the docs with <filter>
    Then the doc is not listed

    Examples:
      | filter             |
      | status implemented |
      | milestone "later"  |
      | priority "must"    |

  Scenario: list shows the doc without a status
    When I list the docs in the scenarios layer
    Then the doc is listed with an empty status

  Scenario: The site reads the doc as one without a status
    When the site is built
    Then the status board does not list the doc
    And the doc's page shows no status badge
    And its line in llms.txt has no "status:" part

  Scenario: An older version is read the same way
    Given an older version of the doc had status [implemented, specified]
    When the site is built
    Then the page of that older version shows no status badge
```

## The docs a scenario doc gives cases for

These cases pin down the `related_owners` rule of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status) with the built-in definitions.

```gherkin
Feature: Checking the docs a scenario doc gives cases for
  As a docs author
  I want docspecsite to report a scenario doc that names no current doc whose rules it gives cases for
  So that every case can be traced to the rule it belongs to

  Scenario Outline: A current behavior or ui doc in related passes
    Given a scenario doc without "status" whose related list is <related>
    And "behavior/import.md" and "ui/import.md" have status implemented
    When I run the check
    Then the check reports no problem for the doc

    Examples:
      | related                                      |
      | [behavior/import.md]                         |
      | [ui/import.md]                               |
      | [architecture/import.md, behavior/import.md] |
      | [behavior/import.md#import]                  |

  Scenario Outline: A related list without a current behavior or ui doc
    Given <doc> whose related list is <related>
    And "behavior/old.md" has status deprecated
    When I run the check
    Then the check reports a problem on the doc's first line saying that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect
    And its hint is to add to "related" the behavior or ui docs whose rules this doc gives cases for

    Examples:
      | doc                                    | related                                      |
      | a scenario doc with status draft        | []                                           |
      | a scenario doc with status parked-draft | []                                           |
      | the glossary "scenarios/glossary.md"    | []                                           |
      | a scenario doc without "status"         | [architecture/import.md, scenarios/export.md] |
      | a scenario doc without "status"         | [behavior/glossary.md]                       |
      | a scenario doc without "status"         | [behavior/old.md]                            |

  Scenario: A related entry that is not a doc does not count
    Given a scenario doc without "status" whose related list is [behavior/gone.md]
    And there is no doc "behavior/gone.md"
    When I run the check
    Then the check reports a broken link to "behavior/gone.md"
    And it reports that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect

  Scenario Outline: A missing or malformed related field has only its own problem
    Given a scenario doc without "status" and with <related>
    When I run the check
    Then the check reports that <problem>
    And no other problem about "related" is reported

    Examples:
      | related                                         | problem                                  |
      | no "related" field                              | the required field "related" is missing  |
      | the single path "behavior/import.md" as related | "related" must be a list of strings      |

  Scenario Outline: Docs the rule does not apply to
    Given <doc> whose related list is []
    When I run the check
    Then the check reports no problem about "related"

    Examples:
      | doc                                      |
      | a scenario doc with status deprecated    |
      | a scenario doc with status redirect      |
      | the scenario index "scenarios/index.md"  |
      | a behavior doc                           |
      | the glossary "behavior/glossary.md"      |
```

## Statuses of ADRs

These cases pin down which statuses an ADR may have ([Statuses](../behavior/status-notes.md#statuses)), when it has the `superseded_by` field ([Rules that stay fixed](../behavior/layers-and-doc-kinds.md#rules-that-stay-fixed)), and what the check says about the old `decision` field ([`front_matter.old_decision_field`](../behavior/check-warnings.md#front_matterold_decision_field)).
Every ADR in them has a valid file name and all other fields it needs, and no `decision` field unless the case names one.

```gherkin
Feature: Checking the status of an ADR
  As a docs author
  I want an ADR to say in its status whether the decision is open, agreed, turned down or replaced
  So that one field tells where the decision stands

  Scenario Outline: A status that an ADR may have
    Given an ADR with status <status> and <superseded_by>
    When I run the check
    Then the check reports no problem and no warning for the ADR

    Examples:
      | status       | superseded_by                                 |
      | draft        | no "superseded_by"                            |
      | parked-draft | no "superseded_by"                            |
      | proposed     | no "superseded_by"                            |
      | specified    | no "superseded_by"                            |
      | implemented  | no "superseded_by"                            |
      | rejected     | no "superseded_by"                            |
      | superseded   | "superseded_by" with the path of another ADR  |

  Scenario: A partly built ADR
    Given an ADR with status [implemented, specified]
    And one of its sections starts with "> **Not built yet.**"
    When I run the check
    Then the check reports no problem and no warning for the ADR

  Scenario Outline: A status that an ADR may not have
    Given an ADR with status <status>
    When I run the check
    Then the check reports a problem on the ADR's first line that lists the statuses an ADR may have

    Examples:
      | status     |
      | changed    |
      | deprecated |

  Scenario Outline: A status that only an ADR may have
    Given a behavior doc with status <status>
    When I run the check
    Then the check reports a problem on the doc's first line that lists the statuses the doc may have

    Examples:
      | status     |
      | proposed   |
      | rejected   |
      | superseded |

  Scenario: A superseded ADR names the ADR that replaced it
    Given an ADR with status superseded and no "superseded_by"
    When I run the check
    Then the check reports a problem on the ADR's first line saying that "superseded_by" is missing

  Scenario Outline: Only a superseded ADR has superseded_by
    Given an ADR with status <status> and "superseded_by" with the path of another ADR
    When I run the check
    Then the check reports a problem on the ADR's first line saying that "superseded_by" is only for superseded ADRs

    Examples:
      | status      |
      | proposed    |
      | specified   |
      | implemented |
      | rejected    |

  Scenario Outline: The old decision field gives one warning
    Given an ADR "docs/architecture/decisions/APP-0001-a.md" with decision <decision> and status <status>
    And the ADR has "superseded_by" with the path of another ADR only when its decision is superseded
    When I run the check
    Then the output for the ADR is one "front_matter.old_decision_field" warning line for "docs/architecture/decisions/APP-0001-a.md:1", at level 2
    And the warning says to <edit>

    Examples:
      | decision   | status      | edit                                    |
      | proposed   | specified   | write "status: proposed" in its place   |
      | superseded | implemented | write "status: superseded" in its place |
      | accepted   | implemented | remove the field                        |
      | proposed   | proposed    | remove the field                        |
      | proposed   | draft       | remove the field                        |
      | superseded | superseded  | remove the field                        |

  Scenario Outline: The old decision field of a proposed ADR without a status it may have
    Given an ADR with decision proposed and <status>
    When I run the check
    Then the check reports a problem about the ADR's status
    And it gives one "front_matter.old_decision_field" warning, which says to write "status: proposed" in its place

    Examples:
      | status         |
      | no "status"    |
      | status changed |

  Scenario Outline: The old decision field of an ADR that is a redirect
    Given an ADR with decision <decision> and status redirect, with the fields that a redirect needs
    When I run the check
    Then the output for the ADR is one "front_matter.old_decision_field" warning line
    And the warning says to remove the field

    Examples:
      | decision   |
      | proposed   |
      | superseded |

  Scenario: The old decision field in a doc that is not an ADR
    Given a behavior doc with decision accepted
    When I run the check
    Then the check reports a problem on the doc's first line saying that "decision" is only for ADRs
```

## Layers and doc kinds

These cases pin down how the rules of one doc follow from its layer and its doc kinds ([DSR-56](../behavior/layers-and-doc-kinds.md#requirements)).
The cases on statuses are in [status-notes.md](status-notes.md#statuses-a-layer-or-doc-kind-allows), and those on invalid tables, kind conflicts and declared fields are in [commands/check.md](commands/check.md#layers-and-doc-kinds-in-the-check).

```gherkin
Feature: The rules of a doc follow from its layer and doc kinds
  As a docs author
  I want to say which rules apply to the docs of a folder or of a kind
  So that layers such as experiments fit the method without a change to docspecsite

  Scenario: A project without tables is checked by the method's rules
    Given a "docspecsite.toml" with no "[layers.<name>]" and no "[doc_kinds.<name>]" table
    When I run the check on docs that follow the method
    Then the check reports no problem or warning about them

  Scenario: A project's layer gives its docs its own rules
    Given "[layers.experiments]" with build_tracked = false, statuses = ["running", "specified"] and a required_fields list without "status"
    And a doc "docs/experiments/one.md" without "status"
    And a doc "docs/experiments/two.md" with status [running, specified] and a milestone that the roadmap does not list
    When I run the check
    Then the check reports no problem and no warning

  Scenario: A directory without a layer definition
    Given no "[layers.drafts]" table
    And a doc "docs/drafts/idea.md" with the "layer" field "drafts"
    When I run the check
    Then the check reports a layer problem that lists the defined layers
    And the hint says to define the layer in docspecsite.toml as "[layers.drafts]"

  Scenario: The directory decides the layer, not the field
    Given a doc in docs/scenarios/ with status implemented whose "layer" field says behavior
    When I run the check
    Then the check reports that its "layer" does not match its directory
    And it gives the warning about "implemented" in "status"

  Scenario: A kind wins over its layer in the docs it matches
    Given "[layers.experiments]" sets code_links = "checked"
    And "[doc_kinds.experiment_log]" with match = ["experiments/*/log/**"] sets code_links = "unchecked"
    And "docs/experiments/a/log/day-one.md" and "docs/experiments/a/notes.md" each have a "code:" link to a removed element
    When I run the check
    Then the check reports no problem for the link in "day-one.md"
    And it reports the link in "notes.md"

  Scenario: Code links that are not checked on the site
    Given a layer with code_links = "unchecked"
    And a doc in it with a "code:" link to an element that no longer exists
    When the site is built
    Then the build gives no warning for the link
    And the page shows the marker that the element no longer exists

  Scenario Outline: Docs that need no index entry
    Given "[doc_kinds.experiment_log]" with match = ["experiments/*/log/**"] and index_entry = "none"
    And a doc "docs/experiments/a/log/day-one.md"
    And <index>
    When I run the check
    Then the check reports no missing "index.md" and no missing entry for the doc or for its directory

    Examples:
      | index                                                      |
      | no "docs/experiments/a/log/index.md"                       |
      | a "docs/experiments/a/log/index.md" that does not list the doc, and is itself listed in the index above |

  Scenario: A project kind wins over the built-in glossary kind
    Given "[doc_kinds.terms]" with match = ["**/glossary.md"] that sets required_fields = ["title"]
    And a doc "docs/behavior/glossary.md" with only a "title"
    When I run the check
    Then the check reports no problem and no kind conflict

  Scenario: A table with a built-in name changes only the keys it sets
    Given a "[layers.scenarios]" table with only build_tracked = true
    And a scenario doc "docs/scenarios/import.md" that names no behavior or ui doc in "related"
    When I run the check
    Then the check still reports that "related" names none of the docs the scenario doc gives cases for

  Scenario: A glossary kind turned off
    Given a "[doc_kinds.glossary]" table with match = []
    And a doc "docs/behavior/glossary.md" without "status"
    When I run the check
    Then the check reports that the required field "status" is missing

  Scenario: Body checks that are off
    Given a kind with body_checks = false
    And a doc of that kind with text before its first level-1 heading and a line over the limit of "text.line_length"
    When I run the check
    Then the check reports no title problem and no text warning for the doc
    And a broken link in the doc is still reported

  Scenario Outline: A project layer with related_owners
    Given "[layers.experiments]" with related_owners = ["behavior"] and statuses = ["running"]
    And a doc "docs/experiments/one.md" with status running whose "related" names only <named doc>
    When I run the check
    Then the check reports <result> about "related"

    Examples:
      | named doc                                                 | result     |
      | a behavior doc with status implemented                    | no problem |
      | a behavior doc with status specified                      | no problem |
      | a behavior doc with status changed                        | no problem |
      | a behavior doc with status draft                          | no problem |
      | a behavior doc with a custom status that its layer allows | no problem |
      | a behavior doc with status deprecated                     | a problem  |
      | a behavior doc with status redirect                       | a problem  |
      | a doc of a layer that is not build-tracked                | a problem  |

  Scenario: An old version of a doc that moved is read by the rules of its old place
    Given a doc that was below "docs/experiments/" in an older version and is below "docs/behavior/" now
    When the site is built
    Then the older version is read with the rules of its path at that time and today's definitions
```

These cases pin down the `front_matter` option of [the rule options](../behavior/layers-and-doc-kinds.md#the-rule-options).

```gherkin
Feature: Docs without a front-matter block
  As a docs author
  I want some docs, such as a log entry, to need no front matter
  So that I can write them as plain Markdown

  Background:
    Given a "[doc_kinds.experiment_log]" with front_matter = "optional" and body_checks = false
    And a doc "docs/experiments/a/log/day-one.md" of that kind

  Scenario: A doc without front matter is not a problem
    Given the doc has no front-matter block
    When I run the check
    Then the check reports no problem for the doc

  Scenario Outline: The page of a doc without front matter
    Given the doc has no front-matter block and <heading>
    When the site is built
    Then the doc has a page in both site renderers titled "<title>"
    And the page has the breadcrumb and can be reached by a link

    Examples:
      | heading                                     | title   |
      | the first level-1 heading "# Day one"       | Day one |
      | no level-1 heading                          | day-one |

  Scenario: Listings leave the doc out
    Given the doc has no front-matter block
    When I run "list" and build the site
    Then "list", "llms.txt", the tag pages, the component pages and the status board do not show the doc

  Scenario Outline: A front-matter block is checked
    Given the doc has a front-matter block that <block>
    When I run the check
    Then the check reports <problem>

    Examples:
      | block                                   | problem                            |
      | lacks a field in its "required_fields"  | the missing field                  |
      | is not valid YAML                       | that the front matter does not load |
```

## See also

- [behavior/docs-format.md](../behavior/docs-format.md#requirements) — DSR-52, the rule on a doc's title.
- [behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports) — the problem lines and hints of the check.
- [behavior/docs-format.md](../behavior/docs-format.md#docs-without-a-build-status) — DSR-53, the docs without a build status.
- [scenarios/status-notes.md](status-notes.md) — how the title and the sections below it get their status, and how a doc without a status is listed and shown.
