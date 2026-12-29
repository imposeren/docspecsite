import re
from pathlib import Path

import pytest

from docspecsite.build import SiteBuilder
from docspecsite.config import SiteRendererName
from docspecsite.internal_renderer import InternalRenderer
from docspecsite.site_renderers import SiteRenderer, stage_file
from docspecsite.sphinx.renderer import SphinxRenderer

_RENDERER_CLASSES: dict[SiteRendererName, type[SiteRenderer]] = {
    SiteRendererName.SPHINX: SphinxRenderer,
    SiteRendererName.INTERNAL: InternalRenderer,
}


def test_stage_file_keeps_each_file_apart_inside_staging_dir(tmp_path: Path) -> None:
    first = stage_file(tmp_path, b"one")
    second = stage_file(tmp_path, b"two")
    assert first != second
    assert first.parent == second.parent == tmp_path
    assert (first.read_bytes(), second.read_bytes()) == (b"one", b"two")


@pytest.mark.parametrize("name", list(SiteRendererName))
def test_every_renderer_name_loads_its_site_renderer(name: SiteRendererName):
    assert type(SiteRenderer.load(name)) is _RENDERER_CLASSES[name]


def test_path_that_names_no_site_renderer_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        SiteRenderer, "IMPORT_PATHS", {SiteRendererName.INTERNAL: "docspecsite.site_renderers:PageCount"}
    )
    with pytest.raises(TypeError, match="is not a site renderer"):
        SiteRenderer.load(SiteRendererName.INTERNAL)


def test_load_renderer_keeps_import_error_for_missing_docspecsite_module(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(SiteRenderer, "IMPORT_PATHS", {SiteRendererName.INTERNAL: "docspecsite.gone:Renderer"})
    with pytest.raises(ModuleNotFoundError, match=re.escape("docspecsite.gone")):
        SiteBuilder.load_renderer(SiteRendererName.INTERNAL)


def test_load_renderer_keeps_import_error_without_module_name(monkeypatch: pytest.MonkeyPatch):
    unnamed_error = ModuleNotFoundError("import failed")

    def raise_unnamed_error(name: SiteRendererName) -> SiteRenderer:
        raise unnamed_error

    monkeypatch.setattr(SiteRenderer, "load", raise_unnamed_error)
    with pytest.raises(ModuleNotFoundError) as exc:
        SiteBuilder.load_renderer(SiteRendererName.INTERNAL)
    assert exc.value is unnamed_error
