---
title: <Part name>
summary: <One sentence: what this part is technically and its main responsibility.>
layer: architecture
status: draft
components: [<component>]
tags: []
related:
  - behavior/<the doc whose rules this part enforces>.md
  - architecture/decisions/<PREFIX>-NNNN-<slug>.md
code: []
---

# <Part name>

<Document brief: responsibility, boundaries, key technology.>

<Keep the headings below that this doc has an answer for, and delete the others. A statement that holds for the whole folder goes to the folder's `index.md`. The questions and the rules are in `docs/meta/architecture-docs.md`.>

## Context and scope

<What it owns. Relies on: … Offers: … Leaves to: …>

## Requirements fulfilled

- [<The behavior or UI section's heading>](<link to that section>): [<the section here that enforces it>](#<anchor>).

## Solution strategy

<How it works in a few lines, and why this way. Link the ADRs.>

## Terms

<Words this part uses in a meaning of its own, each defined here.>

## Building blocks

<A section per thing (a record, a component, a lookup, a check): what it owns, reads, writes and guarantees.>

## Runtime

<A section per flow that matters: the steps, what is written to the database together, what a failure leaves.>

## Concurrency and failure

<Only what spans several things or flows: transactions, the lock order, leases, timeouts and recovery.>

## Settings and limits

<Each value: where its default comes from, where it is read and checked.>

## Fixed in place and seams

<What is hard-wired, and why. What stays open, and how something is added.>

## Ways not taken

<Only the ways a builder would likely try: those the design note weighed, and the technology's usual approach. A line or two each. Link the ADR that describes one.>

## Crosscutting concepts

<Mechanisms shared with other parts: a line each, with a link to its doc.>

## Interfaces

<Through which calls, events or files it offers what it offers, and uses what it relies on.>

## Operational notes

<What an operator needs to know to run, watch and repair it.>

## Decisions

- [<PREFIX>-NNNN — <title>](decisions/<PREFIX>-NNNN-<slug>.md)

## See also
