from __future__ import annotations

import io
import time
from pathlib import Path

import pymupdf as fitz
import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QDialog, QMenu

from compressor import get_pdf_source_state
from merge_ui import inspect_merge_input
from page_enhance_ui import PageEnhancementDialog
from pdf_composer import CompositionPlan, PageEnhancement, PageRef, compose_pdf, render_page_png
from scan_enhance import enhance_image


def tinted_scan():
    image = Image.new("RGB", (600, 800))
    draw = ImageDraw.Draw(image)
    for x in range(image.width):
        shade = int(38 * x / image.width)
        draw.line((x, 0, x, 799), fill=(216 - shade, 204 - shade, 182 - shade))
    draw.rectangle((120, 160, 450, 170), fill=(25, 23, 22))
    draw.ellipse((340, 330, 510, 500), outline=(150, 28, 30), width=9)
    draw.rectangle((130, 600, 320, 608), fill=(30, 60, 145))
    return image


def test_full_strength_whitens_tinted_uneven_paper_and_preserves_ink():
    result = enhance_image(tinted_scan(), "color", 100)
    for x in (40, 200, 400, 560):
        assert result.getpixel((x, 80)) == (255, 255, 255)
    assert max(result.getpixel((250, 165))) < 80
    red = result.getpixel((425, 330))
    assert red[0] > 100 and red[0] > red[1] * 2 and red[0] > red[2] * 2
    blue = result.getpixel((180, 604))
    assert blue[2] > blue[0] * 2
    assert enhance_image(tinted_scan(), "color", 0).tobytes() == tinted_scan().tobytes()


@pytest.mark.parametrize("paper", [(220, 202, 174), (180, 194, 213), (175, 175, 175)])
def test_whitens_multiple_paper_casts_without_removing_faint_seal(paper):
    image = Image.new("RGB", (320, 420), paper)
    draw = ImageDraw.Draw(image)
    ink = (170, 35, 40)
    faint_red = tuple(round(p * .7 + c * .3) for p, c in zip(paper, ink))
    draw.rectangle((80, 150, 240, 160), fill=faint_red)
    result = enhance_image(image, "color", 100)
    assert result.getpixel((40, 40)) == (255, 255, 255)
    red = result.getpixel((160, 155))
    assert red[0] > red[1] + 25 and red[0] > red[2] + 25


def test_default_strength_and_existing_settings(tmp_path):
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "doc.pdf"
    document_with_scan(source)
    state = get_pdf_source_state(source)
    assert PageEnhancement().strength == 100
    dialog = PageEnhancementDialog(PageRef(source, 1), state)
    assert dialog.settings().strength == 100
    dialog.reject()
    previous = PageEnhancement("color", 75, 200)
    dialog = PageEnhancementDialog(PageRef(source, 1, previous), state)
    assert dialog.settings() == previous
    dialog.reject()
    app.processEvents()


def test_saved_enhanced_page_has_lossless_white_background(tmp_path):
    source, output = tmp_path / "scan.pdf", tmp_path / "result.pdf"
    encoded = io.BytesIO()
    tinted_scan().save(encoded, "PNG")
    with fitz.open() as doc:
        doc.new_page(width=300, height=400).insert_image(fitz.Rect(0, 0, 300, 400), stream=encoded.getvalue())
        doc.save(source)
    compose_pdf([PageRef(source, 0, PageEnhancement())], output)
    with fitz.open(output) as doc:
        pix = doc[0].get_pixmap(colorspace=fitz.csRGB, alpha=False)
        assert pix.pixel(20, 40) == (255, 255, 255)
        assert pix.pixel(280, 40) == (255, 255, 255)
        image_ref = doc[0].get_images(full=True)[0][0]
        assert doc.extract_image(image_ref)["ext"] != "jpeg"


def document_with_scan(path: Path):
    image = Image.new("RGB", (300, 400), (165, 165, 165))
    draw = ImageDraw.Draw(image)
    draw.rectangle((50, 100, 230, 110), fill=(20, 20, 20))
    draw.ellipse((140, 200, 240, 300), outline=(160, 20, 20), width=8)
    data = io.BytesIO()
    image.save(data, "PNG")
    with fitz.open() as document:
        document.new_page(width=300, height=400).insert_text((30, 50), "Original page 1")
        document.new_page(width=300, height=400).insert_image(fitz.Rect(0, 0, 300, 400), stream=data.getvalue())
        document.new_page(width=300, height=400).insert_text((30, 50), "Original page 3")
        document.save(path)


