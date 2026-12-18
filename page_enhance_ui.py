"""Adjust the appearance of one page in a PDF composition."""
from __future__ import annotations

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QSlider,
    QVBoxLayout, QWidget,
)

from dialog_window import configure_window, fit_initial_window
from pdf_composer import PageEnhancement, PageRef, render_page_png


class EnhancementPreviewThread(QThread):
    completed = Signal(int, bytes, bytes)
    failed = Signal(int, str)

    def __init__(self, ref, state, settings, generation, parent=None):
        super().__init__(parent)
        self.ref, self.state, self.settings, self.generation = ref, state, settings, generation

    def run(self):
        try:
            original = PageRef(self.ref.source, self.ref.index)
            enhanced = PageRef(self.ref.source, self.ref.index, self.settings)
            before = render_page_png(original, self.state, 1100)
            after = render_page_png(enhanced, self.state, 1100)
            self.completed.emit(self.generation, before, after)
        except Exception as exc:
            self.failed.emit(self.generation, str(exc))


class PageEnhancementDialog(QDialog):
    def __init__(self, ref, state, parent=None):
        super().__init__(parent)
        configure_window(self)
        self.ref, self.state = ref, state
        self.setWindowTitle(f"增强扫描页 · 原第 {ref.index + 1} 页")
        self.resize(1060, 760)
        self.setMinimumSize(560, 420)
        self.thread = None
        self.generation = 0
        self.pending = False
        self.closing_result = None
        self.before, self.after = QPixmap(), QPixmap()
        layout = QVBoxLayout(self)
        title = QLabel("扫描页增强")
        title.setStyleSheet("font-size: 20px; font-weight: 700;")
        layout.addWidget(title)
        note = QLabel("默认使用最强白底和彩色增强，适合带印章的扫描页；可对照预览调整。")
        note.setWordWrap(True)
        layout.addWidget(note)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("模式"))
        self.mode = QComboBox()
        for label, value in (("彩色增强 · 保留印章", "color"), ("灰度增强", "gray"), ("黑白文档", "bw")):
            self.mode.addItem(label, value)
        controls.addWidget(self.mode, 1)
        controls.addWidget(QLabel("导出清晰度"))
        self.dpi = QComboBox()
        for value in (150, 200, 250, 300):
            self.dpi.addItem(f"{value} DPI", value)
        controls.addWidget(self.dpi)
        layout.addLayout(controls)
        strength_row = QHBoxLayout()
        strength_row.addWidget(QLabel("白底强度"))
        self.strength = QSlider(Qt.Orientation.Horizontal)
        self.strength.setRange(0, 100)
        strength_row.addWidget(self.strength, 1)
        self.strength_label = QLabel()
        self.strength_label.setMinimumWidth(30)
        strength_row.addWidget(self.strength_label)
        layout.addLayout(strength_row)
        previews = QHBoxLayout()
        self.original_view = self._panel(previews, "原页面")
        self.result_view = self._panel(previews, "增强后")
        layout.addLayout(previews, 1)
        self.status = QLabel("预览基于缩略图，保存后按所选清晰度生成。")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        warning = QLabel("增强页以无损图片保存，文件可能变大；请检查浅色笔迹和印章。完成后可撤销或恢复原页。")
        warning.setWordWrap(True)
        warning.setProperty("secondary", True)
        layout.addWidget(warning)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("完成")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        initial = ref.enhancement or PageEnhancement()
        self.mode.setCurrentIndex(max(0, self.mode.findData(initial.mode)))
        self.strength.setValue(initial.strength)
        self.strength_label.setText(str(initial.strength))
        self.dpi.setCurrentIndex(max(0, self.dpi.findData(initial.dpi)))
        self.mode.currentIndexChanged.connect(self.request_preview)
        self.strength.valueChanged.connect(self._strength_changed)
        self.request_preview()

    @staticmethod
    def _panel(layout, title):
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.addWidget(QLabel(title))
        label = QLabel("正在生成预览…")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumSize(130, 130)
        label.setStyleSheet("background: #f1f2f6; border: 1px solid #e2e4eb; border-radius: 8px;")
        box.addWidget(label, 1)
        layout.addWidget(holder, 1)
        return label

    def settings(self):
        return PageEnhancement(self.mode.currentData(), self.strength.value(), self.dpi.currentData())

    def _strength_changed(self, value):
        self.strength_label.setText(str(value))
        self.request_preview()

    def request_preview(self, *_args):
        self.generation += 1
        self.pending = True
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        QTimer.singleShot(150, self._start_preview)

    def _start_preview(self):
        if self.closing_result is not None or not self.pending or self.thread is not None:
            return
        self.pending = False
        self.status.setText("正在生成预览…")
        thread = EnhancementPreviewThread(self.ref, self.state, self.settings(), self.generation, self)
        self.thread = thread
        thread.completed.connect(self._ready)
        thread.failed.connect(self._failed)
        thread.finished.connect(self._finished)
        thread.start()

    def _ready(self, generation, before, after):
        if generation == self.generation and self.closing_result is None:
            self.before.loadFromData(before)
            self.after.loadFromData(after)
            self._scale()
            self.status.setText("预览基于缩略图，保存后按所选清晰度生成。")
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)

    def _failed(self, generation, message):
        if generation == self.generation and self.closing_result is None:
            self.status.setText("预览失败：" + message)

    def _finished(self):
        thread, self.thread = self.thread, None
        if thread:
            thread.deleteLater()
        if self.closing_result is not None:
            super().done(self.closing_result)
        elif self.pending:
            self._start_preview()

    def _scale(self):
        for label, pixmap in ((self.original_view, self.before), (self.result_view, self.after)):
            if not pixmap.isNull():
                label.setPixmap(pixmap.scaled(label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "original_view"):
            self._scale()

    def showEvent(self, event):
        super().showEvent(event)
        fit_initial_window(self)

    def done(self, result):
        if self.thread is not None:
            self.closing_result = result
            self.setEnabled(False)
        else:
            super().done(result)

    def closeEvent(self, event):
        if self.thread is not None:
            self.closing_result = QDialog.DialogCode.Rejected
            self.setEnabled(False)
            event.ignore()
        else:
            super().closeEvent(event)


def smoke_test():
    """Exercise preview and page composition in the packaged application."""
    import tempfile
    import time
    from pathlib import Path
    import pymupdf as fitz
    from PySide6.QtWidgets import QApplication
    from compressor import get_pdf_source_state
    from pdf_composer import compose_pdf

    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory(prefix="pdf-page-enhancement-") as directory:
        source, output = Path(directory) / "source.pdf", Path(directory) / "output.pdf"
        with fitz.open() as document:
            document.new_page(width=200, height=300).insert_text((30, 40), "Page to enhance")
            document.new_page(width=200, height=300).insert_text((30, 40), "Keep this page")
            document.save(source)
        ref = PageRef(source, 0)
        dialog = PageEnhancementDialog(ref, get_pdf_source_state(source))
        dialog.show()
        deadline = time.monotonic() + 20
        while dialog.after.isNull() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        ready = not dialog.after.isNull()
        settings = dialog.settings()
        dialog.reject()
        while dialog.thread is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        if not ready or dialog.thread is not None:
            return 21
        compose_pdf([PageRef(source, 0, settings), PageRef(source, 1)], output)
        with fitz.open(output) as result:
            return 0 if result.page_count == 2 and "Keep this page" in result[1].get_text() else 22
