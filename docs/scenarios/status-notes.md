---
title: Partly built docs — scenarios
summary: Exact cases for how docspecsite checks, lists and shows docs by their statuses and section notes, including partly built docs and docs without a status.
layer: scenarios
components: [checks, queries, site]
tags: [status, checks]
related:
  - scenarios/requirements.md
  - behavior/status-notes.md
  - behavior/site.md
  - behavior/commands/list.md
  - scenarios/docs-format.md
  - behavior/layers-and-doc-kinds.md
  - architecture/statuses.md
---

# Partly built docs — scenarios

These scenarios pin down [Partly built docs](../behavior/status-notes.md): a doc whose [status](../meta/glossary.md#status) is a list, such as `[implemented, specified]`, with a [status note](../meta/glossary.md#status-note) (a [section note](../meta/glossary.md#section-note) such as `> **Not built yet.**` right after a heading) on each section that differs from the first status.
They also say how `list`, `llms.txt` and the entries on a component's page show a doc without a status, such as an agreed scenario doc.
That docspecsite ignores a scenario doc's [build status](../meta/glossary.md#build-status) and status notes is in [docs-format.md](docs-format.md#docs-without-a-build-status).

## Checking partly built docs

These cases pin down how the check compares a doc's statuses with its status notes, [DSR-44](../behavior/status-notes.md#requirements) to [DSR-46](../behavior/status-notes.md#requirements), and the project's own status note texts, [DSR-50](../behavior/status-notes.md#requirements).
The roadmap in these cases lists the milestone hardening, but not someday.

```gherkin
Feature: Checking partly built docs
  As a docs author
  I want docspecsite to check that a doc's statuses and its status notes agree
  So that the docs say honestly which parts are built

  Scenario Outline: Statuses and status notes that agree
    Given a doc with the title "# Import" and status <status>
    And <notes>
    When I run the check
    Then the check reports no problem about the doc's statuses or status notes

    Examples:
      | status                   | notes |
      | [implemented, specified] | its section "## Import" starts with "> **Not built yet.**" |
      | [specified]              | it has no status notes |
      | changed                  | it has no status notes |
      | [implemented, changed]   | its section "## File name" starts with "> **Changed, not built yet.** Exports still use the old file name." |
      | [implemented, specified] | the subsection "### Backend checks" of "## Import", a section without a status note, starts with "> **Not built yet.**" |
      | [implemented, specified] | its later heading "# Export" starts with "> **Not built yet.**" |
      | [implemented, specified] | its section "## Import" starts with the note line "> **Experimental.** The format may change.", and the next line is "> **Not built yet.**" |

  Scenario Outline: Text that is not a status note
    Given a doc with status implemented
    And <text>
    When I run the check
    Then the check reports no problem for the doc

    Examples:
      | text |
      | one of its sections starts with a code block whose first line is "> **Not built yet.**" |
      | the note line "> **Not built yet.**" is in the middle of one of its sections |
      | one of its sections starts with the note line "> **Deprecated soon.** Use the new import." |
      | one of its sections starts with the note line "> **Milestone:** `hardening`" |
      | one of its sections starts with the note line "> **Milestone:** `hardening`", and the next line is "> **Milestone:** `someday`" |
      | one of its sections starts with the note line "> **Milestone:** hardening" |
      | the first note line right after its title is "> **Milestone:** `hardening`" |

  Scenario Outline: A listed status without a status note
    Given a doc "docs/import.md" with status <status>
    And <notes>
    When I run the check
    Then the check reports a problem on "docs/import.md:1" saying that no section has a "<label>" status note for "<missing>"
    And its hint is to add a "> **<label>**" status note to a section, or to remove "<missing>" from "status" so it reads "status: <rest>"

    Examples:
      | status                            | notes | missing | label | rest |
      | [implemented, specified, changed] | its only status note is "> **Not built yet.**" at the start of a section | changed | Changed, not built yet. | [implemented, specified] |
      | [implemented, specified]          | its section "## Import" starts with a paragraph, followed by its only note line, "> **Not built yet.**" | specified | Not built yet. | implemented |

  Scenario: A status note whose status is not listed
    Given a doc with status [implemented, specified]
    And one of its sections starts with "> **Not built yet.**"
    And its section "## Export" starts with "> **Changed, not built yet.**"
    When I run the check
    Then the check reports a problem on that status note's line saying that "changed" is not in the doc's status
    And its hint is to add "changed" to "status" so it reads "status: [implemented, specified, changed]", or to remove the status note from the section "## Export"

  Scenario: A status note that repeats the first status
    Given a doc "docs/import.md" with status [specified, implemented]
    And its section "## Import" starts with "> **Built.**"
    And the subsection "### Backend checks" of "## Import" starts, on line 14, with "> **Not built yet.**"
    When I run the check
    Then the check reports a problem on "docs/import.md:14" saying that the section "### Backend checks" already has the status "specified" from "status: [specified, implemented]"
    And its hint is to remove the "Not built yet." status note from the section "### Backend checks"

  Scenario Outline: A status note in a doc with a single status
    Given a doc "docs/import.md" with status <status>
    And its section "## Import" starts, on line 12, with "> **Not built yet.**"
    When I run the check
    Then the check reports a problem on "docs/import.md:12" saying that the "Not built yet." status note is in a doc with the single status "<status>"
    And its hint is to <hint>

    Examples:
      | status      | hint |
      | implemented | add "specified" to "status" so it reads "status: [implemented, specified]", or to remove the status note from the section "## Import" |
      | specified   | only remove the status note from the section "## Import" |

  Scenario: Hints can be left out
    Given a doc "docs/import.md" with status implemented
    And its section "## Import" starts, on line 12, with "> **Not built yet.**"
    When I run the check without hints
    Then the output for the doc is one problem line for "docs/import.md:12"
    And that problem says that the doc has the single status "implemented"
    And no hint line follows it

  Scenario: A status note right under the title
    Given a doc with status implemented
    And the first note line right after its title "# Import" is "> **Not built yet.**"
    When I run the check
    Then the check reports one problem, on that status note's line, saying that the status note is right under the doc's title
    And its hint is to set the doc's "status" instead

  Scenario: Two status notes in one section
    Given a doc with status [implemented, specified, changed]
    And its section "## Import" starts with the note lines "> **Not built yet.**" and "> **Changed, not built yet.**"
    When I run the check
    Then the check reports a problem on the "Changed, not built yet." status note's line saying that the section "## Import" already has a status note
    And its hint is to keep one status note in the section "## Import"
    And no problem says that no section has a "Changed, not built yet." status note

  Scenario: A status listed twice
    Given a doc with status [implemented, specified, specified]
    And one of its sections starts with "> **Not built yet.**"
    When I run the check
    Then the check reports a problem on the doc's first line saying that "specified" is listed twice
    And its hint is to remove the duplicate "specified" from "status" so it reads "status: [implemented, specified]"

  Scenario Outline: A status that cannot be part of a list
    Given a doc with status [<status>, specified]
    When I run the check
    Then the check reports a problem on the doc's first line saying that "<status>" is combined with other statuses in "status"
    And its hint is to write "status: <status>", or remove "<status>" from "status" so it reads "status: specified"

    Examples:
      | status       |
      | draft        |
      | parked-draft |

  Scenario: A status of the wrong shape
    Given a doc whose status is 5, [] or [implemented, done]
    When I run the check
    Then the check reports one problem on line 1 saying that "status" must be one of the statuses, or a list of distinct values from implemented, specified and changed
    And the problem has no hint
    And no problem is reported for the doc's status notes

  Scenario: A project's own status note text counts, and the default no longer does
    Given the settings file docspecsite.toml sets the status note text for "specified" to "Ще не зроблено."
    And a doc with status [implemented, specified] has a section whose first note is "> **Ще не зроблено.**"
    And another section of it has the note "> **Not built yet.**"
    When I run the check
    Then no problem is reported
    And the second section's note is ordinary text
```

## Listing partly built docs

These cases pin down how `list` and `llms.txt` find and show a doc's statuses, [DSR-47](../behavior/status-notes.md#requirements), also for a doc without a status.

```gherkin
Feature: Listing partly built docs
  As a docs author
  I want to find a partly built doc under each of its statuses
  So that a listing of what is left to do includes it

  Scenario Outline: Filtering by status
    Given <doc>
    When I list the docs with status <filter>
    Then the doc is <result>

    Examples:
      | doc                                        | filter                   | result     |
      | a doc with status [implemented, specified] | specified                | listed     |
      | a doc with status [implemented, specified] | implemented              | listed     |
      | a scenario doc with status draft           | draft                    | listed     |
      | a scenario doc with status parked-draft    | parked-draft             | listed     |
      | a scenario doc without "status"            | any status of the method | not listed |

  Scenario: Text output shows every status
    Given a doc with status [implemented, specified]
    When I list the docs
    Then the doc's line shows the status "implemented,specified"

  Scenario: Text output leaves the status of a doc without one empty
    Given a scenario doc "docs/scenarios/import.md" without "status", titled "Import — scenarios", with the summary "Exact cases for importing."
    When I list the docs in the scenarios layer
    Then the doc's line is "scenarios/import.md", an empty status, "Import — scenarios" and "Exact cases for importing.", separated by tabs

  Scenario Outline: JSON output keeps the shape of the status
    Given <doc>
    When I list the docs as JSON
    Then the doc's "status" is <value>

    Examples:
      | doc                                        | value                                |
      | a doc with status [implemented, specified] | the list ["implemented", "specified"] |
      | a doc with status implemented              | the string "implemented"             |
      | a doc with status [specified]              | the string "specified"               |
      | a scenario doc without "status"            | null                                 |

  Scenario: The machine listing leaves out the status of a doc without one
    Given a scenario doc "docs/scenarios/import.md" titled "Import — scenarios", without "status" and with the components [checks]
    When the site is built
    Then the doc's line in llms.txt ends with "(components: checks; source: docs/scenarios/import.md)"
    And it has no "status:" part
```

## Partly built docs on the site

These cases pin down the statuses on the status board, [DSR-48](../behavior/status-notes.md#requirements), and on a doc's page, [DSR-49](../behavior/status-notes.md#requirements).
That a doc without a status is not on the status board and has no status badge is in [docs-format.md](docs-format.md#docs-without-a-build-status).

```gherkin
Feature: Partly built docs on the site
  As a reader
  I want to see every status of a partly built doc
  So that I know which parts are built

  Scenario: The status board lists the doc under each status
    Given a doc with status [implemented, changed], milestone later and priority should
    When the site is built
    Then the status board lists the doc under implemented and under changed, each time in the later milestone's should group

  Scenario: The page shows every status
    Given a doc with status [implemented, changed]
    When I open the doc's page
    Then it shows the status badges implemented and changed, in that order
    And its section with a status note shows that note as an ordinary note

  Scenario: Parked drafts come right after drafts on the status board
    Given a scenario doc with status draft, a scenario doc with status parked-draft and a behavior doc with status specified
    When the site is built
    Then the status board lists each doc under its status
    And it shows the groups draft, parked-draft and specified, in that order

  Scenario: A proposed ADR is listed as an open decision on the status board
    Given an ADR with status proposed, a behavior doc with status draft and a behavior doc with status specified
    When the site is built
    Then the status board lists the ADR under proposed and not under specified
    And it shows the groups draft, proposed and specified, in that order

  Scenario: The entry of a doc without a status shows none
    Given a scenario doc without "status"
    When the site is built
    Then its entry on its component's page shows no status
```

## Sections due in another milestone

These cases pin down how [milestone notes](../behavior/status-notes.md#milestone-notes) and a doc's scheduled statuses are read, [DSR-58](../behavior/status-notes.md#requirements), as the status board, [DSR-48](../behavior/status-notes.md#requirements), and the filters of `list`, [DSR-17](../behavior/commands/list.md#requirements), show them.
They also cover the unknown values that the check reports.
The roadmap in them lists the milestones first-release, hardening and later, but not someday.

```gherkin
Feature: Sections due in another milestone
  As a docs author
  I want a section to name the milestone it is due in
  So that unfinished work shows under the milestone it is planned for

  Scenario Outline: The status board lists a doc under the milestones of its sections
    Given a doc with status <status>, milestone "first-release" and priority "must"
    And <notes>
    When the site is built
    Then the status board lists the doc once in each of these groups and in no other: <groups>

    Examples:
      | status                   | notes | groups |
      | [implemented, specified] | its section "## Import" starts with "> **Not built yet.**" and "> **Milestone:** `hardening`" | implemented, first-release, must; specified, hardening, must |
      | [implemented, changed]   | its section "## Import" starts with "> **Changed, not built yet.**" and "> **Milestone:** `hardening`, `should`" | implemented, first-release, must; changed, hardening, should |
      | [implemented, specified] | its section "## Import" starts with "> **Not built yet.**", and its section "## Export" with "> **Not built yet.**" and "> **Milestone:** `hardening`" | implemented, first-release, must; specified, first-release, must; specified, hardening, must |
      | specified                | its sections "## Import" and "## Export" both start with "> **Milestone:** `hardening`" | specified, first-release, must; specified, hardening, must |
      | [specified, implemented] | its section "## Import" starts with "> **Milestone:** `hardening`", and the subsection "### Backend checks" of "## Import" with "> **Built.**" | specified, first-release, must; specified, hardening, must; implemented, first-release, must |
      | specified                | its section "## Import" starts with "> **Milestone:** `hardening` or `later`" | specified, first-release, must; specified, hardening, must |
      | specified                | its section "## Import" starts with "> **Milestone:** `hardening`" and "> **Milestone:** `later`" | specified, first-release, must; specified, hardening, must |
      | [implemented, specified] | it has no status notes and no milestone notes | implemented, first-release, must; specified, first-release, must |

  Scenario Outline: A line that is not a milestone note
    Given a doc with status specified, milestone "first-release" and priority "must"
    And <text>
    When the site is built
    Then the status board lists the doc only under specified, in the first-release milestone's must group

    Examples:
      | text |
      | its section "## Import" starts with "> **Milestone:** hardening" |
      | its section "## Import" starts with "> **Milestone:** after `hardening`" |
      | its section "## Import" starts with a paragraph, followed by "> **Milestone:** `hardening`" |
      | the first note line right after its title is "> **Milestone:** `hardening`" |

  Scenario Outline: Filters match one status with its milestone and priority
    Given a doc with status [implemented, specified], milestone "first-release" and priority "must"
    And its section "## Import" starts with "> **Not built yet.**" and "> **Milestone:** `hardening`, `should`"
    When I list the docs with <filters>
    Then the doc is <result>

    Examples:
      | filters                                          | result     |
      | milestone "hardening"                            | listed     |
      | status specified and milestone "hardening"       | listed     |
      | status specified and milestone "first-release"   | not listed |
      | status implemented and milestone "first-release" | listed     |
      | status implemented and milestone "hardening"     | not listed |
      | milestone "hardening" and priority "should"      | listed     |
      | milestone "hardening" and priority "must"        | not listed |

  Scenario: JSON output shows the milestone and the priority of the front matter
    Given a doc with status specified, milestone "first-release" and priority "must"
    And its section "## Import" starts with "> **Milestone:** `hardening`, `should`"
    When I list the docs with milestone "hardening" as JSON
    Then the doc's "milestone" is "first-release" and its "priority" is "must"

  Scenario: A doc without a status is found by its milestone
    Given a behavior doc without "status", with milestone "first-release"
    When I list the docs with milestone "first-release"
    Then the doc is listed

  Scenario Outline: An unknown value in a milestone note
    Given a doc "docs/import.md" with status specified
    And its section "## Import" starts, on line 12, with "<note>"
    When I run the check
    Then the check reports a problem on "docs/import.md:12" for each of these: <problems>
    And the check fails, as for the same value in the front matter

    Examples:
      | note                                   | problems |
      | > **Milestone:** `someday`             | the milestone "someday" is unknown |
      | > **Milestone:** `hardening`, `high`   | the priority must be must, should or could |
      | > **Milestone:** `someday`, `high`     | the milestone "someday" is unknown; the priority must be must, should or could |

  Scenario: Unknown values in a scenario doc's milestone note are ignored
    Given a scenario doc without "status"
    And one of its sections starts with "> **Milestone:** `someday`, `high`"
    When I run the check
    Then the check reports no problem for the doc

  Scenario: A milestone note in a doc without a build status
    Given a scenario doc without "status"
    And one of its sections starts with "> **Milestone:** `hardening`"
    When I list the docs with milestone "hardening"
    Then the doc is not listed
```

## Statuses a layer or doc kind allows

These cases pin down which `status` values a doc may have when its layer or doc kind sets the `statuses` option, and how a custom status is read, listed and shown ([DSR-44](../behavior/status-notes.md#requirements), [DSR-48](../behavior/status-notes.md#requirements), [DSR-49](../behavior/status-notes.md#requirements), [layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md#custom-statuses)).
The experiments layer in them is defined as `[layers.experiments]` with `build_tracked = false`, `statuses = ["draft", "planned", "running", "paused", "concluded"]` and `required_fields = ["title", "summary", "layer", "components", "tags", "related"]`.

```gherkin
Feature: Statuses a layer or doc kind allows
  As a docs author
  I want a layer of my own to have its own statuses
  So that docs such as experiments are not forced into the build statuses

  Scenario Outline: The status of a doc in the experiments layer
    Given a doc "docs/experiments/cache-warmup.md" with status <status>
    When I run the check
    Then the check reports <result>

    Examples:
      | status               | result |
      | planned              | no problem about the doc's status |
      | running              | no problem about the doc's status |
      | concluded            | no problem about the doc's status |
      | redirect             | no problem about the doc's status |
      | [running]            | no problem and no warning about the status, which is read as running |
      | [running, specified] | no problem and no warning about the status, which is read as running |
      | implemented          | only the warning that "implemented" is ignored, and the doc is read as having no status |
      | archived             | a problem on the doc's first line that names the statuses the experiments layer allows, then "redirect" |
      | [running, paused]    | a problem about the doc's status |

  Scenario Outline: The status of a doc in another layer
    Given a "docspecsite.toml" with <tables>
    And <doc>
    When I run the check
    Then the check reports <result>

    Examples:
      | tables | doc | result |
      | a layer "journal" defined with statuses = [] | a doc "docs/journal/day-one.md" with status draft | a problem that names "redirect" as the only allowed status |
      | the experiments layer | a behavior doc with status running | a problem that lists the method default of "statuses" and "redirect" |
      | a layer "ideas" defined with statuses = ["draft", "specified"] | a doc "docs/ideas/idea.md" with status [specified, changed] | a problem that names "changed" and lists the allowed values |
      | no "[layers.<name>]" and no "[doc_kinds.<name>]" table | a behavior doc with a status of the method default of "statuses" | no problem about the doc's status |
      | no "[layers.<name>]" and no "[doc_kinds.<name>]" table | a behavior doc with any other status | a problem about the doc's status |

  Scenario: list finds a doc by a custom status
    Given a doc "docs/experiments/cache-warmup.md" with status running
    When I run "list --status running"
    Then the output lists "experiments/cache-warmup.md" with the status "running"

  Scenario: A custom status is not on the status board
    Given a doc "docs/experiments/cache-warmup.md" with status running
    When the site is built
    Then the status board does not list the doc
    And its entry on its tag page shows the status "running" as text

  Scenario: A custom status has a neutral badge
    Given a doc "docs/experiments/cache-warmup.md" with status running
    When I open the doc's page
    Then it shows a status badge "running" in a neutral colour
    And the page looks the same in both site renderers
```