def test_enhanced_selected_page_only_and_preserved_source(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "output.pdf"
    document_with_scan(source)
    source_data = source.read_bytes()
    settings = PageEnhancement("color", 85, 150)
    refs = [PageRef(source, 0), PageRef(source, 1, settings), PageRef(source, 2)]
    state = get_pdf_source_state(source)
    preview_before = Image.open(io.BytesIO(render_page_png(PageRef(source, 1), state, 400))).convert("RGB")
    preview_after = Image.open(io.BytesIO(render_page_png(refs[1], state, 400))).convert("RGB")
    assert preview_after.getpixel((30, 30))[0] > preview_before.getpixel((30, 30))[0] + 30
    red = preview_after.getpixel((190, 200))
    assert red[0] > red[1] * 2
    result = compose_pdf(refs, output, expected_source_states={source: state})
    assert result.page_count == 3
    assert source.read_bytes() == source_data
    with fitz.open(source) as original, fitz.open(output) as document:
        assert "Original page 1" in document[0].get_text()
        assert "Original page 3" in document[2].get_text()
        assert document[0].get_pixmap().samples == original[0].get_pixmap().samples
        assert document[2].get_pixmap().samples == original[2].get_pixmap().samples
        assert document[1].rect == original[1].rect
        assert document[1].get_pixmap().pixel(30, 30)[0] > original[1].get_pixmap().pixel(30, 30)[0] + 30


def test_enhancement_and_restoration_are_undoable(tmp_path):
    source = tmp_path / "doc.pdf"
    document_with_scan(source)
    plan = CompositionPlan()
    uid = plan.insert([PageRef(source, 1)])[0]
    settings = PageEnhancement("color", 75, 250)
    plan.enhance_page(uid, settings)
    assert plan.pages()[0].enhancement == settings
    plan.undo()
    assert plan.pages()[0].enhancement is None
    plan.redo()
    assert plan.pages()[0].enhancement == settings
    plan.enhance_page(uid, None)
    assert plan.pages()[0].enhancement is None
    plan.undo()
    assert plan.pages()[0].enhancement == settings


def test_enhanced_rotated_page_is_upright(tmp_path):
    source, output = tmp_path / "rotated.pdf", tmp_path / "output.pdf"
    with fitz.open() as document:
        page = document.new_page(width=200, height=100)
        page.draw_rect(fitz.Rect(0, 0, 100, 100), fill=(1, 0, 0), color=None)
        page.draw_rect(fitz.Rect(100, 0, 200, 100), fill=(0, 0, 1), color=None)
        page.set_rotation(90)
        document.save(source)
    compose_pdf([PageRef(source, 0, PageEnhancement("color", 0, 150))], output)
    with fitz.open(source) as a, fitz.open(output) as b:
        assert a[0].rotation == b[0].rotation == 90
        pa, pb = a[0].get_pixmap(), b[0].get_pixmap()
        for x, y in ((50, 40), (50, 160)):
            assert all(abs(v - w) < 15 for v, w in zip(pa.pixel(x, y), pb.pixel(x, y)))


def test_context_menu_and_preview_are_wired_to_reversible_page(tmp_path, monkeypatch):
    from qt_app import PDFComposerDialog
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "doc.pdf"
    document_with_scan(source)
    dialog = PDFComposerDialog(None, [source])
    dialog.info_ready(dialog._generation, inspect_merge_input(source))
    dialog.show()
    app.processEvents()
    view = dialog.simple.output
    assert view.pages.count == 3
    ref = view.pages.ref(1)
    detail = PageEnhancementDialog(ref, get_pdf_source_state(source))
    detail.show()
    app.processEvents()
    assert detail.windowFlags() & Qt.WindowType.WindowMaximizeButtonHint
    assert detail.screen().availableGeometry().contains(detail.frameGeometry())
    deadline = time.monotonic() + 15
    while detail.after.isNull() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert not detail.after.isNull()
    detail.reject()
    while detail.thread is not None:
        app.processEvents()
        time.sleep(.01)
    detail.deleteLater()
    import page_enhance_ui
    import simple_composer_ui
    class FakeDialog:
        def __init__(self, *_args): pass
        def exec(self): return QDialog.DialogCode.Accepted
        def settings(self): return PageEnhancement("color", 80, 250)
        def deleteLater(self): pass
    monkeypatch.setattr(page_enhance_ui, "PageEnhancementDialog", FakeDialog)
    chosen = ["增强扫描页…"]
    class FakeAction:
        def setEnabled(self, _enabled): return None
    class FakeMenu:
        def __init__(self, *_args): self.actions = {}
        def addAction(self, text, callback):
            self.actions[text] = callback
            return FakeAction()
        def addSeparator(self): pass
        def exec(self, *_args): self.actions[chosen[0]]()
    monkeypatch.setattr(simple_composer_ui, "QMenu", FakeMenu)
    index = view.pages.index(1)
    point = view.visualRect(index).center()
    event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, view.viewport().mapToGlobal(point))
    QApplication.sendEvent(view.viewport(), event)
    assert dialog.plan.pages()[1].enhancement == PageEnhancement("color", 80, 250)
    dialog.undo()
    assert dialog.plan.pages()[1].enhancement is None
    dialog.redo()
    assert dialog.plan.pages()[1].enhancement is not None
    chosen[0] = "恢复原页面"
    point = view.visualRect(view.pages.index(1)).center()
    QApplication.sendEvent(view.viewport(), QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, view.viewport().mapToGlobal(point)))
    assert dialog.plan.pages()[1].enhancement is None
    dialog.close()
    end = time.monotonic() + 15
    while dialog.jobs and time.monotonic() < end:
        app.processEvents()
        time.sleep(.01)
    assert not dialog.jobs
    dialog.deleteLater()
