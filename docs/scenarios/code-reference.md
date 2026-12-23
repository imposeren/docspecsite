---
title: Code reference — scenarios
summary: Exact cases for how the code reference links docs and code and shows docstrings, on the site and in the code check.
layer: scenarios
components: [code-reference]
tags: [rendering, checks]
related:
  - behavior/code-reference.md
  - behavior/commands/check.md
  - behavior/configuration.md
  - architecture/code-reference.md
  - architecture/site/sphinx.md
---

# Code reference — scenarios

These cases cover how a role in a docstring, such as `` :class:`.SiteBuilder` ``, finds the code element it leads to and how it reads, which inherited members a class's entry lists, how names in signatures link, how `code:` links, `Docs:` lines and the lists of docs that describe a module link docs and code, what becomes of a `code:` link in a docstring, and how the Markdown and the sections of a docstring are shown.
The site, with either renderer, and the code check (`check --optional-checks code`) find targets by the same rules, so each case of finding a target holds for both, with the exceptions that [DSR-34](../behavior/code-reference.md#requirements) names.
How roles and docstrings are shown is given as the standard renderer, `sphinx`, shows them.
How the code reference's pages are laid out otherwise is not covered here, and not every rule of [code-reference.md](../behavior/code-reference.md) has a case.

## Finding the target of a role

How a role's target is found, and what becomes of one that is not found, is in [code-reference.md](../behavior/code-reference.md#requirements) (DSR-34).
The examples use a package `example` with the modules `example.build`, defining the class `SiteBuilder` with the method `attempt`, and `example.ui`, which imports `SiteBuilder` from `example.build`.

```gherkin
Feature: Finding the target of a role
  As a docs author
  I want a role in a docstring to find its target as Sphinx finds it
  So that the site and the code check agree with the documentation tool I know

  Scenario: A target without a leading dot is looked up in the docstring's class
    Given a docstring of "example.build.SiteBuilder" holds the role ":meth:`attempt`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.attempt"

  Scenario: A target without a leading dot is looked up among the definitions of the docstring's module
    Given the docstring of the module "example.build" holds the role ":class:`SiteBuilder`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder"
    And the build gives no warning about it

  Scenario: A target with a leading dot is found by the end of its dotted path
    Given a docstring in "example.ui" holds the role ":class:`.SiteBuilder`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder"
    And the build gives no warning about it

  Scenario: A target without a leading dot is not found by the end of its dotted path
    Given a docstring in "example.ui" holds the role ":class:`SiteBuilder`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it

  Scenario: Several elements whose dotted path ends with the target
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And a docstring in "example.ui" holds the role ":class:`.SiteBuilder`"
    When I build the site
    Then the role leads to one of the two classes
    And the build warns that more than one element matches ".SiteBuilder"

  Scenario: Another package's name stays plain text
    Given a docstring in "example.ui" holds the role ":class:`pathlib.Path`"
    When I build the site
    Then the role shows "pathlib.Path" as plain text without a marker
    And the build gives no warning about it

  Scenario: A name built into Python stays plain text
    Given a docstring in "example.ui" holds the role ":exc:`ValueError`"
    When I build the site
    Then the role shows "ValueError" as plain text without a marker
    And the build gives no warning about it

  Scenario: A bare name that is not found shows the marker
    Given no module of the project defines or imports the name "Gone"
    And a docstring in "example.ui" holds the role ":class:`Gone`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it

  Scenario: A private member of the project's own code shows the marker
    Given the class "example.build.SiteBuilder" has the private method "_flush"
    And a docstring in "example.ui" holds the role ":meth:`example.build.SiteBuilder._flush`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it
```

## How a class is constructed

A target `<class>.__init__` leads to the class's `__init__` entry when the code reference shows one, else to the class ([DSR-34](../behavior/code-reference.md#requirements)).
The examples add to `example.build` the class `Report`, which defines no `__init__` and derives from no class of the project, and give `SiteBuilder` an `__init__`.

```gherkin
Feature: How a class is constructed
  As a docs author
  I want a role to a class's __init__ to lead to how the class is constructed
  So that it is never a broken link when the class has no __init__ of its own

  Scenario: A class's own __init__
    Given a docstring in "example.ui" holds the role ":meth:`example.build.SiteBuilder.__init__`"
    When I build the site
    Then the role leads to the "__init__" entry of "example.build.SiteBuilder"

  Scenario: A class without an __init__ entry
    Given a docstring in "example.ui" holds the role ":meth:`example.build.Report.__init__`"
    When I build the site
    Then the role leads to the class "example.build.Report"
    And the build gives no warning about it
```

## Inherited members

A class's entry lists the members the class inherits from base classes in the project's own code, each with a note that it is inherited, which leads to where the member is defined ([DSR-18](../behavior/code-reference.md#requirements)), and a listed inherited member is an element of the inheriting class ([DSR-34](../behavior/code-reference.md#requirements)).
These cases hold with either renderer, in a project that does not set the `inherited_members` setting.
The examples add to `example.build`:

- the class `FastBuilder`, which derives from `SiteBuilder` and defines neither `attempt` nor `__init__`, while `SiteBuilder` defines both;
- the class `QuietBuilder`, which derives from the private class `_Base` of the same module and inherits its method `flush`;
- the class `BuildError`, which derives from Python's `Exception` and defines no method.

```gherkin
Feature: Inherited members
  As a docs author
  I want a class's entry to show the members it inherits from the project's own classes
  So that readers see everything the class offers in one place, and where each member is defined

  Scenario: An inherited member is listed under the inheriting class
    When I build the site
    Then the code page of "example.build" lists "attempt" among the members of "example.build.FastBuilder"
    And that entry carries a note that it is inherited from "example.build.SiteBuilder.attempt"
    And the note leads to "example.build.SiteBuilder.attempt"

  Scenario: The note is plain text when the code reference does not show where the member is defined
    When I build the site
    Then the code page of "example.build" lists "flush" among the members of "example.build.QuietBuilder"
    And that entry carries a note that it is inherited from "example.build._Base.flush" as plain text
    And the build gives no warning about it

  Scenario: A member inherited from another package's class is not listed
    When I build the site
    Then the code page of "example.build" lists no "add_note" among the members of "example.build.BuildError"

  Scenario: A role finds an inherited member at the inheriting class's path
    Given a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I build the site
    Then the role leads to "example.build.FastBuilder.attempt"
    And the build gives no warning about it

  Scenario: An inherited __init__ is an entry of the inheriting class
    Given a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.__init__`"
    When I build the site
    Then the role leads to the "__init__" entry of "example.build.FastBuilder"
    And that entry carries a note that it is inherited from "example.build.SiteBuilder.__init__"

  Scenario: A code link finds an inherited member at the inheriting class's path
    Given the latest version of the doc "architecture/build.md" holds the link "[attempt](code:example.build.FastBuilder.attempt)"
    When I build the site
    Then the link "attempt" leads to "example.build.FastBuilder.attempt" on the code reference, without a marker
```

## The inherited_members setting

The `inherited_members` setting in the `[code_reference]` section is `"project"`, which is also its default, or `"none"`, with which no inherited member is listed and none is an element of the inheriting class.
How the setting works is in [configuration.md](../behavior/configuration.md#code-reference).
The cases hold with either renderer.
The examples use `FastBuilder` as above: it inherits `attempt` from `SiteBuilder`.

```gherkin
Feature: The inherited_members setting
  As a docs author
  I want to choose whether a class's entry lists the members it inherits
  So that a project whose classes repeat many inherited members can keep its code reference short

  Scenario: The setting lists inherited members of the project's own classes
    Given a project whose "[code_reference]" section sets "inherited_members" to "project"
    When I build the site
    Then the code page of "example.build" lists "attempt" among the members of "example.build.FastBuilder"

  Scenario: The setting turns inherited members off
    Given a project whose "[code_reference]" section sets "inherited_members" to "none"
    And a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I build the site
    Then the code page of "example.build" lists no "attempt" among the members of "example.build.FastBuilder"
    And the role shows the marker that the element no longer exists
```

## How a role reads

How a role reads, also when its target is not found, is in [code-reference.md](../behavior/code-reference.md#requirements) (DSR-34).
The examples add the function `run` to `example.build`; no module of the project defines `Gone` or `gone`.

```gherkin
Feature: How a role reads
  As a docs author
  I want a role to read as Sphinx shows it
  So that the code reference reads like the docstrings I write

  Scenario Outline: A role that is found
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site
    Then the role reads "<text>"
    And it leads to "<element>"

    Examples:
      | role                                             | text                      | element                           |
      | :class:`example.build.SiteBuilder`               | example.build.SiteBuilder | example.build.SiteBuilder         |
      | :meth:`.attempt`                                 | attempt()                 | example.build.SiteBuilder.attempt |
      | :func:`example.build.run`                        | example.build.run()       | example.build.run                 |
      | :class:`~example.build.SiteBuilder`              | SiteBuilder               | example.build.SiteBuilder         |
      | :meth:`~example.build.SiteBuilder.attempt`       | attempt()                 | example.build.SiteBuilder.attempt |
      | :class:`the builder <example.build.SiteBuilder>` | the builder               | example.build.SiteBuilder         |

  Scenario Outline: A role that is not found
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site
    Then the role reads "<text>" with the marker that the element no longer exists

    Examples:
      | role                                              | text                 |
      | :class:`example.build.Gone`                       | example.build.Gone   |
      | :class:`~example.build.Gone`                      | Gone                 |
      | :meth:`.gone`                                     | gone()               |
      | :func:`example.build.gone`                        | example.build.gone() |
      | :class:`the old builder <example.build.Gone>`     | the old builder      |

  Scenario: Another package's name reads the same way, as plain text
    Given a docstring in "example.ui" holds the role ":meth:`~pathlib.Path.exists`"
    When I build the site
    Then the role reads "exists()" as plain text without a marker
```

## Names in signatures

A name in a signature or a type annotation links to its element when the code reference shows it, and is plain text otherwise, without a marker or a warning ([DSR-34](../behavior/code-reference.md#requirements)).
The examples add to `example.build` the class `Report` and the private class `_Options`.

```gherkin
Feature: Names in signatures
  As a docs author
  I want the names in a signature to link where the code reference shows them
  So that a type the reference does not show never fails a strict build

  Scenario: A class of the project's own code in a signature links to it
    Given the method "example.build.SiteBuilder.attempt" is annotated to return "Report"
    When I build the site
    Then "Report" in its signature leads to "example.build.Report"

  Scenario: A private class in a signature stays plain text
    Given the function "example.build.run" has a parameter annotated "_Options"
    When I build the site
    Then "_Options" in its signature is plain text without a marker
    And the build gives no warning about it
```

## Code links in docs

What a `code:` link in a doc leads to and shows is in [code-reference.md](../behavior/code-reference.md#requirements) (DSR-13).

```gherkin
Feature: Code links in docs
  As a docs author
  I want a code link in a doc to lead to the code it names, and to show when that code is gone
  So that readers reach the code a doc describes and I see links that no longer lead anywhere

  Scenario: A code link to an element of the code reference
    Given the latest version of the doc "architecture/build.md" holds the link "[the builder](code:example.build.SiteBuilder)"
    When I build the site
    Then the link "the builder" leads to "example.build.SiteBuilder" on the code reference, without a marker

  Scenario: A code link in an old version leads to the latest code
    Given an older version of the doc "architecture/build.md" holds the link "[the builder](code:example.build.SiteBuilder)"
    When I build the site
    Then in that version the link leads to "example.build.SiteBuilder" on the code reference
    And it carries a marker that says the code is the current one and may differ from that version

  Scenario: A code link to an element that does not exist
    Given the latest version of the doc "architecture/build.md" holds the link "[gone](code:example.build.Gone)"
    When I build the site
    Then the link shows "gone" with the marker that the element no longer exists
    And the build warns about it

  Scenario: An old version's code link to an element that no longer exists gives no warning
    Given an older version of the doc "architecture/build.md" holds the link "[gone](code:example.build.Gone)"
    And the latest version does not hold it
    When I build the site
    Then in that version the link shows "gone" with the marker that the element no longer exists
    And the build gives no warning about it
```

## Code links in docstrings

What becomes of a `code:` link in a docstring is in [code-reference.md](../behavior/code-reference.md#requirements) (DSR-34) and [check.md](../behavior/commands/check.md#what-the-check-reports).
The cases on the site hold with either renderer.

```gherkin
Feature: Code links in docstrings
  As a docs author
  I want a code link in a docstring reported, and shown as I wrote it
  So that I see where a docstring needs a role, and the site never shows it as a link that the docstring's own format does not have

  Scenario Outline: A code link in a docstring is shown as written
    Given a docstring in "example.ui" holds the link "<link>"
    When I build the site
    Then the code page of "example.ui" shows the text "<link>", with no link and no marker
    And the build gives no warning about it

    Examples:
      | link                                          |
      | [the builder](code:example.build.SiteBuilder) |
      | [gone](code:example.build.Gone)               |
      | [see](code:)                                  |

  Scenario Outline: A code link in a docstring is a problem in the code check
    Given line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the link "<link>"
    When I run the check with the code check
    Then the check reports a problem on "src/example/ui.py:12" saying that docstrings refer to code with roles, not with code: links
    And its hint says to refer to code with a role, and gives an example

    Examples:
      | link                                          |
      | [the builder](code:example.build.SiteBuilder) |
      | [gone](code:example.build.Gone)               |
      | [see](code:)                                  |

  Scenario: The check without the code check does not look at docstrings
    Given a docstring in "example.ui" holds the link "[the builder](code:example.build.SiteBuilder)"
    When I run the check
    Then no problem is reported for the link
```

## Docstrings as Markdown

How a docstring is written and shown is in [Docstrings](../behavior/code-reference.md#docstrings).
The examples use the function `run` of `example.build`.

````gherkin
Feature: Docstrings as Markdown
  As a docs author
  I want a docstring shown as the Markdown I write in the docs
  So that I write docs and docstrings one way, and know which sections the code reference reads

  Scenario: Markdown in a docstring is shown as on a doc page
    Given the docstring of the function "example.build.run" is:
      """
      Build the site into `out`.

      The steps, as in [the guide](https://example.org/guide):
      - read the docs
      - write the pages

      ```python
      run(Path("site"))
      ```
      """
    When I build the site
    Then the entry of "example.build.run" shows "out" as code, without the backticks
    And "the guide" is a link to "https://example.org/guide"
    And "read the docs" and "write the pages" are the two items of a list
    And "run(Path("site"))" is shown as a code block, without the lines of backticks
    And the build gives no warning about the docstring

  Scenario: Args and Returns sections are shown as lists for the signature's parameters and result
    Given the function "example.build.run" has the signature "run(out: Path, force: bool = False) -> int"
    And its docstring is:
      """
      Build the site.

      Args:
          out: Where the site is written, such as `site/`.
          force: Build every page again.

      Returns:
          The number of pages written.
      """
    When I build the site
    Then the entry of "example.build.run" shows the signature "run(out: Path, force: bool = False) -> int"
    And its list of parameters shows "out" with "Where the site is written, such as site/." and "force" with "Build every page again."
    And "site/" in the description of "out" is shown as code
    And its result is described as "The number of pages written."
    And it shows neither "Args:" nor "Returns:" as written

  Scenario Outline: A section that is not supported is a definition-list item
    Given the docstring of the function "example.build.run" is:
      """
      Build the site.

      <section>:
          Slow on a repo with a `long` history.
      """
    When I build the site
    Then the entry of "example.build.run" shows a definition list with one item
    And the item's term is "<section>"
    And the item's body is "Slow on a repo with a long history.", with "long" as code
    And the entry shows no note box

    Examples:
      | section  |
      | Note     |
      | Example  |
      | See Also |
      | Warning  |
````

## Docs lines and the docs that describe a module

A `Docs:` line in a docstring links the code page to the doc it names, at its heading when it has an anchor, and one that names a doc or a heading that does not exist is shown as the doc's path in plain text, without a marker or a build warning ([DSR-13](../behavior/code-reference.md#requirements)).
A module's page lists, among the docs that describe it, each doc whose `code:` field names the module or one of its elements ([DSR-19](../behavior/code-reference.md#requirements)).

```gherkin
Feature: Docs lines and the docs that describe a module
  As a reader
  I want a code page to link to the docs that describe its code
  So that I can move from the code to the spec it implements

  Scenario: A Docs line with an anchor
    Given the docstring of "example.build.SiteBuilder" holds the line "Docs: architecture/build.md#steps"
    When I open the code page of "example.build" on the site
    Then "example.build.SiteBuilder" links to the heading "steps" of the doc "architecture/build.md"

  Scenario: A Docs line without an anchor
    Given the docstring of "example.build" holds the line "Docs: architecture/build.md"
    When I open the code page of "example.build" on the site
    Then the module links to the doc "architecture/build.md"

  Scenario Outline: A Docs line that does not lead to a doc is plain text
    Given the doc "architecture/build.md" has the heading "Steps" and no heading "Stages"
    And the docstring of "example.build.SiteBuilder" holds the line "Docs: <target>"
    When I open the code page of "example.build" on the site
    Then "example.build.SiteBuilder" shows "<path>" as plain text, without a link or a marker
    And the build gives no warning about it

    Examples:
      | target                       | path                  |
      | architecture/gone.md         | architecture/gone.md  |
      | architecture/build.md#stages | architecture/build.md |

  Scenario: A doc that names an element of the module
    Given the doc "architecture/build.md" has "code: [example.build.SiteBuilder]" in its front matter
    When I open the code page of "example.build" on the site
    Then it lists "architecture/build.md" among the docs that describe it

  Scenario: A doc that names the module
    Given the doc "behavior/build.md" has "code: [example.build]" in its front matter
    When I open the code page of "example.build" on the site
    Then it lists "behavior/build.md" among the docs that describe it
```

## The code check finds targets as the site does

The code check finds the target of a role by the rules of the site ([DSR-34](../behavior/code-reference.md#requirements)).
What it reports on the code file for a role or a `Docs:` line whose target is not found, and for a role with several matches, is in [check.md](../behavior/commands/check.md#what-the-check-reports).

```gherkin
Feature: The code check finds targets as the site does
  As a docs author
  I want the code check to find the target of a role as the site does
  So that the check tells me about roles that would show a marker on the site

  Scenario: A target not found by the site is a problem in the code check
    Given line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the role ":class:`SiteBuilder`"
    When I run the check with the code check
    Then the output for the file is one problem line for "src/example/ui.py:12"
    And the problem says that the role ":class:`SiteBuilder`" names an unknown code element

  Scenario: Several matching elements are a warning in the code check
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the role ":class:`.SiteBuilder`"
    When I run the check with the code check
    Then it gives a "code.ambiguous_role" warning for "src/example/ui.py:12"
    And the warning names ".SiteBuilder" and lists "example.build.SiteBuilder" and "example.widgets.SiteBuilder"

  Scenario Outline: A Docs line that does not lead to a doc is a problem in the code check
    Given the doc "architecture/build.md" has the heading "Steps" and no heading "Stages"
    And line 7 of "src/example/build.py", inside the docstring of "example.build.SiteBuilder", holds the line "Docs: <target>"
    When I run the check with the code check
    Then the output for the file is one problem line for "src/example/build.py:7"
    And the problem says that <what is missing>

    Examples:
      | target                       | what is missing                                              |
      | architecture/gone.md         | the doc "architecture/gone.md" does not exist                |
      | architecture/build.md#stages | "docs/architecture/build.md" has no heading for "#stages"    |
```

## See also

- [behavior/code-reference.md](../behavior/code-reference.md#requirements) — the rules these cases pin down.
- [behavior/configuration.md](../behavior/configuration.md#code-reference) — the `inherited_members` setting and its problems.
- [architecture/code-reference.md](../architecture/code-reference.md) — the lookup that the code check and the `internal` renderer share.
