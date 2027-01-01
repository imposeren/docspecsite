---
name: new-doc
description: Use when creating a new documentation file under docs/ in this repo (any layer, an ADR, or an index.md) — scaffolds it from the right template at the mirrored path and wires up index and related links.
---

# new-doc

Create a doc that follows `docs/meta/` rules on the first try.

1. **Pick the layer** using `docs/meta/layers.md#choosing-a-layer`.
   One doc per layer.
   If the part needs several layers, create each (behavior → scenarios → UI → architecture).
2. **Pick the path.**
   Use the mirrored path: if counterparts exist in other layers, use the same relative path.
   An architecture doc whose part serves several capabilities, or none directly, is named after the part, and its `related` field links it with the behavior docs whose rules it enforces (`docs/meta/structure.md#mirrored-paths`).
   Path segments come from components in `docs/architecture/components.md`.
   If a new component is needed, add it there in the same change.
   ADRs: `docs/architecture/decisions/<PREFIX>-NNNN-<slug>.md`, where `<PREFIX>` is `adr_prefix` from `docspecsite.toml` and `NNNN` the next free number of that prefix (`docs/meta/structure.md#adr-ids`).
3. **Copy the template** from `docs/meta/templates/` (`behavior-doc.md`, `scenarios-doc.md`, `architecture-doc.md`, `guide-doc.md`, `adr.md`, `index-doc.md`, `redirect-doc.md`) and replace every `<placeholder>`.
   New docs other than ADRs start as `status: draft`, unless the user has agreed to the content (`specified`) or the doc is set aside (`parked-draft`).
   A draft may hold what `docs/meta/lifecycle.md#drafts` lists.
   Once the user agrees to a scenario doc or a glossary (`glossary.md` or a doc in `glossary/`), its `status` field is removed (`docs/meta/lifecycle.md#docs-without-a-build-status`).
   A scenario doc's `related` front-matter field names the behavior or UI docs it gives cases for, and the intro of each `Feature` links the section that owns its rule (`docs/meta/lifecycle.md#scenario-docs`).
   A new ADR starts as `status: proposed` when it has its options and a recommendation, and as `draft` or `parked-draft` while one of them is missing (`docs/meta/lifecycle.md#adrs`).
4. **Wire it in:**
   - List it under `## Docs in this folder` in the parent `index.md` **with a one-line description** of its role or main purpose (`docs/meta/structure.md#every-directory-has-an-indexmd`).
     Tooling can list files, but whoever writes the doc, an agent or a person, has to say what it is for, and that line lets readers and agents choose without opening every doc.
     The entry has the form `- [<its title>](name.md) — …`.
     A draft's entry is marked `— draft: …`, and a draft gets no entry when the project leaves drafts out of its indexes (`docs/meta/lifecycle.md#links-to-a-draft`).
     Create the parent `index.md` from `index-doc.md` if the directory is new.
   - If the parent was a single file `x.md` that now needs children, follow `docs/meta/structure.md#growing-a-doc-into-a-directory`.
   - Add `related:` entries both ways with counterparts in other layers, except to a draft (`docs/meta/lifecycle.md#links-to-a-draft`).
   - A draft gets its `milestone` and its `later` list line as `docs/agents/working-from-specs.md#sharing-a-draft-or-an-idea` says (none for a scenario doc or glossary).
     In the main session you add the line to `docs/roadmap.md`, and the `spec-writer` agent reports it instead.
   - ADRs: add the line to `docs/architecture/decisions/index.md`, under the group of its prefix, in the form that `docs/meta/lifecycle.md#adrs` gives.
5. **Write** the `summary` sentence and the document brief (the first paragraph) so a reader can stop there (`docs/meta/authoring.md`).
6. **Check** with the project's docs check, `docker compose run --rm docs-check` (`docs/architecture/dev-environment.md#services`).
   If it doesn't exist yet, verify that every link path exists.
7. Do not commit unless asked.
