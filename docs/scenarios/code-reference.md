---
title: Code reference — scenarios
summary: Exact cases for how a Sphinx role in a docstring finds its target — from the docstring's class and module, by the end of a dotted path, with the kinds after "or else", for modules, a class's `__init__` and inherited members, with several matches, another package's name and a target that is not found — and how it reads; the inherited members a class's entry lists and the `inherited-members` setting with its messages; names in signatures, `code:` links in docs and in docstrings, docstrings as Markdown with their Google-style sections, `Docs:` lines and the lists of docs that describe a module; on the site and in the code check alike.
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
The site, with either renderer, and the code check (`check --optional-checks code`) find targets by the same rules, so each case of finding a target holds for both, except which of several matching elements a role leads to.
How a role reads differs between the renderers, and its cases name the renderer.
How the code reference's pages are laid out otherwise is not covered here, and three rules of [code-reference.md](../behavior/code-reference.md) have no cases:

- that other roles are shown as written;
- the `py:` form of a role;
- the supported sections of a docstring other than `Args:` and `Returns:`.

## Finding the target of a role

A role's target is looked up from the docstring's place, and a target with a leading `.` falls back to any element whose dotted path ends with it.
A target that is not found is another package's name or a name built into Python, shown as plain text, or gets the marker that the element no longer exists ([DSR-34](../behavior/code-reference.md#requirements)).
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

  Scenario: A target with a leading dot is looked up in the docstring's class before its module
    Given the module "example.build" also defines the function "attempt"
    And a docstring of "example.build.SiteBuilder" holds the role ":obj:`.attempt`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.attempt"
    And the build gives no warning about it

  Scenario: A target with a leading dot is looked up in the docstring's module before the end of dotted paths
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And the docstring of the module "example.build" holds the role ":class:`.SiteBuilder`"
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

  Scenario: The end of a dotted path counts only for the kind the role names
    Given a docstring in "example.ui" holds the role ":func:`.SiteBuilder`"
    When I build the site
    Then the role shows the marker that the element no longer exists

  Scenario: Several elements whose dotted path ends with the target
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And a docstring in "example.ui" holds the role ":class:`.SiteBuilder`"
    When I build the site
    Then the role leads to one of the two classes
    And the build warns that more than one element matches ".SiteBuilder"

  Scenario: A longer target picks one of several elements
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And a docstring in "example.ui" holds the role ":class:`.build.SiteBuilder`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder"
    And the build gives no warning about it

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

## The kinds after "or else"

When no step finds an element of a kind the role names, a target with a leading `.` is looked up again with each kind after "or else" in the role's row, one after the other; without a leading `.`, the kind does not matter at any step ([DSR-34](../behavior/code-reference.md#requirements)).
The examples add to `example.build` the property `size` of `SiteBuilder`, and the module data `BuildResult` and `Theme`.

```gherkin
Feature: The kinds after "or else"
  As a docs author
  I want a role to find an element of a related kind when none of its own kind matches
  So that a role to a property or a type alias written as data leads to it, as in Sphinx

  Scenario: A method role finds a property after no method matches
    Given a docstring in "example.ui" holds the role ":meth:`.size`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.size"
    And the build gives no warning about it

  Scenario: An attribute role finds a method after no attribute or property matches
    Given a docstring in "example.ui" holds the role ":attr:`.attempt`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.attempt"
    And the build gives no warning about it

  Scenario: A class role finds module data after no class, exception or type alias matches
    Given a docstring in "example.ui" holds the role ":class:`.BuildResult`"
    When I build the site
    Then the role leads to "example.build.BuildResult"
    And the build gives no warning about it

  Scenario: A class role tries module data before attributes
    Given a docstring in "example.ui" holds the role ":class:`.Theme`"
    And the class "example.widgets.Panel" has the attribute "Theme"
    When I build the site
    Then the role leads to "example.build.Theme"
    And the build gives no warning about it

  Scenario: The role's own kind wins over a kind after "or else"
    Given the class "example.widgets.Gauge" has the method "size"
    And a docstring in "example.ui" holds the role ":meth:`.size`"
    When I build the site
    Then the role leads to "example.widgets.Gauge.size"
    And the build gives no warning about it

  Scenario: Without a leading dot the kind does not matter
    Given a docstring of "example.build.SiteBuilder" holds the role ":attr:`attempt`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.attempt"
    And the build gives no warning about it
```

