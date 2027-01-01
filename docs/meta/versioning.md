---
title: Versioning, redirects and history
summary: How versions work — versions of the docs, docs that move or go away, and upgrades between releases of the system.
layer: meta
status: implemented
components: [docs-system]
tags: [meta, versioning, version-control, redirects, rules]
related:
  - meta/structure.md
  - architecture/docs-tooling.md
---

# Versioning, redirects and history

## A commit is a version

Docs are versioned with the project's **version control** — usually Git.
The method expects Git: these docs use Git's commands and terms where they help, without spelling out other version control systems.
A project that uses another one, or none, reads them in its own terms.
You may edit as many times as you like, but a **version** of a doc is created only when a revision (a commit) that touches it lands on the main line of history (with Git: the first-parent history of the main branch).
Every such commit is one version of that doc — there is no separate version number.

The docs tooling can also build docs without version control: then each doc has only its current version, with no version list, old versions or diffs.

Consequences:

- Commit docs **deliberately**, with a message that says what changed in the spec ("spec: checkout keeps the cart's item order"), because commit subjects appear in each doc's version list (where the version control has commit messages).
- Avoid noise commits on docs (fixing a typo is fine — it is a real version, just a small one).
- Prefer committing a doc together with its counterparts in other layers when they change together, so their versions line up.

## Deleting and renaming

A doc under `docs/` may be deleted or renamed.
A rename is a delete plus an add: the doc at the new path starts a history of its own.
The commit's message says why the doc was deleted or renamed.
Links to it from the latest docs are fixed in the same commit, so the docs check passes.

Instead of being deleted, a doc may be kept as a **redirect doc**: a short page that says what happened, why, and where the content went.
A redirect doc is also the way a rename keeps a pointer at the old path.
The person who maintains the doc chooses between a delete and a redirect doc, and an AI agent asks when its task does not say which.
A redirect doc does **not** forward the reader automatically, so the explanation and the doc's own history stay visible.

```markdown
---
title: Order checkout (moved)
summary: Moved to architecture/billing/checkout.md.
layer: architecture
status: redirect
components: [orders]
tags: []
related: []
redirect_kind: moved
redirect_to: architecture/billing/checkout.md
reason: Checkout became part of the billing component.
---

# Order checkout (moved)

Moved to [architecture/billing/checkout.md](../billing/checkout.md): checkout became part of the billing component.
```

The `redirect_kind` field says what happened to the doc.
With these values, the **same content** lives on elsewhere:

- `renamed`: under another name.
- `moved`: in another place or layer.
- `became-directory`: in `<name>/index.md`.
- `merged`: in another doc.
- `split`: in several docs.

With these, the content is **gone**:

- `replaced`: something different now does its job (a new subsystem, a third-party service, or a redesign).
  The `redirect_to` field points to the doc describing the replacement, and the `reason` field says what replaced it and why.
- `removed`: **nothing** replaces it.
  There is no `redirect_to` field, and the `reason` field says why.
  The doc's full history stays reachable from its redirect page.

A delete costs more than a redirect doc: from the deleting commit on, the deleted doc has no pages on the site, its old versions included.
Links to it from old versions of other docs follow [Links in old versions](#links-in-old-versions).
A path used again after a delete keeps the history from before the delete: the doc at that path, whether it is the old doc restored or a new one, has those older versions too.
The deleting commit is no version of the doc.

## Viewing history

For each doc, readers can see the list of its versions (date, short revision ID, commit subject without its `spec:`/`docs:` prefix), open any old version, and see what changed relative to the previous version.

## Old versions are loud

An old version must be impossible to mistake for the current spec: it carries a lasting warning that links to the latest version, as [DSR-9](https://github.com/imposeren/docspecsite/blob/main/docs/behavior/site.md#rendering) of `docspecsite` specifies.

## Links in old versions

Inside an old version of doc A (from revision X), a link to doc B leads to **the version of B that was current at X** — the latest version of B at or before X in the main line of history.
If B did not exist yet at X, the link leads to B's latest version, marked as "newer doc".
If B is not in the latest docs, because it was deleted, the link shows "not found" instead.
Links in the latest version of A lead to latest versions.

Those linked older versions are themselves old versions, so they carry the same loud warning.

## Upgrading between releases

A spec describes the target state ([authoring.md](authoring.md#writing-for-agents-as-well-as-humans)).
How a user gets there from an earlier release, such as a renamed setting or an input that used to be accepted, goes in one guide, `docs/guides/upgrading.md`.
Every other doc mentions an earlier release in at most one short sentence, which links the guide's entry.
An [ADR](lifecycle.md#adrs) may describe earlier releases, but does not link an entry, because entries get deleted and an ADR's text stays.

The guide has one entry per release that needs an action from the user, newest first, with the release as its heading.
An entry says what changed for the user, what to do, and how to check that it worked.
Steps for a release that is not tagged yet collect under the heading "Unreleased", which becomes the version when the release is made.

The guide keeps the entries needed to upgrade from any release of the previous major version or a later one.
It has no steps for upgrading from a release before `v1.0.0`.
The release of a new major version deletes the entries no longer needed, together with the sentences that link them.
A user on an older release first upgrades to the last release of the next major version, with the guide as it was at that release's tag.

From `v1.0.0` on, a project also keeps a `CHANGELOG.md` at the root of its repo: what changed in each release, newest first, with the same "Unreleased" heading.
For a release that has upgrade steps it links the guide, and does not repeat them.

Before `v1.0.0`, the docs other than ADRs hold no upgrade steps and no text on earlier releases, and a changelog is optional.
A release that breaks something says so in its tag's message.
