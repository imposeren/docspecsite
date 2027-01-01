# Where to look

The where-to-look note for design reviews: where this project keeps what a review compares a design with.
The `design-review` skill of [claude-config](https://github.com/imposeren/claude-config) reads it, and nothing else uses this file.
The lines above "This project" come from `docs-driven-template`, and a template update changes them.
The project's own lines go under "This project".

- **What each layer holds**, and what does not belong in it: `docs/meta/layers.md`.
- **Guiding principles:** `docs/architecture/index.md`, section "Solution strategy".
- **Decisions:** the ADRs in `docs/architecture/decisions/`.
  `DSS-NNNN` are this project's own, and `BASE-NNNN`, `PYRF-NNNN`, `PYCHK-NNNN`, `COV-NNNN` come from the template.
  An ADR's `status` front matter says whether it is agreed (`specified` or `implemented`), and a `proposed` one is not decided yet (`docs/meta/lifecycle.md`, "ADRs").
  What an ADR owns and what the architecture docs own: `docs/meta/layers.md`, "architecture".
- **Facts about outside platforms:** `docs/reference/external/`, hand-written.
  `docs/reference/code/` and `docs/reference/web-api/` are generated and never reviewed.
- **Current-state remarks:** status notes, the note lines right after a heading (`docs/meta/lifecycle.md`, "Status notes"), and each doc's `status` front matter, whose first value also holds for every section without a status note (`docs/meta/lifecycle.md`, "Partly built docs").
  Every other line of an agreed doc states the target.
  A doc with `status: draft` or `parked-draft` is not agreed (`docs/meta/lifecycle.md`, "Drafts"), and a superseded or rejected ADR is history.
- **Milestones and priority:** `docs/roadmap.md`, and each doc's `milestone` and `priority` front matter (`docs/meta/front-matter.md`) and its sections' milestone notes (`docs/meta/lifecycle.md`).
- **Terms:** `docs/behavior/glossary.md` (product terms), `docs/architecture/glossary.md` (technical terms) and `docs/meta/glossary.md` (the method's own terms).
- **Components** a doc may name: `docs/architecture/components.md`.
- **Other repos of the product:** the project's architecture docs, starting at `docs/architecture/index.md`.

## This project

None yet.
