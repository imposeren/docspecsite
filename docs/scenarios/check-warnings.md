---
title: Check warnings and their levels — scenarios
summary: Exact cases for the warning levels and the fail-on threshold of the check, and for what each text warning kind measures, counts and leaves out.
layer: scenarios
components: [checks, cli]
tags: [checks, configuration]
related:
  - architecture/check-warnings.md
  - behavior/check-warnings.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - scenarios/commands/check.md
---

# Check warnings and their levels — scenarios

These scenarios pin down how a warning's level and the `fail-on` threshold decide the exit code of `docspecsite check`, and what the five text warning kinds measure ([DSR-54, DSR-55](../behavior/check-warnings.md#requirements)).
They use the default limits and levels unless a case says otherwise.
Cases for the warning that the check gives for an ignored build status are in [commands/check.md](commands/check.md#warnings-in-the-check).
Invalid settings and invalid options have no cases here; [The warning settings](#the-warning-settings) only shows that the other commands skip the `[check]` table.

## Levels and fail-on

A warning whose level is at or above fail-on fails the check, and a fail-on of 0 fails on no warning ([Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on)).

```gherkin
Feature: Levels and fail-on
  As a docs author
  I want to choose which warnings fail the check
  So that a project can start with warnings printed only and tighten the threshold later

  Background:
    Given a doc "docs/guides/setup.md" with one line of 900 characters that holds one sentence
    And the kind "text.line-length" has its default level 2

  Scenario Outline: A warning fails the check only at or above fail-on
    Given no doc has a problem
    And "docspecsite.toml" sets "fail-on" to <fail-on> in its "[check]" table
    When I run the check
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is <exit>

    Examples:
      | fail-on | exit |
      | 3       | 0    |
      | 2       | 1    |
      | 1       | 1    |
      | 0       | 0    |

  Scenario: Without a fail-on setting no warning fails the check
    Given no doc has a problem
    And "docspecsite.toml" has no "fail-on" setting
    When I run the check
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is 0

  Scenario: A problem fails the check whatever the fail-on
    Given the doc "docs/guides/other.md" has a broken link
    And "docspecsite.toml" sets "fail-on" to 0 in its "[check]" table
    When I run the check
    Then the problem line for "docs/guides/other.md" comes first, and the warning line after it
    And the exit code is 1

  Scenario: Each warning line names its level and its kind
    Given no doc has a problem
    When I run the check
    Then the output line starts with "warning(level=2): text.line-length: docs/guides/setup.md:"

  Scenario: The line names the kind that the setting changes the level of
    Given no doc has a problem
    And "docspecsite.toml" sets "level" to 3 for the kind "text.line-length"
    When I run the check
    Then the output line starts with "warning(level=3): text.line-length: "

  Scenario: A kind at level 0 prints nothing and is not counted
    Given no doc has a problem
    And "docspecsite.toml" sets "level" to 0 for the kind "text.line-length"
    And "docspecsite.toml" sets "fail-on" to 1 in its "[check]" table
    When I run the check
    Then nothing is reported
    And the exit code is 0
```

## Fail-on on the command line

`--fail-on` takes the place of the setting for one run, and `--strict` is the same as `--fail-on 1` ([Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on)).

```gherkin
Feature: Fail-on on the command line
  As a docs author
  I want to override the project's threshold for one run
  So that CI can be stricter than a commit hook and a local run can ignore the threshold

  Background:
    Given a doc "docs/guides/setup.md" with one line of 900 characters that holds one sentence
    And no doc has a problem

  Scenario: --fail-on takes the place of the setting
    Given "docspecsite.toml" sets "fail-on" to 3 in its "[check]" table
    When I run the check with --fail-on 2
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is 1

  Scenario: --fail-on 0 passes with warnings although the setting is set
    Given "docspecsite.toml" sets "fail-on" to 2 in its "[check]" table
    When I run the check with --fail-on 0
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is 0

  Scenario: --fail-on gives a threshold when the settings give none
    Given "docspecsite.toml" has no "fail-on" setting
    When I run the check with --fail-on 2
    Then the exit code is 1

  Scenario: --strict fails on a warning of level 1
    Given a doc "docs/guides/table.md" with a table cell of 250 characters
    And the line of "docs/guides/setup.md" is cut to 100 characters
    When I run the check with --strict
    Then the output is one warning line for "docs/guides/table.md", starting with "warning(level=1): text.table-cell-length: "
    And the exit code is 1

  Scenario: --strict is the same as --fail-on 1
    Given "docspecsite.toml" sets "fail-on" to 3 in its "[check]" table
    When I run the check with --strict
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is 1

  Scenario: The printed warnings do not depend on the fail-on
    When I run the check with --fail-on 2
    And I run the check with --fail-on 0
    Then both runs print the same warning line
    And the first exit code is 1 and the second is 0
```

## Default levels with fail-on 3

The kinds that report advice sit below level 3, so a project that fails on 3 is stopped only by a parenthesis inside another ([The warning kinds](../behavior/check-warnings.md#the-warning-kinds)).

```gherkin
Feature: Default levels with fail-on 3
  As a docs author
  I want a project that fails on level 3 to be stopped only by the most serious kind
  So that a big doc or a misread sentence end never blocks a commit

  Background:
    Given "docspecsite.toml" sets "fail-on" to 3 in its "[check]" table
    And no doc has a problem

  Scenario: A doc that is too big does not fail the check
    Given a doc "docs/guides/big.md" of 31000 characters with no other warning
    When I run the check
    Then the output is one warning line, starting with "warning(level=2): doc.size: docs/guides/big.md: "
    And the exit code is 0

  Scenario: A parenthesis inside another fails the check
    Given a doc "docs/guides/setup.md" with the line "Install it (see the note (below) first) before you start" on line 12
    When I run the check
    Then the output is one warning line, starting with "warning(level=3): text.nested-parentheses: docs/guides/setup.md:12: "
    And the exit code is 1
```

## Line length

A line whose visible text is longer than the limit gets one warning on that line ([text.line-length](../behavior/check-warnings.md#textline-length)).

```gherkin
Feature: Line length
  As a docs author
  I want a warning for a line that is too long
  So that I can split it before a reader has to scroll through it

  Background:
    Given no doc has a problem
    And the limit of "text.line-length" is its default, 800 characters

  Scenario: A line at the limit passes
    Given a doc with a paragraph line of 800 characters
    When I run the check
    Then nothing is reported

  Scenario: A line over the limit warns with the share over the limit
    Given a doc "docs/behavior/commands/check.md" with a paragraph line of 1674 characters on line 39
    When I run the check
    Then the output is one "text.line-length" warning line for "docs/behavior/commands/check.md:39", at level 2
    And the warning says that the line has 1674 characters, 109% over the limit of 800

  Scenario: The share is rounded down to a whole percent
    Given a doc with a paragraph line of 1599 characters
    When I run the check
    Then the warning says that the line is 99% over the limit of 800

  Scenario: A line less than one percent over the limit is just over
    Given a doc "docs/guides/setup.md" with a paragraph line of 805 characters on line 7
    When I run the check
    Then the output is one "text.line-length" warning line for "docs/guides/setup.md:7", at level 2
    And the warning says that the line has 805 characters, just over the limit of 800

  Scenario: A setting changes the limit
    Given "docspecsite.toml" sets "limit" to 100 for the kind "text.line-length"
    And a doc with a paragraph line of 101 characters
    When I run the check
    Then the warning says that the line has 101 characters, 1% over the limit of 100

  Scenario Outline: A heading, a list item and a block quote text are lines too
    Given a doc with <block> of 900 characters
    When I run the check
    Then the output is one "text.line-length" warning line

    Examples:
      | block                         |
      | a heading line                |
      | a list item line              |
      | a block quote line            |

  Scenario: Every line of a paragraph is measured on its own
    Given a doc with a paragraph of three lines of 500 characters each
    When I run the check
    Then nothing is reported

  Scenario: A link target does not count toward the length
    Given a doc with a paragraph line that shows 500 characters of text and a link whose target is 600 characters long
    When I run the check
    Then nothing is reported

  Scenario: A code span counts toward the length
    Given a doc with a paragraph line of 300 characters of text and a code span of 600 characters
    When I run the check
    Then the output is one "text.line-length" warning line

  Scenario: The text of a link and the alternative text of an image count
    Given a doc with a paragraph line of 400 characters of text, a link with 300 characters of text and an image with 200 characters of alternative text
    When I run the check
    Then the output is one "text.line-length" warning line

  Scenario: A table row is not measured as a line
    Given a doc with a table row of five cells of 180 characters each
    When I run the check
    Then nothing is reported

  Scenario Outline: Parts that a reader does not see as lines are not measured
    Given a doc with <part> holding a line of 900 characters
    When I run the check
    Then nothing is reported

    Examples:
      | part                       |
      | a fenced code block        |
      | an indented code block     |
      | the front matter           |
      | a link target definition   |
```

## Table cells

A table cell longer than the limit gets one warning on the line of its row ([text.table-cell-length](../behavior/check-warnings.md#texttable-cell-length)).

```gherkin
Feature: Table cell length
  As a docs author
  I want a warning for a table cell that is too long
  So that tables stay readable

  Background:
    Given no doc has a problem
    And the limit of "text.table-cell-length" is its default, 200 characters

  Scenario: A cell at the limit passes
    Given a doc with a table whose third cell in a row has 200 characters
    When I run the check
    Then nothing is reported

  Scenario: A cell over the limit warns on the line of its row
    Given a doc "docs/architecture/statuses.md" with a table row on line 41 whose third cell has 203 characters
    When I run the check
    Then the output is one "text.table-cell-length" warning line for "docs/architecture/statuses.md:41", at level 1
    And the warning says that table cell 3 has 203 characters, 1% over the limit of 200

  Scenario: A cell less than one percent over the limit is just over
    Given a doc with a table row on line 9 whose first cell has 201 characters
    When I run the check
    Then the warning says that table cell 1 has 201 characters, just over the limit of 200

  Scenario: Spaces around a cell's text do not count
    Given a doc with a table row whose cell has 200 characters of text and 10 spaces around it
    When I run the check
    Then nothing is reported

  Scenario: A header cell is measured like any other cell
    Given a doc with a table whose second header cell has 250 characters
    When I run the check
    Then the output is one warning line, starting with "warning(level=1): text.table-cell-length: "
    And the warning names table cell 2

  Scenario: A link target in a cell does not count toward its length
    Given a doc with a table cell that shows 100 characters of text and a link whose target is 300 characters long
    When I run the check
    Then nothing is reported

  Scenario: Sentences in a table cell are not counted
    Given a doc with a table cell of 150 characters that holds three sentences
    When I run the check
    Then nothing is reported
```

## Doc size

A doc file longer than the limit gets one warning without a line number ([doc.size](../behavior/check-warnings.md#docsize)).

```gherkin
Feature: Doc size
  As a docs author
  I want a warning for a doc that has grown too big
  So that I can consider splitting it

  Background:
    Given no doc has a problem
    And the limit of "doc.size" is its default, 30000 characters

  Scenario: A doc at the limit passes
    Given a doc file of 30000 characters
    When I run the check
    Then nothing is reported

  Scenario: A doc over the limit warns without a line number
    Given a doc "docs/architecture/docs-tooling.md" of 56012 characters
    When I run the check
    Then the output is one "doc.size" warning line, without a line number, for "docs/architecture/docs-tooling.md", at level 2
    And the warning says that the doc has 56012 characters, 86% over the limit of 30000

  Scenario: A doc less than one percent over the limit is just over
    Given a doc "docs/guides/big.md" of 30100 characters
    When I run the check
    Then the output is one "doc.size" warning line for "docs/guides/big.md", at level 2
    And the warning says that the doc has 30100 characters, just over the limit of 30000

  Scenario: The front matter and the code blocks count toward the size
    Given a doc of 20000 characters of text, 5000 characters of front matter and 6000 characters of code blocks
    When I run the check
    Then the output is one "doc.size" warning line

  Scenario: A warning without a line number comes before the line warnings of its doc
    Given a doc "docs/guides/big.md" of 31000 characters
    And the doc has a line of 900 characters that holds one sentence on line 3
    When I run the check
    Then the output is two warning lines
    And the first is the "doc.size" warning for "docs/guides/big.md"
    And the second is the "text.line-length" warning for "docs/guides/big.md:3"
```

## Sentences on a line

A line over the limit that holds more than one sentence gets one warning ([text.sentences-per-line](../behavior/check-warnings.md#textsentences-per-line), [Where a sentence ends](../behavior/check-warnings.md#where-a-sentence-ends)).

```gherkin
Feature: Sentences on a line
  As a docs author
  I want a warning for a long line that holds several sentences
  So that each sentence can go on a line of its own

  Background:
    Given no doc has a problem
    And the limit of "text.sentences-per-line" is its default, 120 characters

  Scenario: Two sentences on a short line pass
    Given a doc with the line "The first sentence is short. The second one is short too."
    When I run the check
    Then nothing is reported

  Scenario: A long line with one sentence passes
    Given a doc with a line of 400 characters that holds one sentence
    When I run the check
    Then nothing is reported

  Scenario: Two sentences on a line at the limit pass
    Given a doc with a line of 120 characters that holds two sentences
    When I run the check
    Then nothing is reported

  Scenario: A long line with three sentences warns
    Given a doc "docs/behavior/site.md" with a line on line 55 of 412 characters that holds three sentences
    When I run the check
    Then the output is one "text.sentences-per-line" warning line for "docs/behavior/site.md:55", at level 2
    And the warning says that the line of 412 characters holds 3 sentences, while a line over 120 characters holds one

  Scenario Outline: The end of a sentence is found with any end mark
    Given a doc with a line of 150 characters that holds one sentence end "<end>" followed by a space and the next sentence
    When I run the check
    Then the output is one "text.sentences-per-line" warning line, naming 2 sentences

    Examples:
      | end |
      | .   |
      | ?   |
      | !   |

  Scenario: The next sentence may start with a lower-case letter
    Given a doc with a line of 150 characters that holds "the end. the next" in its middle
    When I run the check
    Then the output is one "text.sentences-per-line" warning line, naming 2 sentences

  Scenario Outline: A sentence end is not counted when the next text does not start a sentence
    Given a doc with a line of 150 characters that holds "<text>" in its middle and no other sentence end
    When I run the check
    Then nothing is reported

    Examples:
      | text             |
      | version 3.5 is   |
      | see Fig. 3       |
      | it works.) Then  |

  Scenario Outline: A built-in abbreviation does not end a sentence
    Given a doc with a line of 150 characters that holds "<text>" in its middle and no other sentence end
    When I run the check
    Then nothing is reported

    Examples:
      | text                |
      | e.g. a list         |
      | i.e. a list         |
      | etc. and more       |
      | vs. the old way     |
      | cf. the other page  |
      | E.g. a list         |

  Scenario Outline: A code span or a link may start the next sentence
    Given a doc with a line of 150 characters that holds "<text>" in its middle
    When I run the check
    Then the output is one "text.sentences-per-line" warning line, naming 2 sentences

    Examples:
      | text                            |
      | It ends here. `code` starts one |
      | It ends here. [a link](x.md)    |

  Scenario: Text inside a code span is not looked at for sentence ends
    Given a doc with a line of 150 characters that holds the code span "`one. two`" and no other sentence end
    When I run the check
    Then nothing is reported

  Scenario Outline: A bold label at the start of the line is not a sentence
    Given a doc with the line "<line>" followed by more text, 150 characters in all, with one sentence
    When I run the check
    Then nothing is reported

    Examples:
      | line                                         |
      | **Changed, not built yet.** The old form works |
      | **Changed, not built yet**. The old form works |

  Scenario: A bold run in the middle of a line gives no exception
    Given a doc with a line of 150 characters that holds "Some text. **A bold run.** More text"
    When I run the check
    Then the output is one "text.sentences-per-line" warning line

  Scenario Outline: A project adds an abbreviation
    Given "docspecsite.toml" sets "extra-abbreviations" to ["<entry>"] for the kind "text.sentences-per-line"
    And a doc with a line of 150 characters that holds "approx. a hundred" in its middle and no other sentence end
    When I run the check
    Then nothing is reported

    Examples:
      | entry   |
      | approx. |
      | approx  |

  Scenario: Without the setting the same abbreviation ends a sentence
    Given a doc with a line of 150 characters that holds "approx. a hundred" in its middle and no other sentence end
    When I run the check
    Then the output is one "text.sentences-per-line" warning line, naming 2 sentences

  Scenario: A project replaces the sentence end
    Given "docspecsite.toml" sets "sentence-end" to "\\S;\\s+" for the kind "text.sentences-per-line"
    And a doc with a line of 150 characters that holds "one; two" in its middle and no other end mark
    When I run the check
    Then the output is one "text.sentences-per-line" warning line, naming 2 sentences

  Scenario: The abbreviations and the bold label apply to a replaced sentence end
    Given "docspecsite.toml" sets "sentence-end" to "\\S[.?!]\\s+" for the kind "text.sentences-per-line"
    And a doc with a line of 150 characters that holds "e.g. 12 items" in its middle and no other sentence end
    When I run the check
    Then nothing is reported
```

## Parentheses

A parenthesis inside another gets a warning on the line where the inner one opens ([text.nested-parentheses](../behavior/check-warnings.md#textnested-parentheses)).

```gherkin
Feature: Parentheses inside parentheses
  As a docs author
  I want a warning for a parenthesis inside another
  So that a sentence stays easy to read and a stray bracket is found

  Background:
    Given no doc has a problem

  Scenario: A pair inside a pair warns
    Given a doc "docs/x.md" with the line "A sentence (with an aside (and a second one) in it) ends here" on line 20
    When I run the check
    Then the output is one warning line, starting with "warning(level=3): text.nested-parentheses: docs/x.md:20: "

  Scenario: Pairs next to each other pass
    Given a doc "docs/x.md" with the line "A sentence (with one aside) and (another one) ends here"
    When I run the check
    Then nothing is reported

  Scenario: A pair inside a table cell warns
    Given a doc "docs/x.md" with a table cell "an aside (and (another one))" on line 8
    When I run the check
    Then the output is one "text.nested-parentheses" warning line for line 8

  Scenario Outline: A closing bracket without an opening one is passed over
    Given a doc "docs/x.md" with the list item line "<line>"
    When I run the check
    Then nothing is reported

    Examples:
      | line                          |
      | 1) the first step             |
      | a) the first choice (b) later |

  Scenario: A link inside a parenthesis is not a nested parenthesis
    Given a doc "docs/x.md" with the line "A sentence (see [the guide](guide.md)) ends here"
    When I run the check
    Then nothing is reported

  Scenario: A parenthesis in a code span is not looked at
    Given a doc "docs/x.md" with the line "A sentence (it calls `f(g(x))` once) ends here"
    When I run the check
    Then nothing is reported

  Scenario: A parenthesis in a link target is not looked at
    Given a doc "docs/x.md" with the line "A sentence (see [the page](page_(2).md)) ends here"
    When I run the check
    Then nothing is reported

  Scenario: One warning for a line, however many inner pairs open on it
    Given a doc "docs/x.md" with the line "A (b (c) and (d) and (e)) f" on line 5
    When I run the check
    Then the output is one "text.nested-parentheses" warning line for line 5

  Scenario: An outer pair closed on a later line is named by its lines
    Given a doc "docs/x.md" with these lines from line 20:
      """
      An aside (that opens here and
      holds a (second one) before it closes) ends here
      """
    When I run the check
    Then the output is one "text.nested-parentheses" warning line for "docs/x.md:21", at level 3
    And the warning says that a parenthesis is inside another, which opens on line 20 and closes on line 21

  Scenario: An outer parenthesis that is never closed runs to the end of its text block
    Given a doc "docs/x.md" with a paragraph on lines 9 to 14, holding an opening bracket on line 9 that is never closed
    And a pair of brackets on line 12
    When I run the check
    Then the output is one "text.nested-parentheses" warning line for "docs/x.md:12", at level 3
    And the warning says that a parenthesis is inside another, which opens on line 9 and is not closed before its text block ends on line 14

  Scenario: Each paragraph of a list item is a text block of its own
    Given a doc "docs/x.md" with a list item of two paragraphs
    And the first paragraph holds an opening bracket that is never closed
    And the second paragraph holds a pair of brackets
    When I run the check
    Then nothing is reported

  Scenario: With three levels the warning names the outermost parenthesis around the first inner pair
    Given a doc "docs/x.md" with these lines from line 5:
      """
      One (outer aside that opens here and
      holds (a second (and a third) one) before
      the outer one closes) ends here
      """
    When I run the check
    Then the output is one warning line, on line 6
    And the warning names the outer parenthesis as opening on line 5 and closing on line 7
```

## The warning settings

Only the check reads the `[check]` table ([`[check]`](../behavior/configuration.md#check)).

```gherkin
Feature: The warning settings
  As a docs author
  I want the commands other than the check to skip the warning settings
  So that a wrong warning setting never stops a build or a listing

  Scenario Outline: Other commands skip the [check] table
    Given "docspecsite.toml" sets "fail-on" to -1 in its "[check]" table
    When I <command>
    Then it reports nothing about the "[check]" table

    Examples:
      | command                                              |
      | build the site                                       |
      | list the docs                                        |
      | ask for the backlinks of "docs/guides/setup.md"      |
```

## The kind on every warning line

Each warning line names its level and then its kind ([The warning kinds](../behavior/check-warnings.md#the-warning-kinds)).

```gherkin
Feature: The kind on every warning line
  As a docs author
  I want each warning to name its kind and level
  So that I know which setting to change for it

  Scenario Outline: A warning line starts with its level and its kind
    Given a doc that gets a warning of the kind "<kind>"
    When I run the check
    Then the warning line starts with "warning(level=<level>): <kind>: <path>"

    Examples:
      | kind                                | level | path                   |
      | text.table-cell-length              | 1     | docs/guides/setup.md:  |
      | front-matter.ignored-build-status   | 2     | docs/scenarios/a.md:1: |
      | text.line-length                    | 2     | docs/guides/setup.md:  |
      | text.sentences-per-line             | 2     | docs/guides/setup.md:  |
      | doc.size                            | 2     | docs/guides/setup.md:  |
      | text.nested-parentheses             | 3     | docs/guides/setup.md:  |
```

## See also

- [Check warnings and their levels](../behavior/check-warnings.md) — the plain-language description.
- [The check command — scenarios](commands/check.md) — the check's other cases, and the warning for an ignored build status.
