from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
import pytest

import compressor
from qt_app import MainWindow
from test_compressor import make_complete_figure_pdf, make_image_pdf


@pytest.fixture(autouse=True)
def deterministic_python_renderer(monkeypatch):
    monkeypatch.setenv("PDF_SIZE_REDUCER_DISABLE_NATIVE", "1")
    compressor.find_native_worker.cache_clear()
    yield
    compressor.find_native_worker.cache_clear()


def candidate(source, destination, images, figures, scale, quality, dpi):
    compressor._compress_candidate(
        source, destination, images, [], figures, bool(figures),
        scale, quality, dpi, 1, 1, None, None,
    )
    return destination.stat().st_size


def test_small_target_uses_below_previous_image_quality_floor(tmp_path: Path):
    source = tmp_path / "source.pdf"
    make_image_pdf(source, pages=1)
    with fitz.open(source) as document:
        images = compressor._collect_images(document)
    low = candidate(source, tmp_path / "low.pdf", images, {}, 0, 1, 1)
    old_floor = candidate(source, tmp_path / "old.pdf", images, {}, .25, 45, 180)
    assert low < old_floor
    target = (low + old_floor) // 2
    output = tmp_path / "output.pdf"
    result = compressor.compress_pdf(source, output, target, compress_vectors=False)
    assert output.stat().st_size <= target
    assert 0 < result.image_scale < .25
    assert result.images_processed == 1
    with fitz.open(output) as pdf:
        assert "Page 1" in pdf[0].get_text()


def test_figure_can_go_below_previous_180_dpi_floor(tmp_path: Path, monkeypatch):
    source = tmp_path / "source.pdf"
    make_complete_figure_pdf(source)
    figure = compressor.list_pdf_assets(source)[0][0]
    regions = {0: [figure.rect]}
    low = candidate(source, tmp_path / "low.pdf", {}, regions, 0, 1, 0)
    old_floor = candidate(source, tmp_path / "old.pdf", {}, regions, .25, 45, 180)
    assert low < old_floor
    target = (low + old_floor) // 2
    # A native planner can reject the normal range; it must fall back rather
    # than report an unreachable target before the extended search.
    def unavailable_at_old_floor(*_args, **_kwargs):
        raise compressor.TargetTooSmallError(target, old_floor)
    monkeypatch.setattr(compressor, "_try_planned_compression", unavailable_at_old_floor)
    output = tmp_path / "output.pdf"
    result = compressor.compress_pdf(
        source, output, target, selected_image_xrefs=set(),
        selected_vector_pages=set(), selected_figure_regions=regions,
    )
    assert output.stat().st_size <= target
    assert result.vector_dpi is not None and result.vector_dpi < 180
    with fitz.open(output) as pdf:
        assert "Inside Figure Label" in pdf[0].get_text()


def test_native_planner_falls_back_to_extended_range(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("PDF_SIZE_REDUCER_DISABLE_NATIVE", raising=False)
    compressor.find_native_worker.cache_clear()
    if compressor.find_native_worker() is None:
        pytest.skip("native worker is unavailable")
    source = tmp_path / "native-source.pdf"
    make_complete_figure_pdf(source)
    figure = compressor.list_pdf_assets(source)[0][0]
    regions = {0: [figure.rect]}
    low = candidate(source, tmp_path / "low-native.pdf", {}, regions, 0, 1, 0)
    old = candidate(source, tmp_path / "old-native.pdf", {}, regions, .25, 45, 180)
    target = (low + old) // 2
    output = tmp_path / "native-output.pdf"
    result = compressor.compress_pdf(
        source, output, target, selected_image_xrefs=set(),
        selected_vector_pages=set(), selected_figure_regions=regions,
    )
    assert output.stat().st_size <= target
    assert result.vector_dpi is not None and result.vector_dpi < 180


def test_extreme_figure_candidate_reaches_one_pixel(tmp_path: Path):
    source, output = tmp_path / "figure.pdf", tmp_path / "minimum.pdf"
    make_complete_figure_pdf(source)
    figure = compressor.list_pdf_assets(source)[0][0]
    candidate(source, output, {}, {0: [figure.rect]}, 0, 1, 0)
    with fitz.open(output) as document:
        images = document[0].get_images(full=True)
        assert len(images) == 1
        assert images[0][2:4] == (1, 1)


def test_impossible_target_reports_attempt_without_claiming_a_quality_floor(tmp_path: Path):
    source = tmp_path / "source.pdf"
    make_image_pdf(source, pages=1)
    with pytest.raises(compressor.TargetTooSmallError) as exc:
        compressor.compress_pdf(source, tmp_path / "out.pdf", 10, compress_vectors=False)
    assert "180 DPI" not in str(exc.value)
    assert "本次尝试" in str(exc.value)
    assert not (tmp_path / "out.pdf").exists()


def test_ui_accepts_less_than_one_kilobyte():
    class Field:
        def text(self): return "0.1"
    class Unit:
        def currentText(self): return "KB"
    class Window:
        target_edit, unit_combo = Field(), Unit()
    assert MainWindow._target_bytes(Window()) == 102
