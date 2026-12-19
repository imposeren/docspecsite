---
title: Layers and doc kinds
summary: How a project chooses which of docspecsite's rules apply to the docs of a folder or of a kind of doc, in `docspecsite.toml`.
layer: behavior
status: specified
milestone: hardening
priority: should
components: [checks, cli, site]
tags: [configuration, checks]
related:
  - scenarios/docs-format.md
  - scenarios/status-notes.md
  - scenarios/commands/check.md
  - behavior/configuration.md
  - behavior/docs-format.md
  - behavior/status-notes.md
  - behavior/commands/check.md
  - behavior/requirements.md
  - architecture/statuses.md
  - architecture/docs-tooling.md
  - meta/lifecycle.md
---

# Layers and doc kinds

A project can add its own layers, such as a folder for experiments, and its own kinds of doc, and say which rules apply to them.
It does this in two groups of tables in `docspecsite.toml`.
A definition chooses values for a fixed set of rule options that docspecsite implements: which statuses a doc may have, which front-matter fields it needs, whether its links to code are checked, and so on.
The method's own layers and its glossaries ship as built-in definitions written the same way, so a project with no such tables is checked and rendered by the rules of [docs-format.md](docs-format.md) and [status-notes.md](status-notes.md), with no new problem or warning.

## Requirements

This requirement is part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md):

