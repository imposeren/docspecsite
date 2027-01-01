---
title: The check command — scenarios
summary: Exact cases for what `docspecsite check` reports and how the project's settings change the result.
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
Anchors in links to a Markdown file follow ([DSR-20](../../behavior/commands/check.md#requirements)), then links to a sibling repo ([DSR-57](../../behavior/commands/check.md#requirements)), then the links, the title and the text of files outside `docs/` ([DSR-59](../../behavior/commands/check.md#requirements)).
Then come a warning in the check, the problems in `docspecsite.toml` that stop the check, an unknown component in the `[code_components]` setting ([configuration.md](../../behavior/configuration.md#settings)), and docs whose page would take the address of a generated page.
The last are the drafts that an index may leave out.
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

## Links to a Markdown file

An anchor in a doc's link to a Markdown file must be a heading of that file, also when the file lies outside `docs/` ([check.md](../../behavior/commands/check.md#what-the-check-reports)).

```gherkin
Feature: Checking an anchor in a link to a Markdown file
  As a docs author
  I want the check to find a missing heading in any Markdown file of the repo
  So that a link to a file such as "CLAUDE.md" breaks as loudly as a link to a doc

  Scenario: A link to a heading that a file outside docs has
    Given "CLAUDE.md" has the heading "## Commands"
    And the doc "docs/import.md" links to "../CLAUDE.md#commands"
    When I run the check
    Then the check reports no problem for that link

  Scenario: A link to a heading that a file outside docs does not have
    Given "CLAUDE.md" has no heading "Remove"
    And the doc "docs/import.md" links to "../CLAUDE.md#remove" on line 7
    When I run the check
    Then the check reports a problem on "docs/import.md:7" saying that "CLAUDE.md" has no heading "#remove"
```

## Links to a sibling repo

A link to a repo beside the checked one is accepted when the project lists that repo, and its target is looked up only where that repo is cloned ([check.md](../../behavior/commands/check.md#links-to-a-sibling-repo), [configuration.md](../../behavior/configuration.md#sibling-repos)).

```gherkin
Feature: Checking links to a sibling repo
  As a docs author
  I want to link to the docs of a repo cloned beside mine
  So that I can follow the link in my editor, and a mistyped one is reported where it can be looked up

  Background:
    Given the doc "docs/import.md" has one link that leaves the repo, on line 7
    And no doc has another problem or warning

  Scenario Outline: A target that is there passes
    Given "[sibling_repos]" lists "example-core"
    And "example-core" is cloned, with the folder "src" and the doc "docs/setup.md" that has the heading "## Install"
    And the link on line 7 is "<link>"
    When I run the check
    Then the check reports no problem and no warning

    Examples:
      | link                                      |
      | ../../example-core/docs/setup.md          |
      | ../../example-core/docs/setup.md#install  |
      | ../../example-core/src                    |
      | ../../example-core/docs#anything          |
      | ../../example-core                        |
      | ../../example-core/                       |

  Scenario Outline: A target that is not there is a warning
    Given "[sibling_repos]" lists "example-core"
    And "example-core" is cloned, with the doc "docs/setup.md" that has no heading "Remove"
    And the link on line 7 is "<link>"
    When I run the check
    Then the output is one warning line that starts with "warning(level=1): link.sibling_target: docs/import.md:7: "
    And its message names <named>
    And the exit code is 0

    Examples:
      | link                                     | named                                               |
      | ../../example-core/docs/gone.md          | "example-core" and "docs/gone.md"                   |
      | ../../example-core/docs/setup.md#remove  | "#remove", "example-core" and "docs/setup.md"       |

  Scenario Outline: A Markdown file whose headings cannot be read
    Given "[sibling_repos]" lists "example-core"
    And "example-core" is cloned, with a doc "docs/setup.md" that is not valid UTF-8
    And the link on line 7 is "<link>"
    When I run the check
    Then <result>

    Examples:
      | link                                      | result                                                                                                    |
      | ../../example-core/docs/setup.md#install  | the output is one "link.sibling_target" warning that names "example-core", "docs/setup.md" and the reason |
      | ../../example-core/docs/setup.md          | the check reports no problem and no warning                                                               |

  Scenario: A listed repo that is not cloned
    Given "[sibling_repos]" lists "example-core"
    And there is no folder "example-core" beside the checked repo's folder
    And the link on line 7 is "../../example-core/docs/gone.md"
    When I run the check
    Then the check reports no problem and no warning

  Scenario Outline: A repo that is not listed
    Given "[sibling_repos]" does not list "example-core"
    And "example-core" <state>
    And the link on line 7 is "<link>"
    When I run the check
    Then the check reports a problem on "docs/import.md:7" saying that the link points outside the repository
    And its hint names the setting "sibling_repos"
    And the exit code is 1

    Examples:
      | state                            | link                              |
      | is cloned, with "docs/setup.md"  | ../../example-core/docs/setup.md  |
      | is not cloned                    | ../../example-core/docs/setup.md  |
      | is cloned                        | ../../example-core                |

  Scenario Outline: A link that leads out of the repo but not to a sibling repo
    Given "[sibling_repos]" lists "example-core"
    And the link on line 7 is "<link>"
    When I run the check
    Then the check reports a problem on "docs/import.md:7" saying that the link points outside the repository
    And the problem has no hint

    Examples:
      | link                                  |
      | ../..                                 |
      | ../../../example-core/docs/setup.md   |

  Scenario: An address that is not text
    Given "[sibling_repos]" gives "example-core" the number 1
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "sibling_repos.example-core"
    And the exit code is 1
```

## Files outside docs

The check covers the links, the title and the text of the Markdown files outside `docs/` that a project lists ([check.md](../../behavior/commands/check.md#files-outside-docs), [configuration.md](../../behavior/configuration.md#check)).

```gherkin
Feature: Checking the links, the title and the text of files outside docs
  As a docs author
  I want files such as "CLAUDE.md" checked by the rules of a doc
  So that a broken link, a misplaced title or a text that is hard to read does not pass unnoticed

  Background:
    Given "files_outside_docs" is ["CLAUDE.md", "tools/**/*.md"] in the "[check]" table
    And the doc "docs/setup.md" has the heading "## Install"
    And no file has a problem or a warning except those a case gives it

  Scenario Outline: A broken link in a listed outside file
    Given "CLAUDE.md" links to "<link>" on line 7
    When I run the check
    Then the check reports a problem on "CLAUDE.md:7" saying that <problem>
    And the exit code is 1

    Examples:
      | link                   | problem                                         |
      | docs/gone.md           | "docs/gone.md" does not exist                   |
      | docs/setup.md#remove   | "docs/setup.md" has no heading "#remove"        |
      | tools/README.md#remove | "tools/README.md" has no heading "#remove"      |
      | #remove                | "CLAUDE.md" has no heading "#remove"            |
      | docs/#remove           | "docs/index.md" has no heading "#remove"        |

  Scenario Outline: A link that passes
    Given "CLAUDE.md" has the heading "## Commands"
    And the repo has the folder "tools" and the file "local.txt" that the version control ignores
    And "CLAUDE.md" links to "<link>"
    When I run the check
    Then the check reports no problem and no warning

    Examples:
      | link                      |
      | docs/setup.md             |
      | docs/setup.md#install     |
      | #commands                 |
      | tools                     |
      | tools#anything            |
      | local.txt                 |
      | https://example.com/gone  |
      | code:example.gone         |

  Scenario: A link starts at the folder of its file
    Given "tools/agents/review.md" links to "../../docs/setup.md#install"
    When I run the check
    Then the check reports no problem and no warning

  Scenario: A path in backticks is not a link
    Given "CLAUDE.md" names the missing file "docs/gone.md" in backticks
    When I run the check
    Then the check reports no problem and no warning

  Scenario Outline: A link of a wrong form
    Given "CLAUDE.md" has <link> on line 7
    When I run the check
    Then the check reports a problem on "CLAUDE.md:7"

    Examples:
      | link                                      |
      | a link with an empty target               |
      | a link to "code:"                         |
      | a link to "ftp://example.com/setup"       |
      | a link to "web-api:orders"                |
      | a link to "/docs/setup.md"                |

  Scenario Outline: A link to a Markdown file whose headings cannot be read
    Given "notes.md" is not valid UTF-8
    And "CLAUDE.md" links to "<link>" on line 7
    When I run the check
    Then <result>

    Examples:
      | link             | result                                                                                  |
      | notes.md#install | the check reports a problem on "CLAUDE.md:7" that names "#install", "notes.md" and the reason |
      | notes.md         | the check reports no problem and no warning                                             |

  Scenario Outline: A link that leaves the repo
    Given "[sibling_repos]" lists "example-core" and not "example-app"
    And "example-core" is cloned, without the file "docs/gone.md"
    And "CLAUDE.md" links to "<link>" on line 7
    When I run the check
    Then <result>

    Examples:
      | link                        | result                                                                                                                |
      | ../example-core/docs/gone.md | the output is one warning line that starts with "warning(level=1): link.sibling_target: CLAUDE.md:7: "               |
      | ../example-app/README.md    | the check reports a problem on "CLAUDE.md:7" that the link points outside the repository, with a hint that names "sibling_repos" |
      | ../../example-core          | the check reports a problem on "CLAUDE.md:7" that the link points outside the repository, without a hint             |

  Scenario: A warning kind that is off for a listed outside file
    Given "off_for_paths" of "link.sibling_target" is ["CLAUDE.md"]
    And "[sibling_repos]" lists "example-core", which is cloned without the file "docs/gone.md"
    And "CLAUDE.md" links to "../example-core/docs/gone.md"
    When I run the check
    Then the check reports no problem and no warning

  Scenario Outline: A matched file is read wherever it lies
    Given "files_outside_docs" is <globs>
    And <file> has a broken link
    When I run the check
    Then the check reports that broken link once

    Examples:
      | globs                 | file                                                              |
      | ["tools/**/*.md"]     | "tools/new.md", which the version control does not track,         |
      | ["tools/**/*.md"]     | "tools/local.md", which the version control ignores,              |
      | ["**/*.md"]           | ".venv/lib/README.md"                                             |
      | ["CLAUDE.md", "*.md"] | "CLAUDE.md"                                                       |
      | ["CLAUDE.md"]         | "CLAUDE.md", a symlink to the file "AGENTS.md",                   |
      | ["tools/agents/*.md"] | "tools/agents/review.md", in the symlinked folder "tools/agents", |
      | ["**/*.md"]           | the doc "docs/setup.md"                                           |

  Scenario: The links of a symlink start at the folder of the symlink
    Given "tools/CLAUDE.md" is a symlink to "shared/agents.md"
    And the repo has the file "tools/README.md" and no file "shared/README.md"
    And the text of "shared/agents.md" links to "README.md"
    When I run the check
    Then the check reports no problem and no warning

  Scenario: "**" does not go into a symlinked folder
    Given "tools/agents" is a symlink to the folder "shared/agents"
    And "shared/agents/review.md" has a broken link
    When I run the check
    Then the check reports no problem and no warning

  Scenario Outline: A file that is not read
    Given "files_outside_docs" is ["tools/**"]
    And <file> has a broken link
    When I run the check
    Then the check reports no problem and no warning

    Examples:
      | file                                                                            |
      | "README.md"                                                                     |
      | "tools/notes.txt"                                                               |
      | "tools/locked/review.md", in a folder that the check has no permission to read, |

  Scenario Outline: A list without a file to check
    Given "files_outside_docs" is <globs>
    And "CLAUDE.md" has a broken link
    When I run the check
    Then the check reports no problem and no warning

    Examples:
      | globs             |
      | not set           |
      | ["gone/**/*.md"]  |

  Scenario Outline: An entry without a wildcard that gives no file
    Given "files_outside_docs" is ["CLAUDE.md", <entry>]
    And the repo has the file "tools/notes.txt" and no file "gone.md"
    And the file "tools/locked/review.md" is in a folder that the check has no permission to read
    And the doc "docs/setup.md" has a broken link
    When I run the check
    Then the check reports a problem on "docspecsite.toml", without a line number, that names "check.files_outside_docs[1]" and <entry>
    And its hint offers to name a Markdown file outside "docs/" or to use a wildcard
    And the broken link in "docs/setup.md" is still reported
    And the exit code is 1

    Examples:
      | entry                    |
      | "gone.md"                |
      | "tools"                  |
      | "tools/notes.txt"        |
      | "tools/locked/review.md" |
      | "docs/setup.md"          |
      | "."                      |

  Scenario: A listed outside file that is not valid UTF-8
    Given "CLAUDE.md" is not valid UTF-8
    And "tools/README.md" has a broken link
    When I run the check
    Then the check reports one problem on "CLAUDE.md" and the broken link in "tools/README.md"

  Scenario: A listed symlink that leads to nothing
    Given "CLAUDE.md" is a symlink to the missing file "AGENTS.md"
    When I run the check
    Then the check reports one problem, on "CLAUDE.md"

  Scenario: Problems are sorted by the path as printed
    Given the doc "docs/usage.md" has a broken link
    And "tools/README.md" has a broken link
    When I run the check
    Then the problem on "docs/usage.md" comes before the problem on "tools/README.md"

  Scenario Outline: A listed outside file that does not start with its title
    Given "CLAUDE.md" has <text>
    When I run the check
    Then the check reports a problem on "CLAUDE.md:<line>" saying that the file does not start with its title heading
    And its hint is to <hint>

    Examples:
      | text                                                                                                                | line | hint                                                       |
      | no front matter, "## Commands" on line 1 and no level-1 heading                                                     | 1    | add a "#" title heading at the top, after any front matter |
      | front matter with the title "Guide" on lines 1 to 3, "## Commands" on line 5 and no level-1 heading                 | 5    | add a "#" title heading at the top, after any front matter |
      | front matter that is not valid YAML on lines 1 to 3, "## Commands" on line 5 and no level-1 heading                 | 5    | add a "#" title heading at the top, after any front matter |
      | "Some text" on line 1 and "# Guide" on line 3                                                                       | 1    | move this text below "# Guide", or remove it               |

  Scenario: A second level-1 heading in a listed outside file
    Given "CLAUDE.md" has the title "# Guide" and the heading "# Commands" on line 20
    When I run the check
    Then the check reports a problem on "CLAUDE.md:20" saying that "# Commands" is a second level-1 heading, while a file has only one, its title
    And its hint is to write it as "## Commands"

  Scenario Outline: The front matter is not checked
    Given "CLAUDE.md" has <front matter>, then the title "# Guide"
    When I run the check
    Then the check reports no problem and no warning

    Examples:
      | front matter                                                    |
      | no front matter                                                 |
      | a front-matter block that is not valid YAML                     |
      | a front-matter block without "title", "layer" and "status"      |
      | a front-matter block whose "summary" has 300 characters         |

  Scenario Outline: A text warning on a listed outside file
    Given "CLAUDE.md" has <text>
    When I run the check
    Then the output is one warning line that starts with "<start>"
    And the exit code is 0

    Examples:
      | text                                                                  | start                                              |
      | a line of 900 characters that holds one sentence on line 7            | warning(level=2): text.line_length: CLAUDE.md:7:   |
      | 29000 characters of text after a front-matter block of 2000 characters | warning(level=2): doc.size: CLAUDE.md:             |

  Scenario: A text warning kind that is off for a listed outside file
    Given "off_for_paths" of "text.line_length" is ["CLAUDE.md"]
    And "CLAUDE.md" has a line of 900 characters that holds one sentence
    When I run the check
    Then the check reports no problem and no warning

  Scenario: A doc kind does not turn the checks of a listed outside file off
    Given a doc kind that matches every doc has "body_checks" set to false
    And "CLAUDE.md" has no level-1 heading
    When I run the check
    Then the check reports that "CLAUDE.md" does not start with its title heading

  Scenario: Line numbers count the front matter
    Given "tools/README.md" has a front-matter block on lines 1 to 4 and a broken link on line 7
    When I run the check
    Then the check reports a problem on "tools/README.md:7"

  Scenario Outline: An entry that is not a valid glob
    Given "files_outside_docs" is [<entry>]
    And the doc "docs/setup.md" has a broken link
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "check.files_outside_docs[0]"
    And the broken link is not reported
    And the exit code is 1

    Examples:
      | entry            |
      | ""               |
      | "/tools/*.md"    |
      | "../notes/*.md"  |

  Scenario Outline: The query commands do not see a listed outside file
    Given "CLAUDE.md" links to "docs/setup.md"
    When I run "<command>"
    Then the output does not name "CLAUDE.md"

    Examples:
      | command                              |
      | docspecsite list                     |
      | docspecsite backlinks docs/setup.md  |
```

## Warnings in the check

A warning alone is printed and does not fail the check by default ([check](../../behavior/commands/check.md#warnings)).
The warning in this case is the one for `implemented` in a scenario doc's `status`, of the kind `front_matter.ignored_build_status` at level 2 ([DSR-53](../../behavior/docs-format.md#docs-without-a-build-status)).
The cases for levels, `fail_on`, `--fail-on`, `--strict` and the other warning kinds are in [check-warnings.md](../check-warnings.md), except those for the old `decision` field of an ADR, which are in [docs-format.md](../docs-format.md#statuses-of-adrs).

```gherkin
Feature: Warnings in the check
  As a docs author
  I want the check to show warnings without failing
  So that a commit hook passes on them

  Scenario: A warning alone does not fail the check
    Given a scenario doc "docs/scenarios/import.md" with status implemented
    And no doc has a problem
    When I run the check
    Then the output is the warning line for "docs/scenarios/import.md", starting with "warning(level=2): front_matter.ignored_build_status: "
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
  I want a wrong table or a conflict between kinds reported by name
  So that I know which definition to fix

  Scenario: Two kinds of equal priority are in conflict
    Given "[doc_kinds.log]" with match = ["experiments/**"] and index_entry = "none"
    And "[doc_kinds.entry]" with match = ["experiments/*/log/**"] and index_entry = "folder"
    And a doc "docs/experiments/a/log/one.md" that both match
    When I run the check
    Then the check reports one problem on "docspecsite.toml"
    And it names "doc_kinds.log" and "doc_kinds.entry", the option "index_entry", the values "none" and "folder", and the doc "docs/experiments/a/log/one.md"
    And it says to change a match glob or to give one kind a higher priority
    And the docs are still checked, with the value of the kind defined later

  Scenario: A higher priority settles the conflict
    Given "[doc_kinds.log]" with match = ["experiments/**"], index_entry = "none" and priority = 1
    And "[doc_kinds.entry]" with match = ["experiments/*/log/**"] and index_entry = "folder"
    And a doc "docs/experiments/a/log/one.md" that both match
    When I run the check
    Then the check reports no kind conflict
    And the doc needs no entry in its directory's "index.md"

  Scenario: Two kinds that declare different fields are in conflict
    Given two kinds of equal priority that match the same doc and declare the fields "started" and "outcome"
    When I run the check
    Then the check reports one problem that names both kinds and the option "fields"

  Scenario Outline: A wrong value of a declared field
    Given a kind that declares the field "outcome" as text with values ["accepted", "rejected"] and the field "started" as a date
    And a doc of the kind whose front matter has the line <line>
    When I run the check
    Then the check reports a problem on the doc that names "<field>", the value and what the field takes

    Examples:
      | field   | line                  |
      | outcome | "outcome: rejectd"    |
      | outcome | "outcome: 3"          |
      | outcome | "outcome:"            |
      | started | "started: 2026-13-01" |
      | started | "started: next week"  |

  Scenario Outline: A declared field is checked only where it is declared and present
    Given a kind that declares the field "outcome" as text with values ["accepted", "rejected"] and the field "started" as a date
    And <doc>
    When I run the check
    Then the check reports no problem about "outcome" and "started"

    Examples:
      | doc                                                           |
      | a doc of it without "outcome" and without "started"           |
      | a doc of another kind with the field "outcome" set to "rejectd" |

  Scenario: A declared field that is also required
    Given a kind that declares the field "started" as a date and lists it in required_fields
    And a doc of the kind without "started"
    When I run the check
    Then the check reports that the required field "started" is missing
    And a doc of the kind with "started: 2026-12-01" passes

  Scenario Outline: An invalid table is a settings problem
    Given a "docspecsite.toml" with <setting>
    And a doc with a broken link
    When I run the check
    Then the check reports a problem on "docspecsite.toml" that names "<path>"
    And the broken link is not reported
    And the exit code is 1

    Examples:
      | setting                                                | path                                 |
      | "[layers.experiments]" with the key "code_link"        | layers.experiments.code_link         |
      | "[layers.experiments]" with code_links = "off"         | layers.experiments.code_links        |
      | "[layers.experiments]" with related_owners ["nowhere"] | layers.experiments.related_owners[0] |
      | "[doc_kinds.log]" without "match"                      | doc_kinds.log.match                  |
```

## Drafts in an index

These cases pin down which drafts a folder's `index.md` may leave out ([configuration.md](../../behavior/configuration.md#check)).

```gherkin
Feature: Drafts that an index leaves out
  As a docs author
  I want to choose whether an index must list its drafts
  So that an index can hold only the docs that are agreed

  Scenario Outline: The setting decides whether a draft needs an entry
    Given "index_must_list_drafts" is <setting> in the "[check]" table
    And a doc "docs/guides/plan.md" with status <status> that "docs/guides/index.md" does not list
    When I run the check
    Then the check <result>

    Examples:
      | setting | status       | result                                                                  |
      | not set | draft        | reports on "docs/guides/index.md" that the child "plan.md" is not listed |
      | not set | parked-draft | reports on "docs/guides/index.md" that the child "plan.md" is not listed |
      | true    | draft        | reports on "docs/guides/index.md" that the child "plan.md" is not listed |
      | false   | draft        | reports no problem                                                      |
      | false   | parked-draft | reports no problem                                                      |
      | false   | specified    | reports on "docs/guides/index.md" that the child "plan.md" is not listed |

  Scenario Outline: A draft may still be listed
    Given "index_must_list_drafts" is false in the "[check]" table
    And a doc "docs/guides/plan.md" with status draft that "docs/guides/index.md" lists <entry>
    When I run the check
    Then the check reports no problem

    Examples:
      | entry                 |
      | with a description    |
      | without a description |

  Scenario: A folder whose index is a draft still needs its entry
    Given "index_must_list_drafts" is false in the "[check]" table
    And a doc "docs/guides/setup/index.md" with status draft
    And "docs/guides/index.md" does not list the folder "setup/"
    When I run the check
    Then the check reports on "docs/guides/index.md" that the child "setup/" is not listed
```

## See also

- [behavior/commands/check.md](../../behavior/commands/check.md#what-the-check-reports) — the `check` command, its options and its output.
