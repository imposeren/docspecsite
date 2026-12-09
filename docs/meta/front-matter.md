---
title: Front matter
summary: The YAML header every doc starts with — required fields, optional fields, allowed values, and an example.
layer: meta
status: [implemented, changed]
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

> **Changed, not built yet.** Glossaries still need a build status under docspecsite `v0.5.0` and older ([lifecycle.md](lifecycle.md#docs-without-a-build-status)).

| Field | Required | Meaning |
| -- | -- | -- |
| `title` | yes | Human title. Usually also the text of the doc's title ([authoring.md](authoring.md#page-shape)). |
| `summary` | yes | **One sentence.** Shown in indexes and listings; agents use it to decide whether to open the doc. Make it specific. |
| `layer` | yes | `root`, `meta`, `behavior`, `scenarios`, `architecture`, `ui`, `guides`, `agents`, `reference`. Must match the directory. |
| `status` | yes, except in a [doc without a build status](lifecycle.md#docs-without-a-build-status) | Lifecycle state, see [lifecycle.md](lifecycle.md): one value, or a list for a partly built doc (see below the table). |
| `components` | yes (may be `[]`) | Parts of the system this doc is about. Values from the project's component list (see [vocabulary.md](vocabulary.md)). |
| `tags` | yes (may be `[]`) | Free keywords for search and tag indexes. Lowercase, `-`-separated. |
| `related` | yes (may be `[]`, except in a current or `draft` scenario doc: [lifecycle.md](lifecycle.md#scenario-docs)) | Sideways / cross-layer links: paths **relative to `docs/`**. Parent and children are implied by directories and are not listed. See [linking.md](linking.md). For a scenario doc, see below the table. |
| `milestone` | no | The roadmap milestone this doc's target state belongs to (*when*); one of the milestones listed in the project's `roadmap.md`. Mostly set on `specified` docs. Not used in a [doc without a build status](lifecycle.md#docs-without-a-build-status). |
| `priority` | no | How important the doc's target state is **within its milestone**: `must`, `should` or `could` (see below the table). Not used in a [doc without a build status](lifecycle.md#docs-without-a-build-status). |
| `code` | no | Dotted code paths (modules, classes, functions) this doc describes. Creates links to code reference pages and "described in" backlinks on them. |
| `redirect_kind` | when `status: redirect` | What happened: one of the values listed below the table. |
| `redirect_to` | when `status: redirect`, except `removed` | Path (relative to `docs/`) of the doc with the content now (or, for `replaced`, of the doc describing the replacement); a list of paths for `split`. |
| `reason` | when `status: redirect` | One sentence on why, shown on the redirect page. |
| `decision` | ADRs ([architecture decision records](glossary.md#adr)) only | `proposed`, `accepted`, `superseded`. See [lifecycle.md](lifecycle.md#adrs). |
| `superseded_by` | ADRs with `decision: superseded` | Path of the superseding ADR. |
| `date` | ADRs only | `YYYY-MM-DD` of the decision. |

Field details:

- `status` of a partly built doc: a list of distinct values from `implemented`, `specified` and `changed` (`[implemented, specified]`) whose first value covers the sections without a [status note](lifecycle.md#status-notes).
- `related` of a scenario doc: the behavior or ui docs it gives cases for ([lifecycle.md](lifecycle.md#scenario-docs)).
- `priority` values:
  - `must`: the milestone isn't reached without it;
  - `should`: expected, can slip to a later milestone;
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
