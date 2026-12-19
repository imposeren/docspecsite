---
title: Docs format — scenarios
summary: Exact cases for the docs check's rule on a doc's title, the heading a page without one shows, and the docs without a build status.
layer: scenarios
components: [checks]
tags: [checks]
related:
  - behavior/docs-format.md
  - behavior/commands/check.md
  - scenarios/status-notes.md
  - behavior/layers-and-doc-kinds.md
  - architecture/docs-tooling.md
  - architecture/statuses.md
---

# Docs format — scenarios

These scenarios pin down two rules of [Docs format](../behavior/docs-format.md): where a doc's title is, and what sets scenario docs and glossaries apart, since they have no [build status](../meta/glossary.md#build-status).
The problems and hints the check gives are in [check.md](../behavior/commands/check.md#what-the-check-reports).
The other rules of the docs format are pinned down by [commands/check.md](../behavior/commands/check.md) and the tests.

## A doc's title

These cases pin down the rule on a doc's title, [DSR-52](../behavior/docs-format.md#requirements):

- the title is the doc's first level-1 heading, written as `# Import` or as a line underlined with `===`;
- it comes right after the front matter, with only blank lines between them;
- a doc has exactly one level-1 heading.

```gherkin
Feature: Checking a doc's title
  As a docs author
  I want docspecsite to check that each doc starts with its title and has only one
  So that every doc's title is where readers and tools look for it

  Scenario: A title right after the front matter passes
    Given a doc whose front matter is followed by a blank line and the heading "# Import"
    And the doc has no other level-1 heading
    When I run the check
    Then the check reports no problem for the doc

  Scenario: A heading underlined with "===" is a title
    Given a doc whose front matter is followed by the line "Import" underlined with "==="
    And the doc has no other level-1 heading
    When I run the check
    Then the check reports no problem for the doc

  Scenario: Text before the title
    Given a doc "docs/import.md" whose line 9, right after the front matter, is "Some text"
    And its line 11 is the heading "# Import"
    When I run the check
    Then the check reports a problem on "docs/import.md:9" saying that the doc does not start with its title heading
    And its hint is to move this text below "# Import", or to remove it

  Scenario: An HTML comment before the title is text
    Given a doc whose line 9, right after the front matter, is "<!-- generated -->"
    And its line 11 is the heading "# Import"
    When I run the check
    Then the check reports a problem on line 9 saying that the doc does not start with its title heading

  Scenario: A doc without a title
    Given a doc "docs/import.md" with the front matter title "Import"
    And its text after the front matter starts on line 9 with "## Details"
    And the doc has no level-1 heading
    When I run the check
    Then the check reports a problem on "docs/import.md:9" saying that the doc does not start with its title heading
    And its hint is to add the title "# Import" right after the front matter

  Scenario: A doc without a title or a front matter title
    Given a doc whose front matter has no title
    And the doc has no level-1 heading
    When I run the check
    Then the check reports that the doc does not start with its title heading
    And its hint is to add a level-1 title heading right after the front matter

  Scenario: An empty doc has no title
    Given a doc "docs/import.md" with the front matter title "Import" and no text after its front matter
    When I run the check
    Then the check reports a problem on the doc's first line saying that the doc does not start with its title heading
    And its hint is to add the title "# Import" right after the front matter

  Scenario: A second level-1 heading
    Given a doc "docs/import.md" with the title "# Import"
    And its line 20 is the heading "# Export"
    When I run the check
    Then the check reports a problem on "docs/import.md:20" saying that "# Export" is a second level-1 heading, while a doc has only one, its title
    And its hint is to write it as "## Export"

  Scenario: A second level-1 heading underlined with "==="
    Given a doc "docs/import.md" with the title "# Import"
    And its line 20 is "Export", underlined with "===" on line 21
    When I run the check
    Then the check reports a problem on "docs/import.md:20" saying that "Export" is a second level-1 heading, while a doc has only one, its title
    And its hint is to write it as "## Export"

  Scenario: A "#" heading inside a block quote is not a second one
    Given a doc with the title "# Import"
    And a block quote in its text holds the line "# Example"
    When I run the check
    Then the check reports no problem for the doc

  Scenario: The first level-1 heading is the title even after other text
    Given a doc with status "implemented"
    And its text after the front matter starts with "Some text"
    And its later heading "# Import" is followed by "> **Not built yet.**"
    When I run the check
    Then the check reports that the doc does not start with its title heading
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

These cases pin down the first part of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status): in a scenario doc or a glossary, docspecsite ignores a build status (`specified`, `changed`, `implemented`), the `milestone` and `priority` fields and status notes, and warns about `implemented`.
How listings and the site show a doc without a status is in [status-notes.md](status-notes.md#listing-partly-built-docs).
Every scenario doc below names a current behavior doc in its `related` front-matter field unless the case says otherwise.
The glossary cases show where a glossary differs from a scenario doc or might be mistaken for one.
The cases on ignored values and status notes, and those on listings and the site, hold for a glossary as they do for a scenario doc.

```gherkin
Feature: Ignoring the build status of a scenario doc
  As a docs author
  I want docspecsite to read a scenario doc as if it had no build status, milestone, priority or status notes
  So that whether its cases are built is read only from the doc that owns their rules

  Scenario: An agreed scenario doc without a status passes
    Given a scenario doc without "status", "milestone" or "priority"
    When I run the check
    Then the check reports no problem and no warning for the doc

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

  Scenario: An implemented status gives one warning
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    When I run the check
    Then the output for the doc is one "front_matter.ignored_build_status" warning line for "docs/scenarios/import.md:1", at level 2
    And the warning says that "implemented" in "status" is ignored, since the doc has no build status

  Scenario Outline: An implemented status in a list gives one warning
    Given a scenario doc with status <status>
    And one of its sections starts with "> **Changed, not built yet.**"
    When I run the check
    Then the check gives one warning for the doc, about "implemented" in "status"
    And it reports no problem for the doc

    Examples:
      | status                 |
      | [implemented]          |
      | [implemented, changed] |
      | [draft, implemented]   |

  Scenario Outline: Other build statuses are ignored without a warning
    Given a scenario doc with status <status>
    When I run the check
    Then the check reports no problem and no warning for the doc

    Examples:
      | status               |
      | specified            |
      | changed              |
      | [specified, changed] |

  Scenario: What is left of the status is checked as in any doc
    Given a scenario doc with status [draft, specified]
    When I run the check
    Then the check reports no problem and no warning for the doc
    And the doc is listed with the status draft

  Scenario Outline: A status written with no value is still a problem
    Given a scenario doc "docs/scenarios/import.md" whose front matter has the line <line>
    When I run the check
    Then the check reports the same problem about "status" as for a behavior doc with that line

    Examples:
      | line         |
      | "status:"    |
      | "status: []" |

  Scenario: A milestone and a priority in a scenario doc are ignored
    Given a scenario doc with milestone "someday", which the roadmap does not list, and priority "high"
    When I run the check
    Then the check reports no problem and no warning for the doc

  Scenario: Status notes in a scenario doc are ordinary notes
    Given a scenario doc with status draft
    And the first note line right after its title "# Import" is "> **Built.**"
    And its section "## Export" starts with "> **Not built yet.**"
    When I run the check
    Then the check reports no problem and no warning for the doc

  Scenario: The directory decides the layer
    Given a doc in docs/scenarios/ with status implemented whose "layer" field says behavior
    When I run the check
    Then the check reports that its "layer" does not match its directory
    And it gives the warning about "implemented" in "status"

  Scenario: Docs of other layers still need a status
    Given a behavior doc without "status"
    When I run the check
    Then the check reports that the required field "status" is missing
```

```gherkin
Feature: Ignoring the build status of a glossary
  As a docs author
  I want docspecsite to read a glossary as if it had no build status, milestone, priority or status notes
  So that a glossary can gain terms without claiming anything about the code

  Scenario: An implemented status in a glossary gives one warning
    Given a doc "docs/behavior/glossary.md" with status implemented
    When I run the check
    Then the output for the doc is one "front_matter.ignored_build_status" warning line for "docs/behavior/glossary.md:1", at level 2
    And the warning says that "implemented" in "status" is ignored, since the doc has no build status

  Scenario: Other values in a glossary are ignored without a warning
    Given a doc "docs/behavior/glossary.md" with status specified, milestone "someday", which the roadmap does not list, and priority "high"
    And its section "## Terms" starts with "> **Not built yet.**"
    When I run the check
    Then the check reports no problem and no warning for the doc

  Scenario: An agreed glossary without a status is current
    Given a doc "docs/architecture/glossary.md" without "status"
    When I run the check
    Then the check reports no problem and no warning for the doc
    When I list the docs with status implemented
    Then the doc is not listed

  Scenario: A draft glossary is still listed as a draft
    Given a doc "docs/glossary.md" with status draft
    When I list the docs with status draft
    Then the doc is listed with the status draft

  Scenario: A doc below a glossary directory is a glossary
    Given a doc "docs/behavior/glossary/sub/terms.md" without "status"
    When I run the check
    Then the check reports no problem and no warning for the doc

  Scenario: A doc whose name only starts with "glossary" is not a glossary
    Given a doc "docs/behavior/glossary-old.md" without "status"
    When I run the check
    Then the check reports that the required field "status" is missing

  Scenario: A glossary in the scenarios directory is read as a glossary
    Given a doc "docs/scenarios/glossary.md" with status implemented and the related list []
    When I run the check
    Then the output for the doc is one "front_matter.ignored_build_status" warning line for "docs/scenarios/glossary.md:1", at level 2
    And the warning says that "implemented" in "status" is ignored, since the doc has no build status

  Scenario: A glossary need not name the docs it gives cases for
    Given a doc "docs/behavior/glossary.md" without "status", whose "layer" field says behavior and whose related list is []
    When I run the check
    Then the check reports no problem about "related"
```

```gherkin
Feature: Ignored values in listings and on the site
  As a docs author
  I want listings and the site to show a scenario doc as if it had no build status, milestone or priority
  So that no view suggests that its cases are built or planned on their own

  Background:
    Given a scenario doc "docs/scenarios/import.md" with status implemented, milestone "later" and priority "must"

  Scenario: list reads the doc as one without a status
    When I list the docs with status implemented
    Then the doc is not listed
    When I list the docs in the scenarios layer
    Then the doc is listed with an empty status

  Scenario: list reads the doc as one without a milestone or a priority
    When I list the docs with milestone "later" or with priority "must"
    Then the doc is not listed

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

These cases pin down the second part of [DSR-53](../behavior/docs-format.md#docs-without-a-build-status): a scenario doc without `status` (an agreed one) or with `status: draft` or `status: parked-draft` names in its `related` front-matter field at least one behavior or ui doc that is neither `deprecated` nor `redirect`.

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
      | related                                         |
      | [behavior/import.md]                            |
      | [ui/import.md]                                  |
      | [architecture/import.md, behavior/import.md]    |
      | [behavior/import.md#import]                     |

  Scenario Outline: An empty related list
    Given a scenario doc "docs/scenarios/import.md" with status <status> and the related list []
    When I run the check
    Then the check reports a problem on "docs/scenarios/import.md:1" saying that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect
    And its hint is to add to "related" the behavior or ui docs whose rules this doc gives cases for

    Examples:
      | status       |
      | draft        |
      | parked-draft |

  Scenario: A related list with docs of other layers only
    Given a scenario doc without "status" whose related list is [architecture/import.md, scenarios/export.md]
    When I run the check
    Then the check reports that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect

  Scenario: A related list with a glossary only
    Given a scenario doc without "status" whose related list is [behavior/glossary.md]
    When I run the check
    Then the check reports that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect

  Scenario: A related list with a deprecated behavior doc only
    Given a scenario doc without "status" whose related list is [behavior/import.md]
    And "behavior/import.md" has status deprecated
    When I run the check
    Then the check reports that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect
    And its hint also offers to write "status: deprecated" if they are all deprecated

  Scenario: A related entry that is not a doc does not count
    Given a scenario doc without "status" whose related list is [behavior/gone.md]
    And there is no doc "behavior/gone.md"
    When I run the check
    Then the check reports a broken link to "behavior/gone.md"
    And it reports that "related" names no behavior or ui doc with a build status that is neither deprecated nor redirect

  Scenario: A missing related list is a missing field
    Given a scenario doc without "status" and without "related"
    When I run the check
    Then the check reports that the required field "related" is missing
    And no other problem about "related" is reported

  Scenario: A related field that is not a list
    Given a scenario doc without "status" whose related field is the single path "behavior/import.md"
    When I run the check
    Then the check reports that "related" must be a list of strings
    And no other problem about "related" is reported

  Scenario Outline: Docs the rule does not apply to
    Given <doc> whose related list is []
    When I run the check
    Then the check reports no problem about "related"

    Examples:
      | doc                                     |
      | a scenario doc with status deprecated   |
      | a scenario doc with status redirect     |
      | the scenario index "scenarios/index.md" |
      | a behavior doc                          |
```

## Layers and doc kinds

These cases pin down how the rules of one doc follow from its layer and its doc kinds ([DSR-56](../behavior/layers-and-doc-kinds.md#requirements), [DSR-53](../behavior/docs-format.md#docs-without-a-build-status), [DSR-52](../behavior/docs-format.md#requirements)).
The tables are those of the example in [layers-and-doc-kinds.md](../behavior/layers-and-doc-kinds.md#the-layersname-and-doc_kindsname-tables), unless a case says otherwise.
The cases on statuses are in [status-notes.md](status-notes.md#statuses-a-layer-or-doc-kind-allows), and those on invalid tables, kind conflicts and declared fields are in [commands/check.md](commands/check.md#layers-and-doc-kinds-in-the-check).

```gherkin
Feature: The rules of a doc follow from its layer and doc kinds
  As a docs author
  I want to say which rules apply to the docs of a folder or of a kind
  So that layers such as experiments fit the method without a change to docspecsite

  Scenario: A project's layer gives its docs its own rules
    Given a "docspecsite.toml" with "[layers.experiments]" that sets build_tracked = false and a required_fields list without "status"
    And a doc "docs/experiments/cache-warmup/index.md" with status running and no "milestone" and no "priority"
    When I run the check
    Then the check reports no problem and no warning for the doc

  Scenario: A directory without a layer definition
    Given no "[layers.drafts]" table
    And a doc "docs/drafts/idea.md" with the "layer" field "drafts"
    When I run the check
    Then the check reports a layer problem that lists the defined layers
    And the hint says to define the layer in docspecsite.toml as "[layers.drafts]"

  Scenario: The directory decides the layer, not the field
    Given a doc "docs/experiments/cache-warmup.md" whose "layer" field is "behavior"
    When I run the check
    Then the check reports that its "layer" does not match its directory

  Scenario: A doc kind gives its docs rules on top of the layer's
    Given a "[doc_kinds.experiment_log]" with match = ["experiments/*/log/**"] and index_entry = "none"
    And a doc "docs/experiments/cache-warmup/log/day-one.md" that its directory's "index.md" does not list
    When I run the check
    Then the check reports no problem about the missing entry

  Scenario: A doc that matches no kind has the layer's rules alone
    Given the same tables
    And a doc "docs/experiments/cache-warmup/notes.md" that its directory's "index.md" does not list
    When I run the check
    Then the check reports a missing entry in its directory's "index.md"

  Scenario: A kind wins over its layer
    Given "[layers.experiments]" sets code_links = "checked"
    And "[doc_kinds.experiment_log]" sets code_links = "unchecked"
    And a doc "docs/experiments/cache-warmup/log/day-one.md" with a "code:" link to a removed element
    When I run the check
    Then the check reports no problem for that link

  Scenario: The kind of higher priority wins without a conflict
    Given "[doc_kinds.a]" and "[doc_kinds.b]" both match "experiments/x/log/day.md"
    And "a" sets index_entry = "none" and "b" sets index_entry = "folder" with priority = 1
    When I run the check
    Then the doc needs an entry in its directory's "index.md"
    And the check reports no kind conflict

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

  Scenario: A doc that is not build-tracked in a project layer
    Given a doc "docs/experiments/cache-warmup.md" with status [running, specified] and a "milestone" field
    When I run the check
    Then the check reports no problem about "status" and no warning about "specified"
    And the "milestone" is ignored

  Scenario: A project without tables is checked by the method's rules
    Given a "docspecsite.toml" with no "[layers.<name>]" and no "[doc_kinds.<name>]" table
    When I run the check on docs that follow the method
    Then the check reports no problem or warning about them

  Scenario: Code links that are not checked
    Given a layer with code_links = "unchecked"
    And a doc in it with a "code:" link to an element that no longer exists
    When I run the check
    Then the check reports no problem for the link
    And the build gives no warning for it, and the page shows the marker that the element no longer exists

  Scenario: Body checks that are off
    Given a kind with body_checks = false
    And a doc of that kind with text before its first level-1 heading and a line over the limit of "text.line_length"
    When I run the check
    Then the check reports no title problem and no text warning for the doc
    And a broken link in the doc is still reported

  Scenario: The title of a doc with front matter when the body checks are off
    Given a kind with body_checks = false
    And a doc of that kind with front matter whose "title" is "Log" and the first level-1 heading "# Day one"
    When the site is built
    Then the page's heading is "Log"

  Scenario: A directory whose docs need no entry needs no index
    Given "[doc_kinds.experiment_log]" with match = ["experiments/*/log/**"] and index_entry = "none"
    And docs "docs/experiments/cache-warmup/log/day-one.md" and "docs/experiments/cache-warmup/log/day-two.md"
    And no "docs/experiments/cache-warmup/log/index.md"
    When I run the check
    Then the check reports no missing "index.md" for "experiments/cache-warmup/log/"
    And it reports no missing entry for that directory in the "index.md" above it

  Scenario: A doc that needs an entry in a directory that needs no index
    Given the same tables, and a doc "docs/experiments/cache-warmup/log/summary.md" of another kind with index_entry = "folder"
    And no "docs/experiments/cache-warmup/log/index.md"
    When I run the check
    Then the check reports no missing entry for "summary.md"

  Scenario: A build status from another table is ignored without a settings problem
    Given "[layers.notes]" with build_tracked = false and no "statuses" option
    And "[doc_kinds.notes_log]" with match = ["notes/log/**"] and statuses = ["specified", "running"]
    And a doc "docs/notes/log/day-one.md" with status [running, specified]
    When I run the check
    Then the check reports no settings problem
    And the doc's status is read as running, with no problem and no ignored-status warning

  Scenario: A project layer with related_owners
    Given "[layers.experiments]" with related_owners = ["behavior"]
    And a doc "docs/experiments/cache-warmup.md" that names in "related" only a behavior doc "behavior/cache.md"
    When I run the check
    Then the check reports no problem when "behavior/cache.md" has status implemented, specified, changed or draft
    And the check reports that "related" names no owner when "behavior/cache.md" is deprecated or a redirect
    And the check reports that "related" names no owner when the named doc is in a layer that is not build-tracked
    And the check reports no owner problem when the named behavior doc has a custom status that its layer allows

  Scenario: An equal-priority conflict with the built-in glossary kind
    Given "[doc_kinds.terms]" with match = ["**/glossary.md"], priority = -1 and required_fields = ["title"]
    And a doc "docs/behavior/glossary.md"
    When I run the check
    Then the check reports one problem on "docspecsite.toml" that names "doc_kinds.glossary" and "doc_kinds.terms" and the option "required_fields"

  Scenario: A kind wins over its layer whatever its priority
    Given "[layers.experiments]" sets code_links = "checked"
    And "[doc_kinds.experiment_log]" with priority = -100 sets code_links = "unchecked"
    And a doc "docs/experiments/cache-warmup/log/day-one.md" with a "code:" link to a removed element
    When I run the check
    Then the check reports no problem for that link
    And the check reports no kind conflict

  Scenario: A declared field that is also required
    Given "[doc_kinds.experiment.fields.started]" with type = "date" and match = ["experiments/*/index.md"]
    And required_fields of the kind, listing "started" next to the method's fields
    And a doc "docs/experiments/cache-warmup/index.md" without "started"
    When I run the check
    Then the check reports that the required field "started" is missing
    And a doc of the kind with "started: 2026-12-01" passes

  Scenario: An old version of a doc that moved is read by the rules of its old place
    Given a doc that was below "docs/experiments/" in an older version and is below "docs/behavior/" now
    When the site is built
    Then the older version is read with the rules of its path at that time and today's definitions
```

```gherkin
Feature: Docs without a front-matter block
  As a docs author
  I want some docs, such as a log entry, to need no front matter
  So that I can write them as plain Markdown

  Background:
    Given a "[doc_kinds.experiment_log]" with front_matter = "optional" and body_checks = false

  Scenario: A doc without front matter is not a problem
    Given a doc "docs/experiments/cache-warmup/log/day-one.md" with no front-matter block
    When I run the check
    Then the check reports no problem for the doc

  Scenario: The page of a doc without front matter
    Given the same doc, with the first level-1 heading "# Day one"
    When the site is built
    Then the doc has a page in both site renderers titled "Day one"
    And the page has the breadcrumb and can be reached by a link

  Scenario: A doc without front matter or heading is titled by its file name
    Given a doc "docs/experiments/cache-warmup/log/day-one.md" with no front matter and no heading
    When the site is built
    Then its page is titled "day-one"

  Scenario: Listings leave the doc out
    Given the same doc
    When I run "list" and build the site
    Then "list", "llms.txt", the tag pages, the component pages and the status board do not show the doc

  Scenario: A front-matter block that loads is checked
    Given a doc of the kind whose front matter lacks a field in its "required_fields"
    When I run the check
    Then the check reports the missing field

  Scenario: A front-matter block that does not load is a problem
    Given a doc of the kind whose front-matter block is not valid YAML
    When I run the check
    Then the check reports a problem for the doc
```

## See also

- [behavior/docs-format.md](../behavior/docs-format.md#requirements) — DSR-52, the rule on a doc's title.
- [behavior/commands/check.md](../behavior/commands/check.md#what-the-check-reports) — the problem lines and hints of the check.
- [behavior/docs-format.md](../behavior/docs-format.md#docs-without-a-build-status) — DSR-53, the docs without a build status.
- [scenarios/status-notes.md](status-notes.md) — how the title and the sections below it get their status, and how a doc without a status is listed and shown.
