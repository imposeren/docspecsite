---
title: Check warnings and their levels — scenarios
summary: Exact cases for the levels of the check's warnings, for whether a warning fails the check, and for what each kind measures.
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

These scenarios pin down how a warning's level and the `fail_on` threshold decide the exit code of `docspecsite check`, for which files a kind is turned off, and what the five text warning kinds and the summary length warning measure ([DSR-54, DSR-55](../behavior/check-warnings.md#requirements)).
They use the default limits and levels unless a case says otherwise.
Cases for the warning that the check gives for an ignored build status are in [commands/check.md](commands/check.md#warnings-in-the-check), and those for the old `decision` field of an ADR are in [docs-format.md](docs-format.md#statuses-of-adrs).
Invalid settings and invalid options have no cases here.
The section [The warning settings](#the-warning-settings) only shows that the other commands skip the `[check]` table.

## Levels and fail-on

A warning whose level is at or above fail-on fails the check, and a fail-on of 0 fails on no warning ([Levels and fail-on](../behavior/check-warnings.md#levels-and-fail-on)).

```gherkin
Feature: Levels and fail-on
  As a docs author
  I want to choose which warnings fail the check, for the project or for one run
  So that a project can tighten the threshold later and CI can be stricter than a commit hook

  Background:
    Given a doc "docs/guides/setup.md" with one line of 900 characters that holds one sentence
    And the kind "text.line_length" has its default level 2

  Scenario Outline: A warning fails the check only at or above fail-on
    Given no doc has a problem
    And "docspecsite.toml" has <setting> in its "[check]" table
    When I run the check
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is <exit>

    Examples:
      | setting             | exit |
      | "fail_on" set to 3  | 0    |
      | "fail_on" set to 2  | 1    |
      | "fail_on" set to 1  | 1    |
      | "fail_on" set to 0  | 0    |
      | no "fail_on"        | 0    |

  Scenario Outline: The command line takes the place of the setting
    Given no doc has a problem
    And "docspecsite.toml" sets "level" to <level> for the kind "text.line_length"
    And "docspecsite.toml" has <setting> in its "[check]" table
    When I run the check with <option>
    Then the output is one warning line for "docs/guides/setup.md"
    And the exit code is <exit>

    Examples:
      | level | setting            | option      | exit |
      | 2     | "fail_on" set to 3 | --fail-on 2 | 1    |
      | 2     | "fail_on" set to 2 | --fail-on 0 | 0    |
      | 2     | no "fail_on"       | --fail-on 2 | 1    |
      | 1     | "fail_on" set to 3 | --strict    | 1    |

  Scenario: A problem fails the check whatever the fail-on
    Given the doc "docs/guides/other.md" has a broken link
    And "docspecsite.toml" sets "fail_on" to 0 in its "[check]" table
    When I run the check
    Then the problem line for "docs/guides/other.md" comes first, and the warning line after it
    And the exit code is 1

  Scenario: The warning line names the kind and the level that the setting gives it
    Given no doc has a problem
    And "docspecsite.toml" sets "level" to 3 for the kind "text.line_length"
    When I run the check
    Then the output line starts with "warning(level=3): text.line_length: docs/guides/setup.md:"

  Scenario: A kind at level 0 prints nothing and is not counted
    Given no doc has a problem
    And "docspecsite.toml" sets "level" to 0 for the kind "text.line_length"
    And "docspecsite.toml" sets "fail_on" to 1 in its "[check]" table
    When I run the check
    Then nothing is reported
    And the exit code is 0
```

## Limits

A kind that measures a length warns only over its limit, and its message says how far over ([The warning kinds](../behavior/check-warnings.md#the-warning-kinds), [Visible text](../behavior/check-warnings.md#visible-text)).

```gherkin
Feature: Limits
  As a docs author
  I want every length measured against its limit in the same way
  So that I know when a text is too long and by how much

  Background:
    Given no doc has a problem
    And every limit is its default

  Scenario Outline: A text at the limit passes
    Given a doc with <text>
    When I run the check
    Then nothing is reported

    Examples:
      | text                                                |
      | a paragraph line of 800 characters, one sentence    |
      | a line of 120 characters that holds two sentences   |
      | a table cell of 200 characters                      |
      | 30000 characters in its whole file                  |

  Scenario Outline: A text less than one percent over the limit is just over
    Given a doc with <text>
    When I run the check
    Then the output is one "<kind>" warning line
    And the warning says that the text has <length> characters, just over the limit of <limit>

    Examples:
      | text                               | kind                   | length | limit |
      | a paragraph line of 805 characters | text.line_length       | 805    | 800   |
      | a table cell of 201 characters     | text.table_cell_length | 201    | 200   |
      | 30100 characters in its whole file | doc.size               | 30100  | 30000 |

  Scenario Outline: A link target does not count
    Given a doc with <text>
    When I run the check
    Then nothing is reported

    Examples:
      | text                                                                                  |
      | a paragraph line that shows 500 characters and has a link target of 600 characters    |
      | a table cell that shows 100 characters and has a link target of 300 characters        |

  Scenario: A setting changes the limit
    Given "docspecsite.toml" sets "limit" to 100 for the kind "text.line_length"
    And a doc with a paragraph line of 101 characters
    When I run the check
    Then the warning says that the line has 101 characters, 1% over the limit of 100
```

## Line length

A line whose visible text is longer than the limit gets one warning on that line ([text.line_length](../behavior/check-warnings.md#textline_length)).

```gherkin
Feature: Line length
  As a docs author
  I want a warning for a line that is too long
  So that I can split it before a reader has to scroll through it

  Background:
    Given no doc has a problem
    And the limit of "text.line_length" is its default, 800 characters

  Scenario: A line over the limit warns with the share over the limit
    Given a doc "docs/behavior/commands/check.md" with a paragraph line of 1674 characters on line 39
    When I run the check
    Then the output is one "text.line_length" warning line for "docs/behavior/commands/check.md:39", at level 2
    And the warning says that the line has 1674 characters, 109% over the limit of 800

  Scenario Outline: A heading, a list item and a block quote text are lines too
    Given a doc with <block> of 900 characters
    When I run the check
    Then the output is one "text.line_length" warning line

    Examples:
      | block                         |
      | a heading line                |
      | a list item line              |
      | a block quote line            |

  Scenario: Every line of a paragraph is measured on its own
    Given a doc with a paragraph of three lines of 500 characters each
    When I run the check
    Then nothing is reported

  Scenario Outline: What a reader sees of a line counts toward its length
    Given a doc with a paragraph line of 400 characters of text and <part>
    When I run the check
    Then the output is one "text.line_length" warning line

    Examples:
      | part                                                                                        |
      | a code span of 500 characters                                                               |
      | a link with 300 characters of text and an image with 200 characters of alternative text     |

  Scenario Outline: Parts that a reader does not see as lines are not measured
    Given a doc with <part>
    When I run the check
    Then nothing is reported

    Examples:
      | part                                                    |
      | a fenced code block holding a line of 900 characters    |
      | an indented code block holding a line of 900 characters |
      | front matter whose title is a line of 900 characters    |
      | a link target definition of 900 characters              |
      | a table row of five cells of 180 characters each        |
```

## Table cells

A table cell longer than the limit gets one warning on the line of its row ([text.table_cell_length](../behavior/check-warnings.md#texttable_cell_length)).

```gherkin
Feature: Table cell length
  As a docs author
  I want a warning for a table cell that is too long
  So that tables stay readable

  Background:
    Given no doc has a problem
    And the limit of "text.table_cell_length" is its default, 200 characters

  Scenario: A cell over the limit warns on the line of its row
    Given a doc "docs/architecture/statuses.md" with a table row on line 41 whose third cell has 203 characters
    When I run the check
    Then the output is one "text.table_cell_length" warning line for "docs/architecture/statuses.md:41", at level 1
    And the warning says that table cell 3 has 203 characters, 1% over the limit of 200

  Scenario: Spaces around a cell's text do not count
    Given a doc with a table row whose cell has 200 characters of text and 10 spaces around it
    When I run the check
    Then nothing is reported

  Scenario: A header cell is measured like any other cell
    Given a doc with a table whose second header cell has 250 characters
    When I run the check
    Then the output is one warning line, starting with "warning(level=1): text.table_cell_length: "
    And the warning names table cell 2

  Scenario: Sentences in a table cell are not counted
    Given a doc with a table cell of 150 characters that holds three sentences
    When I run the check
    Then nothing is reported
```

## Off for some paths

A kind is off for the files that a glob of its `off_for_paths` setting matches, and stays on for the others ([Off for some paths](../behavior/check-warnings.md#off-for-some-paths)).

```gherkin
Feature: Off for some paths
  As a docs author
  I want to turn a warning kind off for the docs it does not fit
  So that the warnings that are printed deserve a look

  Background:
    Given no doc has a problem
    And the docs "docs/scenarios/export.md" and "docs/behavior/export.md" have 31000 characters each

  Scenario Outline: A kind is off only for the files a glob matches
    Given "off_for_paths" of "doc.size" is <globs>
    When I run the check with "--strict"
    Then the output is one "doc.size" warning line for each of <docs warned about>
    And the exit code is <exit>

    Examples:
      | globs                                       | docs warned about                                       | exit |
      | not set                                     | "docs/behavior/export.md" and "docs/scenarios/export.md" | 1    |
      | ["docs/scenarios/**"]                       | "docs/behavior/export.md"                               | 1    |
      | ["docs/scenarios/**", "docs/behavior/**"]   | no doc                                                  | 0    |
      | ["docs/scenarios"]                          | "docs/behavior/export.md" and "docs/scenarios/export.md" | 1    |
      | ["docs/Scenarios/**"]                       | "docs/behavior/export.md" and "docs/scenarios/export.md" | 1    |
      | ["scenarios/**"]                            | "docs/behavior/export.md" and "docs/scenarios/export.md" | 1    |

  Scenario: Level 0 turns a kind off for every file, whatever its globs
    Given "off_for_paths" of "doc.size" is ["docs/scenarios/**"]
    And the level of "doc.size" is 0
    When I run the check with "--strict"
    Then the output has no "doc.size" warning line
    And the exit code is 0

  Scenario: The other kinds still report on a matched file
    Given "off_for_paths" of "doc.size" is ["docs/scenarios/**"]
    And "docs/scenarios/export.md" has a line of 900 characters that holds one sentence on line 12
    When I run the check
    Then the output is two warning lines
    And one is the "doc.size" warning for "docs/behavior/export.md"
    And the other is the "text.line_length" warning for "docs/scenarios/export.md:12"

  Scenario: A glob covers code files by their paths from the repo root
    Given only the docstrings of "src/example/api.py" and "src/example/core.py" have roles that match several code elements
    And "off_for_paths" of "code.ambiguous_role" is ["src/example/api.py"]
    When I run the check with "--optional-checks code"
    Then the only "code.ambiguous_role" warnings are for "src/example/core.py"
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

  Scenario: A doc over the limit warns without a line number
    Given a doc "docs/architecture/docs-tooling.md" of 56012 characters
    When I run the check
    Then the output is one "doc.size" warning line, without a line number, for "docs/architecture/docs-tooling.md", at level 2
    And the warning says that the file has 56012 characters, 86% over the limit of 30000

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
    And the second is the "text.line_length" warning for "docs/guides/big.md:3"
```

## Summary length

A `summary` longer than the limit gets one warning on the doc's first line ([front_matter.summary_length](../behavior/check-warnings.md#front_mattersummary_length)).

```gherkin
Feature: Summary length
  As a docs author
  I want a warning for a summary that has grown too long
  So that I rewrite it as the doc's general idea

  Background:
    Given no doc has a problem
    And the limit of "front_matter.summary_length" is its default, 200 characters

  Scenario: A summary at the limit passes
    Given a doc with a summary of 200 characters
    When I run the check
    Then nothing is reported

  Scenario: A summary over the limit warns on the doc's first line
    Given a doc "docs/guides/setup.md" with a summary of 361 characters
    When I run the check
    Then the output is one "front_matter.summary_length" warning line for "docs/guides/setup.md:1", at level 1
    And the warning says that the summary has 361 characters, 80% over the limit of 200
    And the exit code is 0

  Scenario: Line breaks around the summary do not count
    Given a doc with a summary of 200 characters, written as a YAML block that ends with a line break
    When I run the check
    Then nothing is reported

  Scenario: The summary is measured where the body is not checked
    Given a doc whose rule set has "body_checks = false"
    And the doc has a summary of 361 characters
    When I run the check
    Then the output is one "front_matter.summary_length" warning line
```

## Sentences on a line

A line over the limit that holds more than one sentence gets one warning ([text.sentences_per_line](../behavior/check-warnings.md#textsentences_per_line), [Where a sentence ends](../behavior/check-warnings.md#where-a-sentence-ends)).

```gherkin
Feature: Sentences on a line
  As a docs author
  I want a warning for a long line that holds several sentences
  So that each sentence can go on a line of its own

  Background:
    Given no doc has a problem
    And the limit of "text.sentences_per_line" is its default, 120 characters

  Scenario Outline: A short line, or one sentence, passes
    Given a doc with <line>
    When I run the check
    Then nothing is reported

    Examples:
      | line                                                                       |
      | the line "The first sentence is short. The second one is short too."       |
      | a line of 400 characters that holds one sentence                           |

  Scenario: A long line with three sentences warns
    Given a doc "docs/behavior/site.md" with a line on line 55 of 412 characters that holds three sentences
    When I run the check
    Then the output is one "text.sentences_per_line" warning line for "docs/behavior/site.md:55", at level 2
    And the warning says that the line of 412 characters holds 3 sentences, while a line over 120 characters holds one

  Scenario Outline: A text that ends a sentence
    Given a doc with a line of 150 characters that holds "<text>" in its middle and no other sentence end
    When I run the check
    Then the output is one "text.sentences_per_line" warning line, naming <number> sentences

    Examples:
      | text                                 | number |
      | It ends here. The next               | 2      |
      | Does it end here? The next           | 2      |
      | It ends here! The next               | 2      |
      | the end. the next                    | 2      |
      | It ends here. `code` starts one      | 2      |
      | It ends here. [a link](x.md)         | 2      |
      | approx. a hundred                    | 2      |
      | Some text. **A bold run.** More text | 3      |

  Scenario Outline: A text that does not end a sentence
    Given a doc with a line of 150 characters that holds "<text>" in its middle and no other sentence end
    When I run the check
    Then nothing is reported

    Examples:
      | text                |
      | version 3.5 is      |
      | see Fig. 3          |
      | it works.) Then     |
      | the span `one. two` |
      | e.g. a list         |
      | i.e. a list         |
      | etc. and more       |
      | vs. the old way     |
      | cf. the other page  |
      | E.g. a list         |

  Scenario Outline: A bold label at the start of the line is not a sentence
    Given a doc with the line "<line>" followed by more text, 150 characters in all, with one sentence
    When I run the check
    Then nothing is reported

    Examples:
      | line                                         |
      | **Changed, not built yet.** The old form works |
      | **Changed, not built yet**. The old form works |

  Scenario Outline: A project adds an abbreviation
    Given "docspecsite.toml" sets "extra_abbreviations" to ["<entry>"] for the kind "text.sentences_per_line"
    And a doc with a line of 150 characters that holds "approx. a hundred" in its middle and no other sentence end
    When I run the check
    Then nothing is reported

    Examples:
      | entry   |
      | approx. |
      | approx  |

  Scenario: A project replaces the sentence end
    Given "docspecsite.toml" sets "sentence_end" to "\\S;\\s+" for the kind "text.sentences_per_line"
    And a doc with a line of 150 characters that holds "one; two" in its middle and no other end mark
    When I run the check
    Then the output is one "text.sentences_per_line" warning line, naming 2 sentences

  Scenario: The abbreviations apply to a replaced sentence end
    Given "docspecsite.toml" sets "sentence_end" to "\\S[.?!]\\s+" for the kind "text.sentences_per_line"
    And a doc with a line of 150 characters that holds "e.g. 12 items" in its middle and no other sentence end
    When I run the check
    Then nothing is reported
```

## Parentheses

A parenthesis inside another gets a warning on the line where the inner one opens ([text.nested_parentheses](../behavior/check-warnings.md#textnested_parentheses)).

```gherkin
Feature: Parentheses inside parentheses
  As a docs author
  I want a warning for a parenthesis inside another
  So that a sentence stays easy to read and a stray parenthesis is found

  Background:
    Given no doc has a problem

  Scenario Outline: A pair inside a pair warns once on its line
    Given a doc "docs/x.md" with the line "<line>" on line 20
    When I run the check
    Then the output is one warning line, starting with "warning(level=3): text.nested_parentheses: docs/x.md:20: "

    Examples:
      | line                                                          |
      | A sentence (with an aside (and a second one) in it) ends here |
      | A (b (c) and (d) and (e)) f                                   |

  Scenario Outline: A text without a nested parenthesis passes
    Given a doc "docs/x.md" with <text>
    When I run the check
    Then nothing is reported

    Examples:
      | text                                                                                                                  |
      | the line "A sentence (with one aside) and (another one) ends here"                                                    |
      | the list item line "1) the first step"                                                                                |
      | the list item line "a) the first choice (b) later"                                                                    |
      | the line "A sentence (see [the guide](guide.md)) ends here"                                                           |
      | the line "A sentence (it calls `f(g(x))` once) ends here"                                                             |
      | the line "A sentence (see [the page](page_(2).md)) ends here"                                                         |
      | a list item of two paragraphs, the first with an opening parenthesis that is never closed, the second with a pair     |

  Scenario: A pair inside a table cell warns
    Given a doc "docs/x.md" with a table cell "an aside (and (another one))" on line 8
    When I run the check
    Then the output is one "text.nested_parentheses" warning line for line 8

  Scenario Outline: An outer parenthesis on an earlier line is named by its line
    Given a doc "docs/x.md" with a paragraph that has an opening parenthesis on line 9 and a pair of parentheses on line 12
    And the parenthesis of line 9 is <closing>
    When I run the check
    Then the output is one "text.nested_parentheses" warning line for "docs/x.md:12", at level 3
    And the warning says that the outer parenthesis opens on line 9

    Examples:
      | closing                              |
      | closed on line 14 of the paragraph   |
      | never closed                         |

  Scenario: With three levels the warning names the outermost parenthesis
    Given a doc "docs/x.md" with these lines from line 5:
      """
      One (outer aside that opens here and
      holds (a second (and a third) one) before
      the outer one closes) ends here
      """
    When I run the check
    Then the output is one warning line, on line 6
    And the warning says that the outer parenthesis opens on line 5
```

## The warning settings

Only the check reads the `[check]` table ([`[check]`](../behavior/configuration.md#check)).

```gherkin
Feature: The warning settings
  As a docs author
  I want the commands other than the check to skip the warning settings
  So that a wrong warning setting never stops a build or a listing

  Scenario Outline: Other commands skip the [check] table
    Given "docspecsite.toml" sets "fail_on" to -1 in its "[check]" table
    When I <command>
    Then it reports nothing about the "[check]" table

    Examples:
      | command                                              |
      | build the site                                       |
      | list the docs                                        |
      | ask for the backlinks of "docs/guides/setup.md"      |
```

## See also

- [Check warnings and their levels](../behavior/check-warnings.md) — the plain-language description.
- [The check command — scenarios](commands/check.md) — the check's other cases, and the warning for an ignored build status.
