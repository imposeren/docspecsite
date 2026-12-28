---
name: new-doc
description: Use when creating a new documentation file under docs/ in this repo (any layer, an ADR, or an index.md) — scaffolds it from the right template at the mirrored path and wires up index and related links.
---

# new-doc

Create a doc that follows `docs/meta/` rules on the first try.

1. **Pick the layer** using `docs/meta/layers.md#choosing-a-layer`.
   One doc per layer. If the part needs several layers, create each (behavior → scenarios → UI → architecture).
2. **Pick the path.**
   Use the mirrored path: if counterparts exist in other layers, use the same relative path.
   An architecture doc whose part serves several capabilities, or none directly, is named after the part, and `related:` links it with the behavior docs whose rules it enforces (`docs/meta/structure.md#mirrored-paths`).
   Path segments come from components in `docs/architecture/components.md`; if a new component is needed, add it there in the same change.
   ADRs: `docs/architecture/decisions/<PREFIX>-NNNN-<slug>.md`, where `<PREFIX>` is `adr_prefix` from `docspecsite.toml` and `NNNN` the next free number of that prefix (`docs/meta/structure.md#adr-ids`).
3. **Copy the template** from `docs/meta/templates/` (`behavior-doc.md`, `scenarios-doc.md`, `architecture-doc.md`, `guide-doc.md`, `adr.md`, `index-doc.md`, `redirect-doc.md`) and replace every `<placeholder>`.
   New docs start as `status: draft`, unless the user has agreed to the content (`specified`) or the doc is set aside (`parked-draft`).
   A draft may hold what `docs/meta/lifecycle.md#drafts` lists.
   Once the user agrees to a scenario doc or a glossary (`glossary.md` or a doc in `glossary/`), its `status` field is removed (`docs/meta/lifecycle.md#docs-without-a-build-status`).
   A scenario doc's `related` front-matter field names the behavior or UI docs it gives cases for, and each `Feature`'s intro links the section that owns its rule (`docs/meta/lifecycle.md#scenario-docs`).
   New ADRs start as `decision: proposed`.
4. **Wire it in:**
   - List it under `## Docs in this folder` in the parent `index.md` (`- [<its title>](name.md) — …`, marked `— draft: …` for a draft, which gets no entry when the project leaves drafts out of its indexes: `docs/meta/lifecycle.md#links-to-a-draft`) **with a one-line description** of what the reader finds there (`docs/meta/structure.md#every-directory-has-an-indexmd`): tooling can list files, but only a person can say what each one is for, and that line is what lets readers and agents choose without opening every doc.
     Create the parent `index.md` from `index-doc.md` if the directory is new.
   - If the parent was a single file `x.md` that now needs children, follow `docs/meta/structure.md#growing-a-doc-into-a-directory`.
   - Add `related:` entries both ways with counterparts in other layers, except to a draft (`docs/meta/lifecycle.md#links-to-a-draft`).
   - A draft gets its `milestone` and its `later` list line as `docs/agents/working-from-specs.md#sharing-a-draft-or-an-idea` says (none for a scenario doc or glossary). In the main session you add the line to `docs/roadmap.md`, and the `spec-writer` agent reports it instead.
   - ADRs: the line in `docs/architecture/decisions/index.md` is `- [<PREFIX>-NNNN](<PREFIX>-NNNN-<slug>.md) — <decision>, <status> — <title>` (`docs/meta/lifecycle.md#adrs`).
5. **Write** the `summary` sentence and the document brief (the first paragraph) so a reader can stop there (`docs/meta/authoring.md`).
6. **Check** with the project's docs check (see `docs/architecture/docs-tooling.md`); if it doesn't exist yet, verify every link path exists.
7. Do not commit unless asked.
