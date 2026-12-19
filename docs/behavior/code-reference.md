---
title: Code reference
summary: The code reference generated from a project's Python code and docstrings for its latest version only — `code:` links and `Docs:` lines between docs and code, docstrings written in Markdown with Google-style sections, Sphinx roles in docstrings, backlinks to the docs that describe the code, and the code lookup command agents use instead.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
components: [code-reference]
tags: [requirements, reference, rendering]
related:
  - scenarios/code-reference.md
  - behavior/requirements.md
  - behavior/site.md
  - behavior/commands/check.md
  - behavior/commands/build.md
  - behavior/web-api-reference.md
  - behavior/configuration.md
  - architecture/code-reference.md
  - architecture/site/sphinx.md
  - meta/linking.md
---

# Code reference

docspecsite generates reference pages from a project's Python code and its docstrings, and links docs and code both ways: docs point at code with `code:` links, docstrings point at docs with `Docs:` lines and at other code with Sphinx roles.
Unlike the hand-written docs, the code reference shows only the latest version of the code.
It is one part of the [site](site.md); the code check that validates its references is in [check.md](commands/check.md#requirements).

## Requirements

> **Changed, not built yet.** DSR-13 gives no build warning for a link in a doc with `code_links = "unchecked"`.

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-13** `code:` links and `Docs:` docstring lines resolve as described in [meta/linking.md](../meta/linking.md#code-links).
  On the site, a `code:` link in a doc leads to its element on the code reference; in an old version of a doc, it leads to the latest code reference with a marker that says it shows the current code, which may differ from that version.
  A `code:` link to an element the code reference does not show, another package's name such as `code:pathlib.Path` included, is shown as its text with the marker that the element no longer exists, and the build warns about it for the latest version of the doc, as for other links.
  In a doc whose rule set has `code_links = "unchecked"` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)), the build gives no warning for such a link, and the page still shows the marker.
  A `Docs:` line on a code page links to the doc it names, at its heading when it has an anchor.
  A `Docs:` line that names a doc or a heading that does not exist is shown as the doc's path in plain text, without a link or a marker, and the build gives no warning about it: the code check reports it ([DSR-36](commands/check.md#requirements)).
  `web-api:` links are part of the HTTP API reference ([web-api-reference.md](web-api-reference.md)).