- **DSR-56** A project defines [layers](glossary.md) and [doc kinds](glossary.md) in the `[layers.<name>]` and `[doc_kinds.<name>]` tables of `docspecsite.toml`.
  Each table sets [rule options](glossary.md) from the fixed list below.
  The rules of one doc are worked out from its path alone: the options of its layer, then those of each doc kind that matches its path.
  Two kinds that give one option different values for a doc, with the same priority, are a conflict that `check` reports.
  The method's layers and glossaries are built-in definitions in the same form, so a project with no such tables is checked and rendered by the rules of [docs-format.md](docs-format.md) and [status-notes.md](status-notes.md), with no new problem or warning.
  A wrong table is an invalid setting ([configuration.md](configuration.md#what-an-invalid-setting-does)).

## The tables

```toml
[layers.experiments]            # the docs below docs/experiments/
build_tracked = false
code_links = "unchecked"

[doc_kinds.experiment_log]      # the docs whose path matches
match = ["experiments/*/log/**"]
index_entry = "none"

[doc_kinds.experiment.fields.started]   # an extra front-matter field
type = "date"
```

- **`[layers.<name>]`** defines the layer `<name>`: the docs below `docs/<name>/` at any depth.
  The name is the directory's name: lowercase letters, digits and hyphens.
  `root` is the layer of the docs directly in `docs/`.
  An empty table is enough to make a layer known.
  A layer with no directory is not a problem.

- **`[doc_kinds.<name>]`** defines a doc kind, with two keys of its own:

  - `match`: a list of globs, matched against the whole doc path relative to `docs/`, case-sensitive.
    `*` stands for any run of characters inside one path segment, and `**` for any number of whole segments, none included.
    A new kind needs `match`.
  - `priority`: a whole number of any sign, 0 when left out.
    It settles which kind wins when several match one doc ([below](#how-a-docs-rule-set-is-worked-out)).

  A kind's name is the project's to choose.
  The examples write it in snake_case, as the keys around it are.

- **A table with a built-in name** changes that definition key by key: a key the table leaves out keeps its built-in value.
  The built-in names are the layers and the `glossary` kind ([Built-in definitions](#built-in-definitions)).
  `match = []` on a kind turns the kind off.

- **Both tables take the same rule options**, listed next.
  `match` and `priority` are for kinds only.

## The rule options

Every option is optional.
The default is the method default, which a doc gets when neither its layer nor any of its kinds sets the option.

| Key | Values | Method default | What it decides |
| -- | -- | -- | -- |
| `statuses` | list of status names | `draft`, `parked-draft`, `specified`, `changed`, `implemented`, `deprecated` | The values `status` may have ([DSR-44](status-notes.md#requirements)). May be `[]`. |
| `build_tracked` | `true`, `false` | `true` | Whether the doc has a build status. |
| `required_fields` | list of field names | `title`, `summary`, `layer`, `status`, `components`, `tags`, `related` | The front-matter fields a doc must have. May be `[]`. |
| `related_owners` | list of layer names | `[]` | The layers whose docs a doc must name in `related`. |
| `code_links` | `"checked"`, `"unchecked"` | `"checked"` | Whether a link to code that names no code element is reported. |
| `front_matter` | `"required"`, `"optional"` | `"required"` | Whether a doc without a front-matter block is a problem. |
| `body_checks` | `true`, `false` | `true` | Whether the title rule and the text warnings apply. |
| `index_entry` | `"folder"`, `"none"` | `"folder"` | Whether the doc must be listed in its directory's `index.md`. |
| `fields` | sub-tables, one per extra field | none | Extra front-matter fields whose values are checked. |

More on the options:

- `statuses`: a name is lowercase words joined by hyphens, since it becomes a `--status` value and a CSS class.
  Which values `status` may then hold is [DSR-44](status-notes.md#requirements).
  A table that sets `build_tracked = false` must not name a build status in its own `statuses` list: such a table is an invalid setting, since the status would be allowed and then ignored.
  A build status that reaches a doc that is not build-tracked from another table, or from the method default, is ignored without a settings problem.
- `build_tracked`: with `false`, the doc is a [doc that is not build-tracked](glossary.md): everything [DSR-53](docs-format.md#docs-without-a-build-status) says applies, the warning `front_matter.ignored_build_status` for `implemented` included.
  The option does not remove `status` from `required_fields`: a definition that turns it off sets `required_fields` too.
- `required_fields`: any field name is accepted, also one declared under `fields`, and it is not checked against a list ([DSS-0012](../architecture/decisions/DSS-0012-layers-and-doc-kinds-as-tables.md#consequences)).
  A field that is present is checked for its type whether or not it is required.
- `related_owners`: the layers whose docs a doc must name in `related` ([DSR-53](docs-format.md#docs-without-a-build-status)).
- `code_links`: with `"unchecked"`, `check` gives no problem and `build` gives no warning for a `code:` link or a `code` entry that names no code element.
  The page still shows the link with the marker that the element no longer exists.
  A link that does name an element works as anywhere else, the backlink on the code page included.
- `front_matter`: with `"optional"`, a doc without a front-matter block is not a problem, and no front-matter field is required of it.
  Its other options, such as `index_entry` and `body_checks`, still apply.
  A block that loads is checked like any other, against `required_fields`.
  A block that does not load, because it is bad YAML or not a mapping, is a problem under either value: the page would show it as text.
  How such a doc is shown and listed is in [site.md](site.md#renderers), [list.md](commands/list.md#options-and-output) and [check.md](commands/check.md#problems-from-layers-and-doc-kinds).
- `body_checks`: the link, name, symlink and reserved-path checks are not body checks and always run.
- `index_entry`:
  - `"folder"`: the doc is listed in the `index.md` of its own directory.
  - `"none"`: the doc needs no entry.
    It may still be linked or listed by hand, as any doc may.
  - A directory needs an `index.md`, and an entry in its parent's index, only when the rule set of the path `<directory>/index.md` has `index_entry = "folder"`.
    So `experiments/<name>/log/`, whose docs are all of a kind with `"none"`, needs neither.
  - A directory that has an `index.md` anyway is listed and checked as any directory.
  - A doc with `"folder"` in a directory that needs no `index.md` and has none needs no entry, since there is no index to list it in.
  - Neither site renderer changes: the children of a folder's page are still the list of its `index.md`, so a doc with `"none"` shows there only when it is listed by hand.
- `fields`: `[<table>.fields.<field>]` has the key `type`, which is `"text"` (the default) or `"date"`, and for a text field an optional `values` list of the allowed texts.
  - The value is checked only when the field is present.
  - A text field takes text. With `values`, it takes one of the listed texts.
  - A date field takes a calendar date, by the same test as an ADR's `date` field.
  - A field is declared for the docs of the table. In other docs it stays an unknown field, which the method allows.
  - The fields the method defines ([meta/front-matter.md](../meta/front-matter.md#fields)) cannot be declared again.
  - The problem for a wrong value is in [check.md](commands/check.md#problems-from-layers-and-doc-kinds).

## How a doc's rule set is worked out

Only the doc's path, relative to `docs/`, is read.
Its `layer` field and its tags change nothing.

1. **Layer.** The first path segment, or `root` for a file directly in `docs/`.
   A doc below a directory that no layer definition names gets the method defaults, and its `layer` field gets a problem ([check.md](commands/check.md#problems-from-layers-and-doc-kinds)).
2. **Kinds.** Every kind with a glob that matches the path.
   A doc may have several, or none.
3. **Rule set.** Start from the method defaults, and apply the options the layer sets.
   Then apply the options of each matching kind, from the lowest value of its `priority` to the highest, and among kinds of equal priority in the order they are defined: the built-in kinds first, then the project's in the order of the file.
   The last one to set an option gives its value.
   The field definitions under `fields` merge by field name in the same order.

```mermaid
flowchart TD
    path["Doc path, relative to docs/"] --> segment["First path segment, or root"]
    segment --> known{"Is there a layer definition of that name?"}
    known -- yes --> layer["Method defaults, then the options the layer sets"]
    known -- no --> nolayer["Method defaults only. The layer field gets its problem, with the hint"]
    layer --> kinds["Kinds whose match globs match the path"]
    nolayer --> kinds
    kinds --> order["Order them: lowest priority first, then order of definition"]
    order --> apply["Apply each kind's options in that order. The last one to set an option gives its value"]
    apply --> tie{"Did kinds of equal priority give the winning value of an option differently?"}
    tie -- no --> ruleset["Rule set"]
    tie -- yes --> conflict["check: a problem on docspecsite.toml. The kind defined later gives the value"]
    conflict --> ruleset
```

When two definitions set the same option for a doc:

- **A layer and a kind**: the kind wins, whatever its priority, since the kinds are applied after the layer.
- **Two kinds of different priority**: the higher priority wins, with no report.
- **A built-in kind and a project kind**: the same two rules as for any kinds.
- **Two kinds of equal priority with different values**: a conflict ([Kind conflicts](#kind-conflicts)).

An old version of a doc is read with the rule set of the path it had in that version and the current definitions, so a doc that moved between layers or kinds is read by the rules of the place it was in.

## Kind conflicts

- **What a conflict is.** For one doc and one option, take the matching kinds that set the option, and of those the ones with the highest priority.
  When they give two or more different values, each pair of them with different values is in conflict.
  Kinds of a lower priority are not looked at, since their value is replaced anyway.
- **For `fields`**, a conflict is one field declared by two such kinds with different definitions.
  Two kinds that declare different fields are not in conflict: the fields merge.
- **Built-in kinds take part** like any kind.
  A project table with a built-in kind's name changes that kind and keeps its place in the order of definition, and its priority unless the table sets one.
- **How it is reported.** `check` gives one problem on `docspecsite.toml` per pair of kinds and option ([check.md](commands/check.md#problems-from-layers-and-doc-kinds)).
- **When it is found.** While the docs are read, since globs cannot be compared without them.
  So it is not an invalid setting: it is found only when the settings are valid, and `check` goes on and checks the docs.
- **Until it is fixed**, the kind defined later gives the value, in `check`, `list` and `build` alike.
  `list` and `build` say nothing about it.

## What each problem names

What an invalid table does in each command, and how a problem gets its dotted path, is the rule of every setting ([configuration.md](configuration.md#what-an-invalid-setting-does)): in `check`, each problem below fails the check, and no doc is checked.
The keys of both table groups are snake_case, as every key is ([configuration.md](configuration.md#key-names-and-where-settings-come-from)).

- **`layers` or `doc_kinds` is not a table, or one of their entries is not**: the path, and that it must be a table.
- **An unknown rule option**, such as `layers.experiments.code_link` or the hyphen form `layers.experiments.code-links`, or `match` or `priority` in a layer table: an unknown setting, by its dotted path.
- **A wrong value**, such as `code_links = "off"`, `build_tracked = "no"` or a `match` that is text and not a list: the path and what the key takes.
- **A layer name or status name of the wrong form**: the path and the form.
- **An unknown layer in `related_owners`**: the path, the name, and the known layers.
- **A build status in the `statuses` list of a table that sets `build_tracked = false`**: the path of the list, the status, and that the table is not build-tracked.
- **A new kind without `match`**, or a glob in `match` that is empty text, absolute, or holds `..`: the path and what `match` takes.
- **A field definition** that declares a method field again, has an unknown `type`, an empty `values` list, or `values` next to `type = "date"`: the path and the reason.

The problems that the docs give, from the rule set of each doc, are in [check.md](commands/check.md#problems-from-layers-and-doc-kinds).

## Built-in definitions

docspecsite ships definitions for the method's layers and for glossaries, written with the same options a project uses.
They are checked by the same rules as a project's tables, so they cannot use anything a project's file cannot say.
The layers come in this order, which `llms.txt` follows ([site.md](site.md#navigation-and-indexes)).

```toml
[layers.root]
[layers.meta]
[layers.behavior]

[layers.scenarios]
build_tracked = false
required_fields = ["title", "summary", "layer", "components", "tags", "related"]
related_owners = ["behavior", "ui"]

[layers.architecture]
[layers.ui]
[layers.guides]
[layers.agents]
[layers.reference]

[doc_kinds.glossary]
match = ["**/glossary.md", "**/glossary/**"]
priority = -1
build_tracked = false
required_fields = ["title", "summary", "layer", "components", "tags", "related"]
related_owners = []
```

How they give the method's rules:

- **The layer list**: the layer tables. The `layer` field must name a defined layer and match the directory.
- **Layers without a build status**: `scenarios`, owned by `behavior` and `ui`, by `build_tracked = false` and `related_owners` ([docs-format.md](docs-format.md#docs-without-a-build-status)).
- **`status` not required in a doc without a build status**: the `required_fields` lists without `status`.
- **Glossaries**: a file named `glossary.md`, or any doc below a directory named `glossary`, by the two globs.
  `glossary-old.md` matches neither.
  A project that writes its docs in another language sets `match` on `[doc_kinds.glossary]`.
- **A glossary in `scenarios/` is not a scenario doc**: the kind is applied after the layer, and its `related_owners = []` turns off the `related_owners` rule that the scenarios layer sets.
- **A glossary named in `related` is not an owner** ([DSR-53](docs-format.md#docs-without-a-build-status)).

The `glossary` kind has the priority -1, below the 0 of a project kind that sets none.
So a project kind that matches a glossary too wins over the built-in kind without a conflict.
With only the built-in definitions, no two kinds meet, so the priority changes nothing for an existing project.
A project table with the name of a built-in layer, such as `[layers.scenarios]` with only `build_tracked = true`, changes only the keys it sets.
Every other key keeps its built-in value, so the `related_owners` rule still applies.

## Rules that stay fixed

No rule option changes these, each for its reason:

- **`index.md` is its folder's index, and "Docs in this folder" is the heading of its list.**
  The site's URLs, links to a directory, the breadcrumb and the children panel all read them.
  An `index.md` needs no entry, and the `related_owners` rule skips it.
  A kind may still match an `index.md` to give it other options.
- **The layer is the top-level directory.** The `layer` field must match the directory, and mirrored paths rest on it.
- **ADRs.** Every doc below `architecture/decisions/` is an ADR, except an `index.md`.
  The ADR file-name rule, the rules on the `decision`, `date` and `superseded_by` fields, and the order of ADR listings stay as they are.
  In any other doc, those three fields stay a problem.
- **Redirects.** `redirect` is allowed in every doc, with `redirect_kind`, `redirect_to` and `reason`, since any doc may be renamed or removed.
- **What a method status means.** Which values are build statuses, which are drafts, that `deprecated` and `redirect` retire a doc, and that only build statuses combine in a list.
  Options choose which statuses a doc may have, never what one means.
- **The generated reference.** The pages below `reference/code/` are made from the code, not read from `docs/`, and keep their layer `reference` and status `implemented`.
  A project's `[layers.reference]` table changes only the hand-written docs there.
- **`meta/templates/`** holds templates, not docs. The site and the check skip it by its path.
- **The vocabulary files** (`architecture/components.md`, `roadmap.md`, `meta/vocabulary.md`) keep their paths.
- **Checks every doc gets**: links and anchors, names without `#`, `%` or `?`, symlinks and reserved paths.
- **Field rules that hold wherever the field is present**:
  - `title` and `summary` are non-empty text.
  - `components`, `tags`, `related` and `code` are lists of strings.
  - Components come from the vocabulary, and tags have the tag form.
  - `milestone` and `priority` values are checked in a build-tracked doc.
- **A front-matter block that does not load is a problem**, also where front matter is optional.

## Custom statuses

A definition may allow statuses outside the method's, such as `planned`, `running`, `paused` and `concluded`.
Each place that reads a status treats such a custom status this way:

- **The `status` check ([DSR-44](status-notes.md#requirements)).** The value is checked against the doc's `statuses` option, and a custom status is never combined with another status, once the build statuses are left out.
- **Build-status ignoring ([DSR-53](docs-format.md#docs-without-a-build-status)).** In a doc that is not build-tracked, the build statuses are left out first.
  When nothing is left, the doc is read as having no status, as DSR-53 says.
  Otherwise what is left must be exactly one status that the doc's `statuses` option allows, or the check reports a problem about the doc's status.
  So `status: [running, specified]` and `status: [running]` read as `running`, with no problem and no ignored-status warning, and `status: [running, paused]` is a problem.
  `status: implemented` alone gives no status and the ignored-status warning.
- **Drafts and retired docs.** A custom status is neither. The `related_owners` rule treats such a doc as current.
- **Milestone and priority.** Read only in a build-tracked doc.
- **Status notes and the `[status_notes]` setting.** They belong to the three build statuses only, and are plain notes in a doc that is not build-tracked.
- **`list --status`.** It matches any value a doc has, so `--status running` works. The output carries the value as written.
- **`llms.txt`, and the entries on tag and component pages.** They show a doc's statuses as text ([DSR-48](status-notes.md#requirements)).
- **The page badge ([DSR-49](status-notes.md#requirements)).** A custom status gets a neutral badge.
- **The status board ([DSR-48](status-notes.md#requirements)).** A doc whose statuses are all custom is not on it.
- **The task list of the method.** A custom status matches none of `specified`, `changed` and `draft`, so a doc with one never shows as spec or build work.
- **Owners in `related_owners`.** A doc that is not build-tracked is never an owner ([DSR-53](docs-format.md#docs-without-a-build-status)).

## What it does not do

- It does not change what a rule does: options choose values for rules that docspecsite implements, and a project cannot add a check of its own.
- It does not look at a doc's `layer` field or its tags to choose rules.
- It does not read settings from anywhere but `docspecsite.toml`.
- It has no option for the file-name pattern of a kind, for conditions between fields, or for a layer outside `docs/<name>/`.

## See also

- [Scenarios](../scenarios/docs-format.md) — exact cases for a project's layer and kind, a kind conflict and the docs that are not build-tracked, also [status-notes.md](../scenarios/status-notes.md) and [commands/check.md](../scenarios/commands/check.md).
- [configuration.md](configuration.md) — the settings file, and what an invalid setting does.
- [check.md](commands/check.md#problems-from-layers-and-doc-kinds) — the problems that the rule sets give.
- [Architecture](../architecture/statuses.md) — how statuses and the rule set are read.
