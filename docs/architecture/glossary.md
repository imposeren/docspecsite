---
title: Glossary — technical terms and tools
summary: Short definitions of the technical terms and tools used in docspecsite's architecture docs.
layer: architecture
components: []
tags: [glossary]
related:
  - meta/glossary.md
  - behavior/glossary.md
---

# Glossary — technical terms and tools

Documentation terms (ADR, layer, status…) are in [meta/glossary.md](../meta/glossary.md), and docspecsite's own terms are in [behavior/glossary.md](../behavior/glossary.md).

- **archive page**: a version or diff page of the `sphinx` renderer, every page under `/v/`, in a reduced layout ([site/archive-pages.md](site/archive-pages.md)).
- **astroid**: Python library that parses Python code into a tree without importing it; sphinx-autoapi reads the code with it.
- **build context**: the files Docker builds an image from; docker compose can take it straight from a git URL and tag, such as `https://github.com/imposeren/docspecsite.git#v0.1.0`.
- **build fingerprint**: a hash of what a build's output depends on besides the docs themselves, such as docspecsite's own files and the layer and doc kind definitions, and other facts and settings that affect the build.
  Every cache of the build is keyed by it ([site/index.md](site/index.md#incremental-builds)).
- **build front**: the part of `docspecsite build` that prepares the input, hands it to the site renderer and writes its output ([site/index.md](site/index.md#build-front)).
- **BuildKit**: Docker's default image builder; supports cache mounts that keep package caches between builds.
- **CI**: Continuous Integration, the automatic checks and builds on every push or pull request, which docspecsite does not have yet ([quality-gate.md](quality-gate.md#ci-after-push)).
- **content key**: a hash of a doc version's text that a versioning backend gives, which names the build's cache entries ([site/index.md](site/index.md#incremental-builds)).
- **Docker Compose**: tool that defines and runs multi-container setups from `compose.yaml`; projects run docspecsite's image through it.
- **doctree**: docutils' document tree, a source as it was parsed before it is written as a page ([site/sphinx.md](site/sphinx.md)).
- **docutils**: Python library that Sphinx builds on: the document tree, and the reStructuredText reader that sphinx-autoapi's pages go through.
- **entry point**: Python packaging metadata by which an installed package offers a named object to another, in a group such as `docspecsite.versioning`.
- **first-parent history**: the commits reached from a ref by following only each merge commit's first parent: the main line, without the commits of merged branches.
- **furo**: a Sphinx theme with a sidebar of the doc tree and the page's Contents, a search box, and light and dark modes; the `sphinx` renderer's fixed theme.
- **griffe**: Python library that extracts docstrings and signatures from code without importing it; feeds the code check's lookup and the `internal` renderer's code reference.
- **Jinja**: Python template engine; renders the `internal` renderer's HTML pages, Sphinx's and furo's templates, and the `sphinx` renderer's archive template.
- **markdown-it-py**: Python Markdown parser used by docspecsite for links, headings and status notes, by the `internal` renderer for HTML, and by MyST-Parser.
- **mdformat**: Markdown formatter (Python); normalizes formatting without re-wrapping lines.
- **Mermaid**: JavaScript library that draws diagrams from text in `mermaid` code blocks, in the browser.
- **MyST-Parser**: Sphinx extension that reads Markdown as Sphinx source (CommonMark plus MyST's own syntax, which docspecsite switches off); docspecsite also parses docstrings with it.
- **napoleon**: Sphinx's reader of Google- and NumPy-style docstring sections, whose public classes docspecsite calls from its own docstring listener ([code-reference.md](code-reference.md#code-reference-of-the-sphinx-renderer)).
- **prek**: fast drop-in replacement for `pre-commit`: runs checks as Git commit hooks, and installs hooks from other repos pinned by tag.
- **Pygments**: Python syntax highlighter that Sphinx uses for code blocks, and the `sphinx` renderer for its diff pages ([site/archive-pages.md](site/archive-pages.md)).
- **Pyrefly**: fast Python type checker from Meta; checks type hints without running the code.
- **pytest**: Python test runner.
- **pytest-cov**: pytest plugin that measures which lines of the code the tests run, with coverage.py, also across pytest-xdist workers.
- **pytest-xdist**: pytest plugin that spreads the tests over several worker processes; `-n auto` starts one per CPU core, `-n 0` runs them in one process.
- **Python domain**: Sphinx's part for Python objects, which records each documented object with its kind and resolves roles such as `` :class:`.Name` `` to them ([code-reference.md](code-reference.md#code-reference-of-the-sphinx-renderer)).
- **reStructuredText**: the markup format of docutils and Sphinx, with directives (`.. note::`) for blocks and roles (`` :meth:`…` ``) for inline references; sphinx-autoapi writes its code pages in it, while docspecsite's docs and docstrings are Markdown.
- **Ruff**: fast Python linter and formatter (replaces flake8, isort, black).
- **SemVer**: semantic versioning, versions `MAJOR.MINOR.PATCH`, where MAJOR marks incompatible changes, MINOR new features, PATCH fixes.
- **site renderer**: the part of `docspecsite build` that turns the prepared input into the site's files, `sphinx` (default) or the temporary `internal` one ([site/index.md](site/index.md#the-renderer-seam)).
- **Sphinx**: Python documentation generator; the `sphinx` renderer drives it in-process with its configuration given in code ([DSS-0009](decisions/DSS-0009-sphinx-site-renderer.md)).
- **sphinx-autoapi**: Sphinx extension that generates API reference pages from source code it parses with astroid, without importing it; builds the `sphinx` renderer's code reference.
- **uv**: fast Python package and project manager; installs Python itself from `.python-version`.
- **versioning backend**: a class that gives docspecsite the version history of the docs from one version control system, or from none ([versioning-backends.md](versioning-backends.md)).