- **DSR-34** Docstrings refer to code with Sphinx's Python roles: `` :mod:`…` ``, `` :class:`…` ``, `` :func:`…` ``, `` :meth:`…` ``, `` :attr:`…` ``, `` :data:`…` ``, `` :exc:`…` `` and `` :obj:`…` ``, also with the `py:` domain (`` :py:meth:`…` ``).
  A role's target is found as Sphinx, whose roles these are, finds it, from the docstring's place: its class (the class itself for the class docstring, the enclosing class for a member's docstring) and its module.
  A target without a leading `.` is looked up as written, as a full dotted path (`` :class:`docspecsite.build.SiteBuilder` ``), then among the definitions of the docstring's module, then among the members of its class (`` :meth:`attempt` `` in any docstring of `SiteBuilder`).
  For such a target, the kind of element the role names does not matter.
  A `:mod:` target without a leading `.` is found only as a module's full dotted path.
  A target with a leading `.` is looked up first among the members of the docstring's class, then among the definitions of its module, then as written (`` :meth:`.attempt` `` in any docstring of `SiteBuilder`).
  With a leading `.`, when none of these three finds it, any element whose dotted path ends with the target, its `.` included, counts, so `` :class:`.SiteBuilder` `` finds `docspecsite.build.SiteBuilder` from a docstring anywhere in the code.
  A target without a leading `.` is never looked up by the end of its path.
  With a leading `.`, at every step only an element of a kind the role names counts.
  When all the steps, the end of the dotted path included, find none, the kinds after "or else" are tried one after the other, in the order given: each time, all the steps again with only that kind counting:

  | Role | The kinds it finds |
  | -- | -- |
  | `:func:` | a function |
  | `:meth:` | a method, also a class or static method, or else a property |
  | `:attr:` | an attribute or a property, or else a method |
  | `:class:` | a class, an exception or a type alias, or else module data or an attribute |
  | `:exc:` | an exception or a class |
  | `:data:` | module data |
  | `:mod:` | a module |
  | `:obj:` | any element |

  The whole lookup, with what follows from the number of elements it finds (each outcome is described below):

  ```mermaid
  flowchart TD
    target["A role's target, in a docstring<br/>of a class and a module"] --> dot{"Does the target start with a dot?"}
    dot -- no --> plain["Looked up as written,<br/>then among the module's definitions,<br/>then among the class's members.<br/>An element of any kind counts<br/>(a :mod: target: as written only)"]
    dot -- yes --> steps["Looked up among the class's members,<br/>then among the module's definitions,<br/>then as written,<br/>then by the end of every element's dotted path.<br/>Only the kinds the role names count"]
    steps --> again["Nothing found: all four steps again<br/>for each kind after 'or else', in turn"]
    plain --> found{"How many elements match?"}
    again --> found
    found -- none --> none["Without a dot, another package's name<br/>or a name built into Python: plain text.<br/>Any other target: the marker that<br/>the element no longer exists, and a warning"]
    found -- one --> one["The role leads to that element"]
    found -- several --> several["The role leads to one of them,<br/>and a warning lists them all"]
  ```

  When the end of the dotted path matches several elements, the role leads to one of them, and the build warns that more than one element matches.
  Which one is not fixed, and the site and the code check may pick different ones.
  So the warning is what to act on: a longer target, such as `.build.SiteBuilder`, or the full dotted path picks one.
  A name the module only imports is not among its definitions: without a leading `.` it is not found that way, and with one, the element is found where it is defined only through the end of its dotted path.
  A target is found only when the code reference shows it, as for `code:` links: a private member is not.
  An inherited member that the code reference lists under a class (DSR-18, below) is an element of that class too, for roles and `code:` links alike: when `FastBuilder` inherits `attempt` from `SiteBuilder`, `` :meth:`example.build.FastBuilder.attempt` `` leads to the `attempt` entry of `FastBuilder`, and `` :meth:`.attempt` `` in another module matches both `example.build.SiteBuilder.attempt` and `example.build.FastBuilder.attempt`, so the build warns that more than one element matches.
  An inherited member that is not listed is not found at the inheriting class's path.
  A target `<class>.__init__` stands for how the class is constructed: it leads to the class's `__init__` entry when the code reference shows one, an inherited one included, else to the class.
  With the `sphinx` renderer, a role reads as its target is written, without a leading `.` (`` :meth:`.attempt` `` reads `attempt()`), and a `:func:` or `:meth:` role adds `()` after the name, as Sphinx shows it.
  The `internal` renderer shows the full dotted path of the element instead.
  `~` before the target shows only the last part of the path (`` :class:`~docspecsite.build.SiteBuilder` `` reads `SiteBuilder`), and `Text <target>` sets the text.
  Each role renders as a link to the element on the code reference.
  A role whose target is not found reads as Sphinx shows a role it cannot resolve: the given text when there is one, else the last part of the target when `~` comes before it, else the target as written.
  With the `sphinx` renderer, unless the text is given, a leading `.` is dropped and a `:func:` or `:meth:` role gets `()`, as for a role that is found: `` :meth:`.gone` `` reads `gone()` there, and `.gone` with the `internal` renderer.
  This holds for both kinds of target that are not found (below): another package's name, kept as plain text, and a target shown with the marker that the element no longer exists.
  Other roles are shown as written.
  Docstrings refer to code with these roles only: a `code:` link is for docs.
  In a docstring, a `code:` link is shown as written, such as `[the builder](code:example.build.SiteBuilder)`, with no link and no marker, whatever its target; the build gives no warning about it, and the code check reports it ([DSR-36](commands/check.md#requirements)).
  A target that none of these lookups finds and that has no leading `.` is another package's name in two cases:

  - it has two or more dotted parts and its first part is none of the project's own packages (those in the `code_dirs` setting), such as `pathlib.Path`;
  - it is a single name built into Python, such as `ValueError`, `str` or `None`.

  Another package's name stays plain text, without a marker or a warning, and the code check passes over it.
  Every other target that is not found, such as a bare name that is not built into Python (`SiteBuilder`) or a private member of the project's own code, is shown with the marker that the element no longer exists and is a build warning.
  Plain `check` does not look at it; the code check reports it ([DSR-36](commands/check.md#requirements)).
  A name in a signature or a type annotation is not a role: it links to its element when the code reference shows it, and is plain text otherwise, without a marker or a warning, such as a private class of the project's own code or another package's name.
  The site, with either [site renderer](site.md#renderers), and the code check find targets by these rules, so they agree on every role, except which of several matching elements a role leads to.

- **DSR-18** Code reference pages are generated from the **code itself and its docstrings** (structure, signatures, types, members, inheritance), rendered through the same pipeline, **for the latest version of the code only**, and so is their hand-written entry page.
  Older code is read with the version control or an IDE.
  How a docstring is written, and how its text is shown, is in [Docstrings](#docstrings).
  When the code directories hold no package that can be read, the code reference has no code pages, and that is not an error.
  With the `sphinx` renderer, a code file that cannot be read as Python gets no page, and the build warns about it, naming the file.
  That warning is the build's own, not one of the cases of [Input that cannot be used](commands/index.md#input-that-cannot-be-used).
  With the `sphinx` renderer, code pages without the hand-written entry page are not in the side bar's list of all docs; they are still reached through links, without a warning.
  A class's entry lists the members the class inherits from base classes (the classes it derives from) in the project's own code, the packages in the `code_dirs` setting, like the class's own members: each is an entry of the inheriting class with a note that says the member is inherited and gives the full dotted path of the member where it is defined, such as `example.build.SiteBuilder.attempt`.
  That path is a link to the member's entry there when the code reference shows it, and plain text otherwise, as for a member defined in a private class.
  A member inherited over several levels of the project's own classes is listed too, and its note names the class that defines it.
  Members inherited from another package's base class, Python's own classes included, are not listed, so the code reference is the same wherever it is built, whether or not those packages are installed there, and the site and the code check agree.
  For the same reason, a member of a project class is listed only when every class between that class and the inheriting class is in the project's own code too: one that reaches the class through another package's class is not listed.
  With the `inherited_members` setting set to `"none"`, no inherited member is listed ([configuration.md](configuration.md#code-reference)).

- **DSR-19** Code reference pages show backlinks to the docs that describe their code, from docs' `code:` fields: a module's page lists each doc whose `code:` field names the module or one of its elements.

- **DSR-31** A query command for agents: print the API of a code module or class (signatures with types, docstrings, base classes, inherited members) as Markdown, from the code, without rendering.
  It is not a docspecsite command: a project provides it with its own lookup tools, chosen for its languages.

## Docstrings

A docstring is the text inside the code that documents a module, a class, a function or another code element; the code reference shows it under the element's entry ([DSR-18](#requirements)).
These rules are for whoever writes docstrings; they hold with either [site renderer](site.md#renderers), except where one is named.

- **Markdown.** A docstring is written in Markdown, the same as the docs (CommonMark, [docs-format.md](docs-format.md)).
  Paragraphs, lists, `code` between single backticks, fenced code blocks, emphasis and links to web addresses are shown as on a doc page, and a list needs no empty line before it.
  With the `sphinx` renderer, the summary tables of a code page show each docstring's first line, without its `Docs:` lines, as Markdown too.
  The build warns about a problem in that line once, at the element's own docstring.

- **Sections.** A docstring may end with sections in the Google docstring style: a line with the section's name and a colon, then the section's lines, indented.
  The supported sections describe the element's parts, and each is shown as a list under the element's signature, without its line as written:

  | Section | What it lists |
  | -- | -- |
  | `Args:`, also `Arguments:` or `Parameters:` | the parameters, each with its description |
  | `Keyword Args:`, also `Keyword Arguments:`, and `Other Parameters:` | further parameters, the same way |
  | `Returns:`, `Yields:` | what a function returns or yields |
  | `Receives:` | the values a generator function receives while it runs, the same way as parameters |
  | `Raises:`, `Warns:` | the exceptions it raises and the warnings it gives, each with its description |
  | `Attributes:` | the attributes of a class or module, each with its description |

  The parameters and the result that the `Args:` and `Returns:` sections describe are those of the signature, which shows their types and default values.
  An entry of `Args:` that names no parameter of the signature is listed as written.
  A parameter without an entry is shown in the signature; with the `internal` renderer it is also in the list, without a description.
  A section's name is written in the plural: the singular forms `Return:`, `Yield:`, `Receive:`, `Raise:` and `Warn:` are not supported, since only the `sphinx` renderer reads them as these sections; with the `internal` renderer, such a name is a title above the section's text.
  The text of a section is Markdown too.

- **Sections that are not supported.** The Google style has more sections, which set a text apart: `Note:`, `Notes:`, `Example:`, `Examples:`, `See Also:`, `References:`, `Todo:`, `Methods:`, and the warning kind, `Warning:`, `Warnings:`, `Attention:`, `Caution:`, `Danger:`, `Error:`, `Hint:`, `Important:` and `Tip:`.
  None of them gets a note box.
  With the `sphinx` renderer, such a section is shown as a definition-list item: the section's name as the term and its text, Markdown as elsewhere, as the body under it.
  With the `internal` renderer, each such section's name is a title above its text, except the `Methods:` and `Warnings:` sections, which are lists like the supported sections.
  They are not supported because a note or an example reads the same everywhere as ordinary Markdown: a paragraph, or a fenced code block.

- **References.** A docstring refers to code with roles such as `` :meth:`.attempt` `` ([DSR-34](#requirements)): a role keeps this form, which is not Markdown, and single backticks without a role before them are plain `code`.
  A `code:` link is for docs: in a docstring it is shown as written, and the code check reports it ([DSR-34](#requirements), [DSR-36](commands/check.md#requirements)).
  A docstring names the docs that describe its element in `Docs:` lines ([DSR-13](#requirements)).

## See also

- [site.md](site.md) — the rest of the site, and how parts link to each other ([DSR-35](site.md#rendering)).
- [meta/linking.md](../meta/linking.md#code-links) — how `code:` links and `Docs:` lines are written.
- [Architecture](../architecture/code-reference.md) — how it is built.
