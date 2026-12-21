---
title: Review checklist
summary: The project's list of kinds of change that need a step no tool can detect, with what each requires.
layer: architecture
status: draft
components: [quality-gate]
tags: [quality, review, checklist]
related:
  - architecture/quality-gate.md
---

# Review checklist

This list names the kinds of change that need a step no tool can detect, and what each of them requires.
The spec review in [Implementing a `specified` doc](../agents/working-from-specs.md#implementing-a-specified-doc) reads it, and so does the maintainer's review.
An agent adds or changes an item only after the user agrees to it.

## Item format

An item has this form:

`- **<Kind of change>.** <What it requires> ([<doc>](<path>#<section>)).`

The linked doc owns the rule's text, and the item does not repeat the rule.
A step that a tool can check becomes a hook or a test instead of an item.

## Items

None yet.

## Adding the first item

Items are checked only once this doc's status is `implemented`.

The change that adds the first item also does the following:

1. Replace "None yet." under "Items" with the item.
2. Set `status: implemented` in this doc's front matter.
3. Remove `draft:` from this doc's entry in [the architecture index](index.md).
4. Delete this section.
