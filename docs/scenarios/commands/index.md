---
title: Commands
summary: Exact cases for the docspecsite commands — what they share, such as input they cannot use, with the cases of single commands in docs of their own.
layer: scenarios
components: [checks, site, code-reference, queries]
tags: [cli]
related:
  - behavior/commands/index.md
  - scenarios/commands/check.md
  - scenarios/commands/build.md
  - scenarios/commands/list.md
  - scenarios/commands/backlinks.md
---

# Commands

These scenarios pin down what the [commands](../../behavior/commands/index.md) share: that they work only on a repo's top level that has docs, how the check and the build treat input they cannot use, such as a file name that is not UTF-8, how they treat code that cannot be loaded, and how `list` and `backlinks` treat output into a pipe that closes early.
The cases of the check, the build, `list` and `backlinks` are in the docs below.
The rest of the commands are pinned down by [behavior/commands/](../../behavior/commands/index.md) and the tests.

## The repo a command works on

docspecsite works only on a repo's top level: a subdirectory of a git repository stops every command, whatever the `backend` setting, and so does a path that is not a directory.
A repo without `docs/` stops the commands that read the docs from disk (the build has [cases of its own](#building-a-repo-without-docs)) ([behavior/commands/](../../behavior/commands/index.md#running-a-command)).

```gherkin
Feature: The repo a command works on
  As a docs author
  I want docspecsite to stop when it is not run on my repository's top level
  So that I do not take the result for that of my project

  Scenario Outline: A subdirectory of a git repository, with backend <backend>
    Given a project in a subdirectory of a git repository
    And its docspecsite.toml sets backend to "<backend>"
    When I run any docspecsite command there
    Then it stops with an error that names the subdirectory and the top level of the repository
    And the exit code is 1

    Examples:
      | backend |
      | auto    |
      | git     |
      | none    |

  Scenario Outline: --repo names <case>
    When I run any docspecsite command with --repo "<path>"
    Then it stops with a command-line error that says "<path>" is not a directory
    And the exit code is 2

    Examples:
      | case                | path                 |
      | a path with nothing | ../example-prject    |
      | a file              | ../example/README.md |

  Scenario: --repo with an empty value
    Given the current directory is the top level of a repo with docs
    When I run any docspecsite command with --repo ""
    Then it stops with a command-line error that says the path is empty
    And the exit code is 2

  Scenario Outline: A repo without docs/, with <command>
    Given a git repository "/work/example" without a "docs/" directory
    When I run "docspecsite <command>" there
    Then it stops with the line "docspecsite: no docs/ in /work/example" on stderr
    And the exit code is 1

    Examples:
      | command            |
      | check              |
      | list               |
      | backlinks index.md |
```

### Building a repo without docs

A build of the docs stops when the built revision has no `docs/` ([build.md](../../behavior/commands/build.md#what-the-build-does), the `--parts` option).

```gherkin
Feature: Building a repo without docs
  As a docs author
  I want the build to stop when it finds no docs
  So that I do not publish an empty site

  Background:
    Given a git repository "/work/example" whose checked-out commit has code but no "docs/"

  Scenario: No docs in the built revision
    When I build the site
    Then the build stops with the line "docspecsite build: no docs/ in /work/example at HEAD" on stderr
    And the exit code is 1
    And nothing is written to the output directory

  Scenario: Docs only in the working tree
    Given the doc "docs/index.md", not committed yet
    When I build the site with --include-worktree
    Then the site has a page for "index.md"

  Scenario: Docs only in the revision that --ref names
    Given the branch "with-docs", which has the doc "docs/index.md"
    When I build the site with --ref with-docs
    Then the site has a page for "index.md"

  Scenario: A code-only build
    Given "code_dirs" is set to "src"
    When I build the site with --parts code
    Then the site has the code reference
```

## Input that cannot be used

Input that docspecsite cannot use gives one problem or warning naming the file and the reason, is left out, and the rest goes on ([behavior/commands/](../../behavior/commands/index.md#input-that-cannot-be-used)).

```gherkin
Feature: Input that cannot be used
  As a docs author
  I want input that docspecsite cannot use reported and left out
  So that one odd file never ends a command with an error trace or keeps the rest from being checked or built

  Background:
    Given a project with "code_dirs" set to "src" and the package "src/pkg"

  Scenario Outline: <case>
    Given <input>
    When I <action>
    Then <result>
    And no error trace is shown

    Examples:
      | case                                | input                                                                                    | action                            | result                                                                                                                                 |
      | An empty code: target, in the check | the link "[see](code:)" on line 3 of the doc "docs/guides/setup.md"                      | run the check                     | the output includes a problem on "docs/guides/setup.md:3" that says the code: link has no target                                       |
      | An empty code: target, in the build | the link "[see](code:)" in the committed doc "docs/guides/setup.md"                      | build the site                    | the build warns about the link, and the page of "guides/setup.md" shows "see" as text, with no link and no marker                      |
      | A file name, in the check           | a file "docs/guides/caf\xe9.png", whose name has the byte "e9" in place of "é"           | run the check                     | the output includes a problem on "docs/guides/caf\xe9.png" that says its name is not valid UTF-8                                       |
      | A file name, in the build           | a committed file "docs/guides/caf\xe9.png", whose name has the byte "e9" in place of "é" | build the site                    | the build warns that the name of "docs/guides/caf\xe9.png" is not valid UTF-8 and the file is left out, and the site has no copy of it |
      | A doc name, in the build            | a committed doc "docs/guides/caf\xe9.md", whose name has the byte "e9" in place of "é"   | build the site                    | the build warns that the name of "docs/guides/caf\xe9.md" is not valid UTF-8 and the doc is left out, and the doc has no pages         |
      | A doc name, in the listing          | a doc "docs/guides/caf\xe9.md", whose name has the byte "e9" in place of "é"             | list the docs                     | the listing has a line for `guides/caf\xe9.md`                                                                                         |
      | A commit subject                    | a commit to "docs/guides/setup.md" whose subject is "caf" followed by the byte "e9"      | build the site                    | the version picker of "guides/setup.md" shows that commit's subject as "caf�", with no warning                                         |
```

## Code that cannot be loaded

Which code cannot be loaded, and what the message says, is in [behavior/commands/](../../behavior/commands/index.md#code-that-cannot-be-loaded).

```gherkin
Feature: Code that cannot be loaded
  As a docs author
  I want to be told which directory keeps my code from being loaded
  So that I can fix it

  Background:
    Given a project with "code_dirs" set to "src" and the package "src/pkg"

  Scenario Outline: <case>
    Given <input>
    When I <action>
    Then one <message> says that the code cannot be loaded, since <reason>
    And "pkg" is neither checked nor shown in the code reference
    And no error trace is shown

    Examples:
      | case                           | input                                                      | action                            | message | reason                                                                  |
      | A package name, in the check   | the package directory "src/a.b"                            | run the check with the code check | problem | the name of "src/a.b" is not a valid Python package name                |
      | A package name, in the build   | the package directory "src/a.b"                            | build the site                    | warning | the name of "src/a.b" is not a valid Python package name                |
      | A code directory, in the check | "lib", a symlink to a directory, is in "code_dirs" as well | run the check with the code check | problem | "lib" leads through a symlink; "code_dirs" must name the real directory |
      | A code directory, in the build | "lib", a symlink to a directory, is in "code_dirs" as well | build the site                    | warning | "lib" leads through a symlink; "code_dirs" must name the real directory |
```

## Output into a pipe that closes early

When the program that reads the output of `list` or `backlinks` stops reading early, the command stops writing and keeps its exit code ([behavior/commands/](../../behavior/commands/index.md#output-into-a-pipe-that-closes-early)).

```gherkin
Feature: Output into a pipe that closes early
  As a docs author
  I want to read only the first lines of a listing
  So that cutting the output short gives no error

  Background:
    Given a project with more docs than fit in the pipe's buffer

  Scenario: list into a pipe that reads one line
    When I run "docspecsite list | head -1"
    Then I see the first line of the listing
    And no error trace
    And list exits with exit code 0

  Scenario: backlinks into a pipe that reads one line
    Given more docs link to "docs/guides/setup.md" than their lines fit in the pipe's buffer
    When I run "docspecsite backlinks docs/guides/setup.md | head -1"
    Then I see the first linking doc
    And no error trace
    And backlinks exits with exit code 0
```

## Docs in this folder

- [The check command — scenarios](check.md) — Exact cases for what `docspecsite check` reports and how the project's settings change the result.
- [The build command — scenarios](build.md) — Exact cases for what `docspecsite build` shows and warns about.
- [The list command — scenarios](list.md) — Exact cases for the filter values that `docspecsite list` accepts.
- [The backlinks command — scenarios](backlinks.md) — Exact cases for which links `backlinks` lists and how it treats its input.

## See also

- [behavior/commands/](../../behavior/commands/index.md) — what the commands share.