## Finding a module

A `:mod:` target without a leading `.` is found only as a module's full dotted path; one with a leading `.` is also found by the end of a module's dotted path ([DSR-34](../behavior/code-reference.md#requirements)).

```gherkin
Feature: Finding a module
  As a docs author
  I want a module role to find a module as Sphinx finds it
  So that a short module name leads to the module only when I mark it as one

  Scenario: A module's full dotted path
    Given a docstring in "example.ui" holds the role ":mod:`example.build`"
    When I build the site
    Then the role leads to the module "example.build"

  Scenario: A module's last part without a leading dot is not found
    Given a docstring in "example.ui" holds the role ":mod:`build`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it

  Scenario: A module's last part with a leading dot is found by the end of its dotted path
    Given a docstring in "example.ui" holds the role ":mod:`.build`"
    When I build the site
    Then the role leads to the module "example.build"
    And the build gives no warning about it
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
These cases hold with either renderer, in a project that does not set the `inherited-members` setting.
The examples add to `example.build`:

- the class `FastBuilder`, which derives from `SiteBuilder` and defines neither `attempt` nor `__init__`, while `SiteBuilder` defines both;
- the class `QuietBuilder`, which derives from the private class `_Base` of the same module and inherits its methods `flush` and `__init__`;
- the class `BuildError`, which derives from Python's `Exception` and defines no method;
- the class `TurboBuilder`, which derives from `FastBuilder` and defines no `attempt`;
- the class `PluginBuilder`, which derives from the class `Plugin` of another package, which in turn derives from `SiteBuilder`.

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

  Scenario: A member inherited over two levels names the class that defines it
    When I build the site
    Then the code page of "example.build" lists "attempt" among the members of "example.build.TurboBuilder"
    And that entry carries a note that it is inherited from "example.build.SiteBuilder.attempt"

  Scenario: A member of a project class behind another package's class is not listed
    When I build the site
    Then the code page of "example.build" lists no "attempt" among the members of "example.build.PluginBuilder"

  Scenario: A role finds an inherited member at the inheriting class's path
    Given a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I build the site
    Then the role leads to "example.build.FastBuilder.attempt"
    And the build gives no warning about it

  Scenario: The end of a dotted path matches an inherited member too
    Given a docstring in "example.ui" holds the role ":meth:`.attempt`"
    When I build the site
    Then the role leads to "example.build.FastBuilder.attempt" or "example.build.SiteBuilder.attempt"
    And the build warns that more than one element matches ".attempt"

  Scenario: An inherited __init__ is an entry of the inheriting class
    Given a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.__init__`"
    When I build the site
    Then the role leads to the "__init__" entry of "example.build.FastBuilder"
    And that entry carries a note that it is inherited from "example.build.SiteBuilder.__init__"

  Scenario: An __init__ inherited from a private class is an entry with a plain-text note
    Given a docstring in "example.ui" holds the role ":meth:`example.build.QuietBuilder.__init__`"
    When I build the site
    Then the role leads to the "__init__" entry of "example.build.QuietBuilder"
    And that entry carries a note that it is inherited from "example.build._Base.__init__" as plain text

  Scenario: A code link finds an inherited member at the inheriting class's path
    Given the latest version of the doc "architecture/build.md" holds the link "[attempt](code:example.build.FastBuilder.attempt)"
    When I build the site
    Then the link "attempt" leads to "example.build.FastBuilder.attempt" on the code reference, without a marker

  Scenario: The check finds an inherited member for a code link
    Given the doc "architecture/build.md" holds the link "[attempt](code:example.build.FastBuilder.attempt)"
    When I run the check
    Then no problem is reported for the link

  Scenario: A member inherited from another package's class is not found at the inheriting class's path
    Given a docstring in "example.ui" holds the role ":meth:`example.build.BuildError.add_note`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it
```

## The inherited-members setting

The `inherited-members` setting in the `[code-reference]` section is `"project"`, which is also its default, or `"none"`, with which no inherited member is listed and none is an element of the inheriting class.
A wrong value, an unknown key and a section that is not a table give the messages of [configuration.md](../behavior/configuration.md#code-reference).
The cases of the two values hold with either renderer.
The examples use `FastBuilder` as above: it inherits `attempt` and `__init__` from `SiteBuilder`.

```gherkin
Feature: The inherited-members setting
  As a docs author
  I want to choose whether a class's entry lists the members it inherits
  So that a project whose classes repeat many inherited members can keep its code reference short

  Scenario: The setting lists inherited members of the project's own classes
    Given a project whose "[code-reference]" section sets "inherited-members" to "project"
    When I build the site
    Then the code page of "example.build" lists "attempt" among the members of "example.build.FastBuilder"

  Scenario: The setting turns inherited members off
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    When I build the site
    Then the code page of "example.build" lists no "attempt" among the members of "example.build.FastBuilder"

  Scenario: Without inherited members, a role does not find one at the inheriting class's path
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I build the site
    Then the role shows the marker that the element no longer exists
    And the build warns about it

  Scenario: Without inherited members, the end of a dotted path finds the member only where it is defined
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And a docstring in "example.ui" holds the role ":meth:`.attempt`"
    When I build the site
    Then the role leads to "example.build.SiteBuilder.attempt"
    And the build gives no warning about it

  Scenario: Without inherited members, an inherited __init__ leads to the inheriting class
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.__init__`"
    When I build the site
    Then the role leads to the class "example.build.FastBuilder"
    And the build gives no warning about it

  Scenario: Without inherited members, a code link does not find one at the inheriting class's path
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And the latest version of the doc "architecture/build.md" holds the link "[attempt](code:example.build.FastBuilder.attempt)"
    When I build the site
    Then the link shows "attempt" with the marker that the element no longer exists
    And the build warns about it

  Scenario: Without inherited members, the check reports a code link to one at the inheriting class's path
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And the doc "architecture/build.md" holds the link "[attempt](code:example.build.FastBuilder.attempt)"
    When I run the check
    Then it reports a problem on the link in "architecture/build.md"

  Scenario: An unknown value of the setting stops the build
    Given a project whose "[code-reference]" section sets "inherited-members" to "all"
    When I build the site
    Then the build stops with an error that names "code-reference.inherited-members" and its allowed values "none" and "project"
    And the exit code is 1

  Scenario: The check reports an unknown value of the setting
    Given a project whose "[code-reference]" section sets "inherited-members" to "all"
    When I run the check
    Then it reports a problem on "docspecsite.toml" that names "code-reference.inherited-members" and its allowed values "none" and "project"

  Scenario: An unknown key in the code-reference section
    Given a project whose "[code-reference]" section has the key "private-members"
    When I run the check
    Then it reports on "docspecsite.toml" that the setting "code-reference.private-members" is unknown

  Scenario: The build warns about an unknown key in the code-reference section and goes on
    Given a project whose "[code-reference]" section has the key "private-members"
    When I build the site
    Then the build warns that the setting "code-reference.private-members" is unknown
    And the site is built

  Scenario: A code-reference setting that is not a section
    Given a project whose "docspecsite.toml" sets "code-reference" to "project"
    When I run the check
    Then it reports on "docspecsite.toml" that "code-reference" must be a table

  Scenario: The build stops on a code-reference setting that is not a section
    Given a project whose "docspecsite.toml" sets "code-reference" to "project"
    When I build the site
    Then the build stops with an error that says "code-reference" must be a table
    And the exit code is 1
```

## How a role reads

With the `sphinx` renderer, a role reads as its target is written, without a leading `.`, and a `:func:` or `:meth:` role adds `()` after the name.
The `internal` renderer shows the found element's full dotted path instead.
With either renderer, `~` shows only the last part and `Text <target>` sets the text ([DSR-34](../behavior/code-reference.md#requirements)).
A role whose target is not found reads as Sphinx shows a role it cannot resolve: the given text when there is one, else the last part when `~` comes before the target, else the target as written.
With the `sphinx` renderer, unless the text is given, the leading `.` is dropped and a `:func:` or `:meth:` role gets `()` there too.
The examples add the function `run` to `example.build`; no module of the project defines `Gone` or `gone`.

```gherkin
Feature: How a role reads
  As a docs author
  I want a role to read as Sphinx shows it
  So that the code reference reads like the docstrings I write

  Scenario Outline: A role on the sphinx renderer
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site with --renderer sphinx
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

  Scenario Outline: A role on the internal renderer
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site with --renderer internal
    Then the role reads "<text>"
    And it leads to "<element>"

    Examples:
      | role                                             | text                              | element                           |
      | :meth:`.attempt`                                 | example.build.SiteBuilder.attempt | example.build.SiteBuilder.attempt |
      | :meth:`~example.build.SiteBuilder.attempt`       | attempt                           | example.build.SiteBuilder.attempt |
      | :class:`the builder <example.build.SiteBuilder>` | the builder                       | example.build.SiteBuilder         |

  Scenario Outline: A role that is not found on the sphinx renderer
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site with --renderer sphinx
    Then the role reads "<text>" with the marker that the element no longer exists

    Examples:
      | role                                              | text                 |
      | :class:`example.build.Gone`                       | example.build.Gone   |
      | :class:`~example.build.Gone`                      | Gone                 |
      | :meth:`.gone`                                     | gone()               |
      | :func:`example.build.gone`                        | example.build.gone() |
      | :class:`the old builder <example.build.Gone>`     | the old builder      |

  Scenario Outline: A role that is not found on the internal renderer
    Given a docstring of "example.build.SiteBuilder" holds the role "<role>"
    When I build the site with --renderer internal
    Then the role reads "<text>" with the marker that the element no longer exists

    Examples:
      | role                                              | text               |
      | :class:`example.build.Gone`                       | example.build.Gone |
      | :class:`~example.build.Gone`                      | Gone               |
      | :meth:`.gone`                                     | .gone              |
      | :func:`example.build.gone`                        | example.build.gone |
      | :class:`the old builder <example.build.Gone>`     | the old builder    |

  Scenario Outline: Another package's name reads the same way, as plain text
    Given a docstring in "example.ui" holds the role ":meth:`~pathlib.Path.exists`"
    When I build the site with --renderer <renderer>
    Then the role reads "<text>" as plain text without a marker

    Examples:
      | renderer | text     |
      | sphinx   | exists() |
      | internal | exists   |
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

  Scenario: Another package's name in a signature stays plain text
    Given the function "example.build.run" has a parameter annotated "pathlib.Path"
    When I build the site
    Then "pathlib.Path" in its signature is plain text without a marker
    And the build gives no warning about it
```

## Code links in docs

A `code:` link in a doc leads to its element on the code reference, with a marker in an old version that says it shows the current code.
A `code:` link to an element the code reference does not show, another package's name included, gets the marker that the element no longer exists, and the build warns about it for the latest version of the doc ([DSR-13](../behavior/code-reference.md#requirements)).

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

  Scenario: A code link to another package's name
    Given the latest version of the doc "architecture/build.md" holds the link "[paths](code:pathlib.Path)"
    When I build the site
    Then the link shows "paths" with the marker that the element no longer exists
    And the build warns about it

  Scenario: An old version's code link to an element that no longer exists gives no warning
    Given an older version of the doc "architecture/build.md" holds the link "[gone](code:example.build.Gone)"
    And the latest version does not hold it
    When I build the site
    Then in that version the link shows "gone" with the marker that the element no longer exists
    And the build gives no warning about it
```

## Code links in docstrings

Docstrings refer to code with roles only: a `code:` link in a docstring is shown as written, with no link, no marker and no build warning, whatever its target ([DSR-34](../behavior/code-reference.md#requirements)), and the code check reports it, with a hint that gives a role to write ([check.md](../behavior/commands/check.md#what-the-check-reports)).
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
    And its hint is <hint>

    Examples:
      | link                                          | hint                                                                  |
      | [the builder](code:example.build.SiteBuilder) | to write it as the role ":obj:`example.build.SiteBuilder`"            |
      | [gone](code:example.build.Gone)               | to write it as the role ":obj:`example.build.Gone`"                   |
      | [see](code:)                                  | to write a role that names the code element, or to remove the link    |

  Scenario: The check without the code check does not look at docstrings
    Given a docstring in "example.ui" holds the link "[the builder](code:example.build.SiteBuilder)"
    When I run the check
    Then no problem is reported for the link
```

## Docstrings as Markdown

A docstring is Markdown, as the docs are, with either renderer.
Its `Args:`, `Returns:` and other supported sections are shown as lists under the signature.
A section that is not supported, such as `Note:`, gets no treatment of its own: the `sphinx` renderer shows it as a definition-list item, the `internal` renderer under a title (`Methods:` and `Warnings:` as lists) ([Docstrings](../behavior/code-reference.md#docstrings)).
The parameters and the result that `Args:` and `Returns:` describe are those of the signature, and a supported section's name is written in the plural (`Returns:`, not `Return:`).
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

  Scenario: An Args entry that names no parameter is listed as written
    Given the function "example.build.run" has the signature "run(out: Path) -> int"
    And its docstring is:
      """
      Build the site.

      Args:
          out: Where the site is written.
          verbose: Print every page.
      """
    When I build the site
    Then the entry of "example.build.run" lists "verbose" with "Print every page." among its parameters

  Scenario Outline: A parameter without an entry
    Given the function "example.build.run" has the signature "run(out: Path, force: bool = False) -> int"
    And its docstring is:
      """
      Build the site.

      Args:
          out: Where the site is written.
      """
    When I build the site with --renderer <renderer>
    Then the entry of "example.build.run" shows "force" in its signature
    And its list of parameters <listed>

    Examples:
      | renderer | listed                              |
      | sphinx   | does not show "force"               |
      | internal | shows "force" without a description |

  Scenario Outline: A singular section name is read as the section on the sphinx renderer only
    Given the docstring of the function "example.build.run" is:
      """
      Build the site.

      Return:
          The number of pages written.
      """
    When I build the site with --renderer <renderer>
    Then the entry of "example.build.run" <shown>

    Examples:
      | renderer | shown                                                                  |
      | sphinx   | describes its result as "The number of pages written."                 |
      | internal | shows the title "Return" above the text "The number of pages written." |

  Scenario Outline: A section that is not supported is a definition-list item on the sphinx renderer
    Given the docstring of the function "example.build.run" is:
      """
      Build the site.

      <section>:
          Slow on a repo with a `long` history.
      """
    When I build the site with --renderer sphinx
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

  Scenario: A section that is not supported is under a title on the internal renderer
    Given the docstring of the function "example.build.run" is:
      """
      Build the site.

      Note:
          Slow on a repo with a long history.
      """
    When I build the site with --renderer internal
    Then the entry of "example.build.run" shows the title "Note" above the text "Slow on a repo with a long history."

  Scenario Outline: Methods and Warnings sections are lists on the internal renderer
    Given the docstring of the function "example.build.run" is:
      """
      Build the site.

      <section>:
          Slow on a repo with a long history.
      """
    When I build the site with --renderer internal
    Then the entry of "example.build.run" shows "Slow on a repo with a long history." as an item of a list
    And it shows no title "<section>" above a text

    Examples:
      | section  |
      | Methods  |
      | Warnings |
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

  Scenario: A doc that names another module
    Given the doc "architecture/ui.md" has "code: [example.ui]" in its front matter
    When I open the code page of "example.build" on the site
    Then it does not list "architecture/ui.md" among the docs that describe it
```

## The code check finds targets as the site does

The code check follows the same rules, the `inherited-members` setting included, passes over a role whose target is another package's name or a name built into Python, and warns about a role whose target matches several elements.
A `Docs:` line or role in a docstring whose target is not found is a problem on its code file ([check.md](../behavior/commands/check.md#what-the-check-reports)).

```gherkin
Feature: The code check finds targets as the site does
  As a docs author
  I want the code check to find the target of a role as the site does
  So that a role the check passes never shows a marker on the site

  Scenario: A target found by the end of its dotted path passes the code check
    Given a docstring in "example.ui" holds the role ":class:`.SiteBuilder`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: A target not found by the site is a problem in the code check
    Given line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the role ":class:`SiteBuilder`"
    When I run the check with the code check
    Then the output for the file is one problem line for "src/example/ui.py:12"
    And the problem says that the role ":class:`SiteBuilder`" names an unknown code element

  Scenario: Another package's name passes the code check
    Given a docstring in "example.ui" holds the role ":class:`pathlib.Path`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: A name built into Python passes the code check
    Given a docstring in "example.ui" holds the role ":exc:`ValueError`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: A private member of the project's own code is a problem in the code check
    Given the class "example.build.SiteBuilder" has the private method "_flush"
    And a docstring in "example.ui" holds the role ":meth:`example.build.SiteBuilder._flush`"
    When I run the check with the code check
    Then a problem on "src/example/ui.py" names the target "example.build.SiteBuilder._flush"

  Scenario: Several matching elements are a warning in the code check
    Given the module "example.widgets" also defines a class "SiteBuilder"
    And line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the role ":class:`.SiteBuilder`"
    When I run the check with the code check
    Then it gives a "code.ambiguous-role" warning for "src/example/ui.py:12"
    And the warning names ".SiteBuilder" and lists "example.build.SiteBuilder" and "example.widgets.SiteBuilder"

  Scenario: A kind after "or else" passes the code check
    Given the class "example.build.SiteBuilder" has the property "size"
    And a docstring in "example.ui" holds the role ":meth:`.size`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: A module's last part without a leading dot is a problem in the code check
    Given a docstring in "example.ui" holds the role ":mod:`build`"
    When I run the check with the code check
    Then a problem on "src/example/ui.py" names the target "build"

  Scenario: A class without an __init__ entry passes the code check
    Given the class "example.build.Report" defines no "__init__" and derives from no class of the project
    And a docstring in "example.ui" holds the role ":meth:`example.build.Report.__init__`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: An inherited member at the inheriting class's path passes the code check
    Given the class "example.build.FastBuilder" derives from "example.build.SiteBuilder" and does not define "attempt"
    And a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I run the check with the code check
    Then no problem is reported for the role

  Scenario: An inherited member among several matches is a warning in the code check
    Given the class "example.build.FastBuilder" derives from "example.build.SiteBuilder" and does not define "attempt"
    And line 12 of "src/example/ui.py", inside a docstring that starts on line 10, holds the role ":meth:`.attempt`"
    When I run the check with the code check
    Then it gives a "code.ambiguous-role" warning for "src/example/ui.py:12"
    And the warning names ".attempt" and lists "example.build.FastBuilder.attempt" and "example.build.SiteBuilder.attempt"

  Scenario: Without inherited members, one at the inheriting class's path is a problem in the code check
    Given a project whose "[code-reference]" section sets "inherited-members" to "none"
    And the class "example.build.FastBuilder" derives from "example.build.SiteBuilder" and does not define "attempt"
    And a docstring in "example.ui" holds the role ":meth:`example.build.FastBuilder.attempt`"
    When I run the check with the code check
    Then a problem on "src/example/ui.py" names the target "example.build.FastBuilder.attempt"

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
- [behavior/configuration.md](../behavior/configuration.md#code-reference) — the `inherited-members` setting and its problems.
- [architecture/code-reference.md](../architecture/code-reference.md) — the lookup that the code check and the `internal` renderer share.
