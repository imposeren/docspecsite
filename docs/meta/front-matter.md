---
title: Front matter
summary: The YAML header every doc starts with — required fields, optional fields, allowed values, and an example.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, front-matter, rules]
related:
  - meta/lifecycle.md
  - meta/vocabulary.md
  - meta/linking.md
---

# Front matter

Every Markdown file under `docs/` (except generated reference pages, which get synthesized front matter) starts with a YAML block between `---` lines.

## Example

```yaml
---
title: Order checkout
summary: Turning a customer's cart into a paid order, including payment and confirmation.
layer: behavior
status: specified
components: [orders]
tags: [checkout]
related:
  - scenarios/orders/checkout.md
  - architecture/orders/checkout.md
code: [my_project.orders.checkout]
---
```

## Fields

| Field | Required | Meaning |
| -- | -- | -- |
| `title` | yes | Human title. Usually also the text of the doc's title ([authoring.md](authoring.md#page-shape)). |
| `summary` | yes | **One sentence** with the doc's general idea, for indexes and listings; agents use it to decide whether to open the doc. See the field details below the table. |
| `layer` | yes | `root`, `meta`, `behavior`, `scenarios`, `architecture`, `ui`, `guides`, `agents`, `reference`. Must match the directory. |
| `status` | yes, except in a [doc without a build status](lifecycle.md#docs-without-a-build-status) | Lifecycle state, see [lifecycle.md](lifecycle.md): one value, or a list for a partly built doc (see below the table). |
| `components` | yes (may be `[]`) | Parts of the system this doc is about. Values from the project's component list (see [vocabulary.md](vocabulary.md)). |
| `tags` | yes (may be `[]`) | Free keywords for search and tag indexes. Lowercase, `-`-separated. |
| `related` | yes (may be `[]`, except in a current, `draft` or `parked-draft` scenario doc: [lifecycle.md](lifecycle.md#scenario-docs)) | Sideways / cross-layer links: paths **relative to `docs/`**. Parent and children are implied by directories and are not listed. See [linking.md](linking.md). For a scenario doc, see below the table. |
| `milestone` | no | The roadmap milestone of this doc's target state (*when*), from the project's roadmap: one value. See the field details below the table. Not used in a [doc without a build status](lifecycle.md#docs-without-a-build-status). |
| `priority` | no | How important the doc's target state is **within its milestone**: `must`, `should` or `could` (see below the table). Not used in a [doc without a build status](lifecycle.md#docs-without-a-build-status). |
| `code` | no | Dotted code paths (modules, classes, functions) this doc describes. Creates links to code reference pages and "described in" backlinks on them. |
| `redirect_kind` | when `status: redirect` | What happened: one of the values listed below the table. |
| `redirect_to` | when `status: redirect`, except `removed` | Path (relative to `docs/`) of the doc with the content now (or, for `replaced`, of the doc describing the replacement); a list of paths for `split`. |
| `reason` | when `status: redirect` | One sentence on why, shown on the redirect page. |
| `decision` | ADRs ([architecture decision records](glossary.md#adr)) only | `proposed`, `accepted`, `superseded`. See [lifecycle.md](lifecycle.md#adrs). |
| `superseded_by` | ADRs with `decision: superseded` | Path of the superseding ADR. |
| `date` | ADRs only | `YYYY-MM-DD` of the decision. |

Field details:

- `summary`: what the doc is for, as its general idea, at a level general enough that a later addition inside the doc's scope fits without an edit.
  - It may name a few topics when the general idea alone does not tell the doc apart from its neighbours, after the general idea and never as a list of the doc's sections.
  - It does not say how the doc's subject works: no rules, cases, steps, conditions or values.
  - When an edit adds content that the summary no longer covers, the summary is rewritten one level more general, so that it covers the old content and the new, and does not gain a clause for the new topic.
  - It stays short, about 200 characters at most.
- `status` of a partly built doc: a list of distinct values from `implemented`, `specified` and `changed` (`[implemented, specified]`) whose first value covers the sections without a [status note](lifecycle.md#status-notes).
- `related` of a scenario doc: the behavior or ui docs it gives cases for ([lifecycle.md](lifecycle.md#scenario-docs)).
- `milestone`: set when a doc is drafted or specified, and kept once it is `implemented`.
  - It holds for every section without a [milestone note](lifecycle.md#milestone-notes), and so does `priority`.
  - A doc that gets a new or changed section for another milestone, or with another priority, keeps both fields, and the section gets a milestone note.
  - A doc that is `changed` as a whole for another milestone gets that milestone, and the priority the change has there.
    So does a partly built doc whose first status becomes `specified` or `changed`: both fields are those of that unfinished work.
  - The [`later`](lifecycle.md#the-later-milestone) milestone holds what is not prioritized.
- `priority` values:
  - `must`: the milestone isn't reached without it;
  - `should`: expected, can slip to a following milestone;
  - `could`: nice to have.
- `redirect_kind` values:
  - `renamed`;
  - `moved`: to another place or layer;
  - `became-directory`: now `<name>/index.md`;
  - `merged`: into another doc;
  - `split`: into several docs;
  - `replaced`: content gone; something different now does its job;
  - `removed`: gone, nothing replaces it.

Unknown fields are allowed but should be added here before use, so the schema stays discoverable.
Depth and version information are **never** stored in front matter — they come from the path and from version control.
