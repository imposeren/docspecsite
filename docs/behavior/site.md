---
title: The docs site
summary: The static site docspecsite builds for people — a page for every version of every doc with a version picker, old-version warnings and diffs, redirect pages, built in parts, with navigation, index pages, a status board and a plain-text listing of all docs; never stale, as static files drawn by one of two renderers.
layer: behavior
status: [implemented, changed]
milestone: first-release
priority: must
components: [site]
tags: [requirements, rendering, versioning]
related:
  - behavior/requirements.md
  - behavior/commands/build.md
  - behavior/commands/list.md
  - behavior/code-reference.md
  - behavior/versioning-backends.md
  - behavior/status-notes.md
  - scenarios/status-notes.md
  - behavior/configuration.md
  - scenarios/commands/build.md
  - architecture/docs-tooling.md
  - architecture/site/index.md
  - architecture/statuses.md
  - architecture/history.md
  - architecture/decisions/DSS-0009-sphinx-site-renderer.md
  - meta/versioning.md
---

# The docs site

`docspecsite build` turns a project's docs into a static site for people to read: every version of every doc has its own page, old versions say loudly that they are old, and each page shows where the doc sits among the others.
Index pages group the docs by tag, component and status, and a plain-text listing of all docs is there for agents, which otherwise read the Markdown and the version control directly.
The site is drawn by one of two [renderers](#renderers); the standard one is used unless a project chooses the older one.
The code reference, a part of the same site, is in [code-reference.md](code-reference.md); the `build` command and its options are in [build.md](commands/build.md#what-the-build-does).

## Requirements

These requirements are part of the [DSR-n](../meta/glossary.md#dsr-n) numbering listed in [requirements.md](requirements.md).

### Rendering

- **DSR-7** Every version of every doc is viewable as a page.
  The code reference's entry page (`docs/reference/code/index.md`) is the exception: like the rest of the code reference ([DSR-18](code-reference.md#requirements)), only its latest version is shown.
- **DSR-8** Each page shows a **version picker** listing all versions (date, short revision id, message: with git, the commit subject).
  A leading `spec:` or `docs:` prefix is removed from the message, since it carries no information there.
- **DSR-9** Each non-latest version shows a **loud, persistent old-version warning** with a link to the latest version, and a marker in the page title.
  The warning is a red bar across the full width of the page that stays in view while the page scrolls.
  It tells the reader that the page is an old version, with its date and short revision id, that it is not the current spec, and it links to the latest version.
  The marker comes before the page's title in the browser's tab and marks the page as old, and the page's background is tinted.
- **DSR-10** Each version can show a **diff** against its previous version.
- **DSR-11** Links inside an old version resolve to the version of the target current at that revision; if the target's path had been deleted then and was added again later, to the target's version from before the delete; if the target did not exist yet, to its latest version, marked as newer; if the target is not in the latest docs, the link shows a marker that its target is not found ([meta/versioning.md](../meta/versioning.md#links-in-old-versions)).
- **DSR-12** Redirect docs **never redirect automatically**.
  They render as normal pages with a prominent notice: what happened (`redirect_kind`), a link to the replacement doc(s) (`redirect_to`, when there is one), and the `reason`.
  Their version history stays available like any other doc's.
  The notice says what happened: the doc was renamed, moved, merged into another, split, became a directory, was replaced by another doc, or was removed.
  Below it come the doc's own text and its version picker.
  A link from another doc to a redirect doc carries a small marker that the doc has moved.
- **DSR-35** The site is built in **parts**, and a build renders the parts it is asked for: `docs` (the hand-written docs, their versions and diffs, the index pages and `llms.txt`) and `code` (the code reference with its entry page); by default every part the repo has ([build.md](commands/build.md#what-the-build-does)).
  Links into a part that is not built never dangle: a `code:` link in a docs-only site is its text in code style, and a link from the code reference to a doc in a code-only site leads to the doc's Markdown file on the repo host (plain text without `source_url`), and a link to another file of the part not built, such as an image, leads to that file on the repo host the same way.
  When the parts are built together, they link to each other as one site.

### Navigation and indexes

> **Changed, not built yet.** The status board groups a doc by the milestone and the priority of its front matter only.

- **DSR-14** Each page shows: breadcrumb (up, ending with the page itself), children (down), `related` and computed **backlinks** (across), status (every status of a partly built doc and none for a doc without a status: [DSR-49](status-notes.md#requirements)), components and tags.
  On the page of a folder's `index.md`, the children are the list in the doc's own "Docs in this folder" section.
  A code page also lists its submodules.

- **DSR-15** Generated index pages: per tag, per component, and a **status board** grouping docs by `status`, then by `milestone` (in roadmap order) and `priority`.
  A doc may be in several groups, and [DSR-48](status-notes.md#requirements) says in which.
  The milestone groups come in roadmap order, then each other milestone by the code points of its name, then the docs without a milestone.
  Within a milestone, the priority groups come in the order `must`, `should`, `could`, then each other value (such as `Must` with a capital or `high`) in a group of its own named by that value, by code point (so `Must` before `high`), and last the docs without a priority.
  Such a value comes from the front matter, where `check` reports it ([meta/front-matter.md](../meta/front-matter.md#fields)), or from a milestone note ([DSR-58](status-notes.md#requirements)).
  A doc with such a value is still listed, so that it never drops off the board while its front matter is being fixed.

- **DSR-16** A plain-text machine listing of all docs (path, title, summary, status, components) for agents.
  Each doc is one Markdown list line, `- [<title>](<url>): <summary> (status: <status>; components: <components>; source: docs/<path>)`, which stays one valid link whatever the doc's path and title hold:

  - in the URL, every character other than ASCII letters (`A`–`Z`, `a`–`z`), digits and `-`, `.`, `_`, `~`, `/` is percent-encoded (a space as `%20`, `(` and `)` as `%28` and `%29`, a letter such as `é` as the percent codes of its UTF-8 bytes);
  - in the title, each `\`, `[` and `]` is written with a backslash before it (`\\`, `\[`, `\]`).

  A doc without a status has no `status:` part: `- [<title>](<url>): <summary> (components: <components>; source: docs/<path>)` ([DSR-47](status-notes.md#requirements)).
  The listing groups the docs by layer, in the built-in order of the layers and then the project's own layers in the order of `docspecsite.toml` ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#built-in-definitions)), and within a layer by path, as below.
  A doc without a front-matter block is not in it ([Renderers](#renderers)).

- **DSR-29** The rendered site is for humans.
  Agents use the raw Markdown and git for content, history and diffs, and lookup commands for code and the web API schema ([DSR-30](web-api-reference.md#looking-up-the-schema), [DSR-31](code-reference.md#requirements)); the tooling provides no Markdown copies of rendered pages.

Listings that include ADRs (the index pages and the machine listing here, within each layer group, and `list`, [list.md](commands/list.md#options-and-output)) sort docs by path, except that external ADRs come before the repo's own, by prefix in the order `external_adr_prefixes` lists them.

The site's name is the title of `docs/index.md`, or a fixed generic name when that doc is absent or has no title.
The words docspecsite adds to the pages around the docs' text are in English only.

A heading made only of punctuation has no anchor that a link can name, whichever renderer draws the site, so [`check`](commands/check.md#what-the-check-reports) reports a link meant for it.
With the `sphinx` renderer, such a heading has only a numbered anchor of the documentation tool (such as `#id1`), which no link can name.

### Building

> **Changed, not built yet.** Git is the only version control, and every build needs it.

- **DSR-24** No page of a build is stale, whichever backend gives the versions: every page shows the current state of the docs it links to, of the settings and of docspecsite itself.
- **DSR-25** Output is static files that can be opened locally or served by any web server.
  Diagrams in `mermaid` code blocks are drawn in the reader's browser by a copy of the diagram library that the site holds itself, so the site works offline.
  docspecsite's Docker image has that copy; a build where it is missing shows each diagram as its source text.

## Renderers

A site renderer, or renderer for short, is the part of docspecsite that draws the site's pages.
There are two, and a project chooses one with the `renderer` setting ([configuration.md](configuration.md#site)), or for one build with `build --renderer` ([build.md](commands/build.md#what-the-build-does)):

- `sphinx`, the standard renderer, named after the documentation tool it is built on; it is used when nothing else is chosen.
- `internal`, docspecsite's older renderer of its own.
  It stays only while projects move to the standard renderer, so that a project can keep it until the new site suits it, and so that both sites of the same docs can be built and compared side by side.
  A later release removes it, together with the setting and the option that choose it, and the `toc_min_headings` setting, which only it uses ([configuration.md](configuration.md#settings)).

Both draw the same pages from the same docs: every version, diff, index page, the status board and the listing for agents, with the same status badges, components, tags, breadcrumb, panels, markers and old-version warnings.
A doc without a front-matter block, which a layer or doc kind with `front_matter = "optional"` allows ([layers-and-doc-kinds.md](layers-and-doc-kinds.md#the-rule-options)), has a page in both renderers, reached by links and with the breadcrumb, and titled as [DSR-52](docs-format.md#requirements) says.
It has no fields, so it is on no tag page, component page or status board, and not in `llms.txt`.
`list` leaves it out too ([list.md](commands/list.md#options-and-output)).
What a reader of the docs sees differently is the page around an older version or a diff: the `sphinx` renderer shows those on [archive pages](#archive-pages).
The code pages of the `internal` renderer differ in details from [code-reference.md](code-reference.md), as [its architecture doc](../architecture/site/internal.md#code-reference-pages) says.

The `sphinx` renderer also differs in these ways:

- The site has a search page, which finds the latest version of each doc and the code reference pages, never a page of a version at its own address (the latest version's lasting page included) or a diff.
- The site has a general index, the index of the code elements across the whole code reference, since a code page has no index of its own members.
  There is no separate index of modules.
- The pages carry no line that names the tool that made them, and no link to a page's source text.
- A link to a doc whose latest page [failed](commands/build.md#what-the-build-does) gets the documentation tool's warning that the link's target is not found, so `--strict` stops on it too.
- A file under `docs/` that is not a doc and whose path a file the renderer generates takes, such as `docs/searchindex.js` or a file under `docs/_static/`, is left out with a warning naming it, and the generated file is kept.
- A component whose name cannot be a file name gets no component page and no warning, and `check` reports a component that is not in the component list.
  The `internal` renderer gives it no component page either, with a warning.

A project that switches between the two renderers changes the addresses of its code reference pages and of the site's style and script files, so links to them from outside the site break.

### Archive pages

With the `sphinx` renderer, an **archive page** is the page a version of a doc has at its own address (every older version, and the latest version's lasting page, below) or the page of a diff: a plainer page than the one a doc's latest version has, made for reading one old text and finding the way back to the current one.
From top to bottom, an archive page shows:

- a top bar with the site's name, which leads to the docs' home page (plain text when the docs have no home page), and a link to the latest version of the doc;
- on an older version, the old-version warning ([DSR-9](#rendering)) with the version's date and short revision id and a link to the latest version;
- the breadcrumb;
- the title, with the status, the components and the tags: the title is the version's first heading, or, when the version has none, the doc's title (else its path);
- the redirect notice, on a version that is a redirect doc ([DSR-12](#rendering));
- the version picker, with a link to the diff against the previous version when the version has one;
- a Contents list of the version's headings, when it has any below its title;
- the text of the version, which looks as it does on the page of a latest version: the same headings, highlighted code, diagrams and link markers;
- the Related and Linked-from panels.

A diff page has the top of the page of the newer of its two versions, under a title that says it is the diff of that doc.
Where a version's page has its Contents list and its text, a diff page has a line that names and links the two versions, then the diff.
In the browser's tab, a diff page's title also says that it is a diff, and the diff page of an older version also has the old-version marker ([DSR-9](#rendering)) and the old-version warning.
The site's name follows the title in the tab.

An archive page leaves out what the page of a latest version has around its text for moving through the whole site: the side bar with the list of all docs and the page's own contents, the search box, the switch between the light and the dark look, the menu that a small screen gets in place of the side bar, and the links to the previous and the next doc.
It looks as the full pages do, with the same fonts, colours and code highlighting, and it is light or dark as the reader's device is set, even when the reader chose the other look on a full page.
The rest of the site is reached from it through the top bar, the breadcrumb, the panels and the links in the text.

The latest version of every doc, the index pages, the status board and the code reference keep the full page.
On a full page, the site's name, in the side bar and in the header a small screen gets, leads to the docs' home page, and is plain text when the docs have no home page.
On the full page of a doc, the version picker comes after the status, the components, the tags and a redirect notice, before the text, with the same link to the diff against the previous version.
The latest version also has a page at an address of its own, which stays the same when newer versions follow; that page is an archive page from the start, without the warning and the marker in its title.

## See also

- [code-reference.md](code-reference.md) — the code reference part of the site.
- [versioning-backends.md](versioning-backends.md) — where the versions come from.
- [Architecture](../architecture/site/index.md) — how it is built.
