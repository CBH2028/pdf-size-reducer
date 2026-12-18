"""Apple-inspired Qt 6 interface for the PDF size reducer."""

from __future__ import annotations

import os
import re
import sys
import threading
import math
import multiprocessing
import queue
import time
import tempfile
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QElapsedTimer,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor,
    QCloseEvent,
    QCursor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStyle,
    QStyleOptionButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from compressor import (
    CompressionCancelled,
    CompressionError,
    CompressionResult,
    MergeResult,
    NoCompressibleImagesError,
    PDFAsset,
    PDFSourceState,
    TargetTooSmallError,
    compress_pdf,
    format_bytes,
    get_pdf_source_state,
    iter_asset_thumbnails,
    list_pdf_assets,
    merge_pdfs,
    render_asset_image,
    _atomic_install,
)
from native_worker import find_native_worker
from dialog_window import fit_initial_window
from process_jobs import WorkerJob, gated_worker
from merge_ui import MergeDialog, inspect_merge_input
from pdf_composer import compose_pdf, render_page_png
from composer_ui import ComposerDialog
from graphics_export import (
    MANIFEST_NAME,
    GraphicsExportResult,
    export_pdf_graphics,
    install_graphics_export,
    suggest_graphics_export_directory,
)


APP_NAME = "PDF 定容压缩工具"
APP_VERSION = "3.14.0+scan"
ACCENT = "#007AFF"
ACCENT_HOVER = "#0069DB"
TEXT = "#18181B"
MUTED = "#71717A"
BACKGROUND = "#F3F4F8"
CARD = "#FFFFFF"
BORDER = "#E4E5EC"
SUCCESS = "#2E9B56"
ERROR = "#DC3545"


APP_STYLE = f"""
* {{
    font-family: "Segoe UI Variable", "Microsoft YaHei UI", "Segoe UI";
    color: {TEXT};
    outline: none;
}}
QMainWindow, QWidget#root {{
    background: {BACKGROUND};
}}
QFrame#topBar {{
    background: rgba(255, 255, 255, 245);
    border-bottom: 1px solid {BORDER};
}}
QLabel#appTitle {{
    font-size: 21px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#appSubtitle {{
    font-size: 12px;
    color: {MUTED};
}}
QLabel#versionPill {{
    color: {ACCENT};
    background: #F0EFFF;
    border-radius: 10px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 700;
}}
QFrame[card="true"] {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QLabel[step="true"] {{
    color: {ACCENT};
    font-size: 11px;
    font-weight: 700;
}}
QLabel[title="true"] {{
    color: {TEXT};
    font-size: 17px;
    font-weight: 700;
}}
QLabel[secondary="true"] {{
    color: {MUTED};
    font-size: 11px;
}}
QLabel#selectionInfo {{
    color: {ACCENT};
    background: #F3F2FF;
    border-radius: 9px;
    padding: 8px 10px;
    font-size: 10px;
    font-weight: 600;
}}
QPushButton {{
    min-height: 34px;
    padding: 0 14px;
    border-radius: 10px;
    border: 1px solid {BORDER};
    background: #F9F9FB;
    color: {TEXT};
    font-size: 11px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: #F0F0F4;
    border-color: #D1D1D6;
}}
QPushButton:pressed {{
    background: #E8E8ED;
}}
QPushButton:disabled {{
    color: #AEAEB2;
    background: #F5F5F7;
}}
QPushButton#primaryButton {{
    min-height: 46px;
    border: none;
    border-radius: 12px;
    background: {ACCENT};
    color: white;
    font-size: 13px;
    font-weight: 700;
}}
QPushButton#primaryButton:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primaryButton:pressed {{ background: #3F3DB8; }}
QPushButton#primaryButton:disabled {{ background: #C7C7E9; color: white; }}
QLineEdit, QComboBox {{
    min-height: 39px;
    border: 1px solid #D8D8DC;
    border-radius: 10px;
    background: #FAFAFC;
    padding: 0 12px;
    font-size: 12px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QComboBox:focus {{
    border: 2px solid {ACCENT};
    background: white;
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox QAbstractItemView {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    background: white;
    selection-background-color: #EEEDFF;
    selection-color: {TEXT};
    padding: 5px;
}}
QProgressBar {{
    height: 7px;
    border: none;
    border-radius: 3px;
    background: #ECECF0;
    text-align: center;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 3px;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 9px;
    margin: 4px 1px;
}}
QScrollBar::handle:vertical {{
    background: #C7C7CC;
    border-radius: 4px;
    min-height: 35px;
}}
QScrollBar::handle:vertical:hover {{ background: #AEAEB2; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QCheckBox {{
    spacing: 8px;
    font-size: 11px;
    font-weight: 600;
}}
QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border: 1px solid #C7C7CC;
    border-radius: 5px;
    background: white;
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    image: none;
}}
QFrame[assetCard="true"] {{
    background: white;
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame[assetCard="true"]:hover {{
    border: 1px solid #C9C7F7;
    background: #FEFEFF;
}}
QLabel#previewImage {{
    background: #F7F7F9;
    border: 1px solid #EFEFF1;
    border-radius: 10px;
}}
QLabel#typePill {{
    color: {ACCENT};
    background: #F0EFFF;
    border-radius: 8px;
    padding: 4px 7px;
    font-size: 8px;
    font-weight: 700;
}}
QLabel#sizePill {{
    color: {ACCENT};
    background: #F3F2FF;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 9px;
    font-weight: 600;
}}
QLabel#zoomHint {{ color: {MUTED}; font-size: 9px; }}
QFrame#readingGlass {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 rgba(248, 248, 255, 248),
        stop: 0.55 rgba(255, 255, 255, 252),
        stop: 1 rgba(244, 243, 255, 248)
    );
    border: 1px solid #E6E4FF;
    border-radius: 24px;
}}
QLabel#readingEyebrow {{
    color: {ACCENT};
    font-size: 10px;
    font-weight: 750;
    letter-spacing: 1px;
}}
QLabel#readingTitle {{
    color: {TEXT};
    font-size: 22px;
    font-weight: 750;
}}
QLabel#readingStage {{
    color: {TEXT};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#readingTip {{
    color: {MUTED};
    font-size: 10px;
}}
QLabel#readingMeta {{
    color: {SUCCESS};
    background: #EEF8F0;
    border-radius: 9px;
    padding: 6px 10px;
    font-size: 9px;
    font-weight: 650;
}}
QPushButton#scanCancelButton {{
    min-height: 31px;
    color: {MUTED};
    background: rgba(255, 255, 255, 185);
    border: 1px solid #DDDBF5;
    border-radius: 10px;
    padding: 0 16px;
}}
QPushButton#scanCancelButton:hover {{
    color: {ERROR};
    background: #FFF3F4;
    border-color: #F1C5CA;
}}
QPushButton#scanCancelButton:disabled {{
    color: #AEAEB2;
    background: #F4F4F7;
}}
QProgressBar#readingProgress {{
    height: 8px;
    border: none;
    border-radius: 4px;
    background: #EAE9F4;
}}
QProgressBar#readingProgress::chunk {{
    border-radius: 4px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #7D7AFF,
        stop: 0.52 #5E5CE6,
        stop: 1 #AF8BFF
    );
}}
QFrame#toast {{
    background: rgba(29, 29, 31, 238);
    border-radius: 13px;
}}
QFrame#toast QLabel {{ color: white; font-size: 11px; font-weight: 600; }}
QDialog {{ background: {BACKGROUND}; }}
QGraphicsView {{
    background: #EAEAEE;
    border: none;
    border-radius: 14px;
}}
"""

# The second layer deliberately contains only visual overrides.  Keeping the
# base rules above stable makes the interaction code easy to maintain while
# this layer provides the more refined commercial product surface.
APP_STYLE += f"""
* {{
    font-family: "Segoe UI Variable", "Microsoft YaHei UI", "Segoe UI";
}}
QMainWindow, QWidget#root {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #F7F7FB,
        stop: 0.46 #F3F4F8,
        stop: 1 #EEF1F8
    );
}}
QFrame#topBar {{
    background: rgba(255, 255, 255, 248);
    border-bottom: 1px solid #E8E8EF;
}}
QLabel#appTitle {{
    font-size: 20px;
    font-weight: 750;
    color: #151518;
}}
QLabel#appSubtitle {{
    font-size: 10px;
    color: #85858E;
}}
QFrame#privacyPill {{
    background: #F1F8F3;
    border: 1px solid #DDEFE2;
    border-radius: 14px;
}}
QLabel#privacyText {{
    color: #287A43;
    font-size: 10px;
    font-weight: 650;
}}
QLabel#privacyDot {{
    color: #2EAF5D;
    font-size: 12px;
}}
QLabel#versionPill, QLabel#countPill {{
    color: {ACCENT};
    background: #EFEEFF;
    border: 1px solid #E2E0FF;
    border-radius: 11px;
    padding: 6px 10px;
    font-size: 9px;
    font-weight: 750;
}}
QScrollArea#sidebarScroll {{
    background: transparent;
}}
QWidget#sidebarShell, QFrame#actionDock {{
    background: transparent;
}}
QScrollArea#sidebarScroll QScrollBar:vertical {{
    width: 6px;
    margin: 5px 0px;
}}
QScrollArea#sidebarScroll QScrollBar::handle:vertical {{
    background: rgba(142, 142, 147, 105);
    border-radius: 3px;
    min-height: 38px;
}}
QFrame[card="true"] {{
    background: rgba(255, 255, 255, 250);
    border: 1px solid #E5E6ED;
    border-radius: 20px;
}}
QFrame#previewPanel {{
    background: rgba(255, 255, 255, 252);
    border: 1px solid #E3E4EC;
    border-radius: 24px;
}}
QLabel#stepBadge {{
    min-width: 28px;
    max-width: 28px;
    min-height: 24px;
    max-height: 24px;
    color: {ACCENT};
    background: #EFEEFF;
    border: 1px solid #E0DEFF;
    border-radius: 8px;
    font-size: 9px;
    font-weight: 800;
}}
QLabel#cardTitle {{
    color: #27272A;
    font-size: 12px;
    font-weight: 720;
}}
QLabel#fieldValue {{
    color: #3F3F46;
    background: #F8F8FB;
    border: 1px solid #EEEFF4;
    border-radius: 10px;
    padding: 9px 11px;
    font-size: 10px;
}}
QLabel#statusLabel {{
    color: #27272A;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#selectionInfo {{
    color: #554DE5;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #F0EFFF,
        stop: 1 #F7F5FF
    );
    border: 1px solid #E5E2FF;
    border-radius: 11px;
    padding: 9px 11px;
    font-size: 9px;
    font-weight: 650;
}}
QLabel#safetyNote {{
    color: #777780;
    background: rgba(255, 255, 255, 145);
    border: 1px solid #E7E8EE;
    border-radius: 11px;
    padding: 8px 10px;
    font-size: 9px;
}}
QPushButton {{
    min-height: 36px;
    padding: 0 14px;
    border-radius: 11px;
    border: 1px solid #E0E1E8;
    background: #FAFAFC;
    color: #3F3F46;
    font-size: 10px;
    font-weight: 650;
}}
QPushButton:hover {{
    background: #F2F2F7;
    border-color: #D2D3DE;
    color: #202024;
}}
QPushButton:pressed {{
    background: #EAEAFA;
    border-color: #C8C6F5;
}}
QPushButton[quiet="true"] {{
    min-height: 30px;
    padding: 0 11px;
    border-radius: 9px;
    background: #F8F8FB;
    font-size: 9px;
}}
QPushButton#primaryButton {{
    min-height: 50px;
    border: 1px solid #554DE5;
    border-radius: 15px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #7770FF,
        stop: 0.5 #635BFF,
        stop: 1 #5149E8
    );
    color: white;
    font-size: 12px;
    font-weight: 760;
}}
QPushButton#primaryButton:hover {{
    border-color: #4D45D8;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #827CFF,
        stop: 0.5 #6A62FF,
        stop: 1 #554DEB
    );
}}
QPushButton#primaryButton:pressed {{ background: #4B43D4; }}
QPushButton#primaryButton:disabled {{
    color: rgba(255, 255, 255, 220);
    border-color: #C9C7EB;
    background: #C9C7EB;
}}
QLineEdit, QComboBox {{
    min-height: 42px;
    border: 1px solid #DDDEE6;
    border-radius: 12px;
    background: #F9F9FC;
    padding: 0 13px;
    color: #27272A;
    font-size: 11px;
    font-weight: 600;
}}
QLineEdit:hover, QComboBox:hover {{
    background: white;
    border-color: #CBCBD8;
}}
QLineEdit:focus, QComboBox:focus {{
    border: 2px solid #746DFF;
    background: white;
}}
QProgressBar {{
    height: 6px;
    border: none;
    border-radius: 3px;
    background: #ECECF2;
}}
QProgressBar::chunk {{
    border-radius: 3px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #7770FF,
        stop: 0.55 #635BFF,
        stop: 1 #9A7CFF
    );
}}
QFrame#segmentedControl {{
    background: #F3F3F7;
    border: 1px solid #E6E6ED;
    border-radius: 12px;
}}
QPushButton[segment="true"] {{
    min-height: 30px;
    padding: 0 13px;
    border: none;
    border-radius: 9px;
    background: transparent;
    color: #6E6E76;
    font-size: 9px;
}}
QPushButton[segment="true"]:hover {{
    background: white;
    color: {ACCENT};
}}
QFrame[assetCard="true"] {{
    background: #FFFFFF;
    border: 1px solid #E6E7EE;
    border-radius: 17px;
}}
QFrame[assetCard="true"]:hover {{
    background: #FEFEFF;
    border: 1px solid #BEBBFF;
}}
QLabel#previewImage {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1,
        stop: 0 #F8F9FC,
        stop: 1 #F3F4F8
    );
    border: 1px solid #ECECF2;
    border-radius: 13px;
}}
QLabel#typePill {{
    color: #625BE8;
    background: #F0EFFF;
    border: 1px solid #E3E1FF;
    border-radius: 8px;
    padding: 4px 7px;
    font-size: 7px;
    font-weight: 800;
}}
QLabel#sizePill {{
    color: #5952D7;
    background: #F2F1FF;
    border-radius: 9px;
    padding: 5px 8px;
    font-size: 8px;
    font-weight: 700;
}}
QLabel#zoomHint {{
    color: #777780;
    font-size: 8px;
    font-weight: 600;
}}
QFrame#emptyState {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #FFFFFF,
        stop: 1 #F7F6FF
    );
    border: 1px solid #E3E1FF;
    border-radius: 26px;
}}
QLabel#emptyEyebrow {{
    color: {ACCENT};
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 1px;
}}
QLabel#emptyTitle {{
    color: #202024;
    font-size: 19px;
    font-weight: 750;
}}
QLabel#emptyDropPill {{
    color: #5D56DF;
    background: #EFEEFF;
    border: 1px solid #E0DEFF;
    border-radius: 11px;
    padding: 8px 13px;
    font-size: 9px;
    font-weight: 700;
}}
QScrollBar:vertical {{ width: 8px; margin: 4px 1px; }}
QScrollBar::handle:vertical {{
    background: rgba(142, 142, 147, 135);
    border-radius: 4px;
    min-height: 42px;
}}
QFrame#readingGlass {{
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 rgba(250, 250, 255, 252),
        stop: 0.52 rgba(255, 255, 255, 255),
        stop: 1 rgba(243, 242, 255, 252)
    );
    border: 1px solid #E1DFFF;
    border-radius: 28px;
}}
QDialog {{ background: #F5F6FA; }}
QGraphicsView {{
    background: #E9EBF2;
    border: 1px solid #E0E1E8;
    border-radius: 18px;
}}
"""

# A restrained desktop surface: content and controls remain visually distinct.
APP_STYLE += f"""
QMainWindow, QWidget#root {{ background: #F5F5F7; }}
QFrame#topBar {{ background: #FAFAFB; border-bottom: 1px solid #DCDCE0; }}
QLabel#appTitle {{ font-size: 17px; font-weight: 650; color: #1D1D1F; }}
QLabel#appSubtitle {{ font-size: 10px; color: #6E6E73; }}
QFrame#privacyPill {{ background: transparent; border: none; }}
QLabel#privacyText {{ color: #6E6E73; font-size: 10px; font-weight: 500; }}
QLabel#privacyDot {{ color: #34A853; }}
QFrame[card="true"] {{ background: #FFFFFF; border: 1px solid #E2E2E5; border-radius: 12px; }}
QFrame#previewPanel {{ background: #FFFFFF; border: 1px solid #DCDCE0; border-radius: 12px; }}
QLabel#stepBadge {{ min-width: 22px; max-width: 22px; min-height: 22px; max-height: 22px; color: #0069DB; background: #E8F2FF; border: none; border-radius: 11px; font-size: 9px; font-weight: 700; }}
QLabel#cardTitle {{ font-size: 12px; font-weight: 650; color: #1D1D1F; }}
QLabel#fieldValue {{ background: transparent; border: none; padding: 2px 0; color: #6E6E73; font-size: 11px; }}
QLabel#selectionInfo {{ background: transparent; border: none; padding: 2px 0; color: #6E6E73; font-size: 10px; font-weight: 500; }}
QLabel#safetyNote {{ background: transparent; border: none; padding: 3px 0; color: #6E6E73; font-size: 10px; }}
QPushButton {{ background: #FFFFFF; color: #1D1D1F; border: 1px solid #D0D0D5; border-radius: 7px; min-height: 30px; font-size: 11px; font-weight: 500; }}
QPushButton:hover {{ background: #F4F4F6; border-color: #B9BAC0; }}
QPushButton:pressed {{ background: #E8E8ED; }}
QPushButton:focus {{ border: 2px solid #007AFF; }}
QPushButton[quiet="true"] {{ background: #FFFFFF; border: 1px solid #D0D0D5; border-radius: 7px; font-size: 10px; }}
QPushButton#primaryButton {{ background: #007AFF; border: 1px solid #0071E8; border-radius: 8px; min-height: 38px; color: white; font-size: 12px; font-weight: 650; }}
QPushButton#primaryButton:hover {{ background: #0069DB; }}
QPushButton#primaryButton:disabled {{ background: #C4D7EE; border-color: #C4D7EE; color: #FFFFFF; }}
QLineEdit, QComboBox {{ background: #FFFFFF; border: 1px solid #CFCFD4; border-radius: 7px; min-height: 34px; font-size: 11px; font-weight: 500; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid #007AFF; }}
QProgressBar::chunk {{ background: #007AFF; border-radius: 3px; }}
QFrame#segmentedControl {{ background: #ECECEF; border: none; border-radius: 8px; }}
QPushButton[segment="true"] {{ background: transparent; border: none; border-radius: 6px; font-size: 10px; }}
QPushButton[segment="true"]:hover {{ background: #FFFFFF; color: #007AFF; }}
QLabel#countPill {{ color: #6E6E73; background: #F2F2F4; border: none; border-radius: 8px; font-size: 10px; }}
QFrame[assetCard="true"] {{ background: #FFFFFF; border: 1px solid #E1E1E5; border-radius: 10px; }}
QFrame[assetCard="true"]:hover {{ border: 1px solid #A9CAEF; }}
QLabel#previewImage {{ background: #F5F5F7; border: 1px solid #EAEAED; border-radius: 8px; }}
QLabel#typePill, QLabel#sizePill {{ background: #EDF4FC; border: none; color: #0069DB; font-size: 9px; }}
QFrame#emptyState {{ background: transparent; border: none; }}
QLabel#emptyEyebrow {{ color: #6E6E73; font-size: 10px; font-weight: 600; }}
QLabel#emptyTitle {{ color: #1D1D1F; font-size: 18px; font-weight: 650; }}
QLabel#emptyDropPill {{ background: #F2F2F4; border: none; color: #6E6E73; font-size: 10px; font-weight: 500; }}
QTabWidget#responsiveTabs::pane {{ border: none; }}
QTabWidget#responsiveTabs QTabBar::tab {{ background: #E8E8ED; border: none; padding: 7px 16px; color: #6E6E73; }}
QTabWidget#responsiveTabs QTabBar::tab:selected {{ background: #FFFFFF; color: #1D1D1F; }}
QDialog {{ background: #F5F5F7; }}
"""


def make_app_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    glow = QRadialGradient(24, 18, 72)
    glow.setColorAt(0.0, QColor("#8F89FF"))
    glow.setColorAt(0.56, QColor(ACCENT))
    glow.setColorAt(1.0, QColor("#4941CF"))
    painter.setBrush(glow)
    painter.drawRoundedRect(QRectF(3, 3, 58, 58), 17, 17)

    painter.setBrush(QColor(255, 255, 255, 248))
    painter.drawRoundedRect(QRectF(19, 14, 27, 36), 5, 5)
    fold = QPainterPath()
    fold.moveTo(37, 14)
    fold.lineTo(46, 23)
    fold.lineTo(37, 23)
    fold.closeSubpath()
    painter.setBrush(QColor("#DCD9FF"))
    painter.drawPath(fold)
    line_pen = QPen(QColor(99, 91, 255, 205), 2.2)
    line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(line_pen)
    painter.drawLine(QPoint(25, 30), QPoint(40, 30))
    painter.drawLine(QPoint(25, 36), QPoint(40, 36))
    painter.drawLine(QPoint(25, 42), QPoint(35, 42))
    painter.end()
    return QIcon(pixmap)


class AnimatedStartupSplash(QWidget):
    """Frameless animated handoff after the bootloader's early splash."""

    WIDTH = 720
    HEIGHT = 420

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self._scale_factor = 1.0
        self.setWindowTitle(f"{APP_NAME} 正在启动")
        self.status_text = "正在初始化界面"
        self._icon_pixmap = make_app_icon().pixmap(70, 70)
        self._phase = 0
        self._clock = QElapsedTimer()
        self._fade = None
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._advance)

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self._scale_factor = min(1.0, available.width() / self.WIDTH, available.height() / self.HEIGHT)
            self.setFixedSize(max(1, int(self.WIDTH * self._scale_factor)), max(1, int(self.HEIGHT * self._scale_factor)))
            self.move(
                available.center().x() - self.width() // 2,
                available.center().y() - self.height() // 2,
            )
        self._clock.start()
        self._timer.start()
        super().showEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        super().closeEvent(event)

    def set_status(self, message: str) -> None:
        self.status_text = message
        self.update()

    def finish(self, window: QWidget) -> None:
        window.show()
        window.raise_()
        window.activateWindow()
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(200)
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self.close)
        self._fade.finished.connect(self.deleteLater)
        self._fade.start()

    def _advance(self) -> None:
        # Elapsed time keeps the motion steady even when a frame is delayed.
        self._phase = self._clock.elapsed() // 16
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(self._scale_factor, self._scale_factor)

        shadow = QRectF(18, 22, self.WIDTH - 36, self.HEIGHT - 38)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(29, 29, 31, 24))
        painter.drawRoundedRect(shadow.translated(0, 7), 30, 30)

        card = QRectF(18, 15, self.WIDTH - 36, self.HEIGHT - 38)
        background = QLinearGradient(card.topLeft(), card.bottomRight())
        background.setColorAt(0.0, QColor("#FFFFFF"))
        background.setColorAt(0.52, QColor("#FAFBFD"))
        background.setColorAt(1.0, QColor("#F0F5FC"))
        painter.setBrush(background)
        painter.setPen(QPen(QColor("#DFE5ED"), 1))
        painter.drawRoundedRect(card, 30, 30)

        # The mark opens into three sheets and folds back into the app icon.
        # A cosine curve keeps velocity continuous at both ends of each cycle.
        seconds = self._phase * 0.016
        spread = (1.0 - math.cos(seconds * 2 * math.pi / 1.8)) / 2
        center_x, center_y = self.WIDTH / 2, 119
        halo = QRadialGradient(center_x, center_y, 122)
        halo.setColorAt(0, QColor(0, 122, 255, 30))
        halo.setColorAt(0.6, QColor(63, 149, 255, 12))
        halo.setColorAt(1, QColor(0, 122, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QRectF(center_x - 125, center_y - 100, 250, 200))

        painter.setBrush(QColor(32, 74, 132, round(14 + 10 * spread)))
        painter.drawEllipse(QRectF(center_x - 48 - 35 * spread, 175, 96 + 70 * spread, 10))

        for direction in (-1, 1, 0):
            painter.save()
            painter.setOpacity(spread ** .55)
            x = center_x + direction * 68 * spread
            y = center_y + abs(direction) * 6 * spread
            painter.translate(x, y)
            painter.rotate(direction * 26 * spread)
            width, height = 59 + 12 * spread, 70 + 18 * spread
            sheet = QRectF(-width / 2, -height / 2, width, height)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(25, 70, 130, 30))
            painter.drawRoundedRect(sheet.translated(0, 4), 9, 9)
            paper = QLinearGradient(sheet.topLeft(), sheet.bottomRight())
            paper.setColorAt(0, QColor("#FFFFFF"))
            paper.setColorAt(1, QColor("#E7F2FF") if direction else QColor("#F6FAFF"))
            painter.setBrush(paper)
            painter.setPen(QPen(QColor("#AFCFF4"), 1.2))
            painter.drawRoundedRect(sheet, 9, 9)
            ink = QPen(QColor(0, 122, 255, 160 if direction == 0 else 105), 2.8)
            ink.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(ink)
            for offset, length in ((-10, 28), (0, 28), (10, 18)):
                painter.drawLine(QPoint(-15, offset), QPoint(-15 + length, offset))
            painter.restore()

        painter.save()
        painter.setOpacity((1.0 - spread) ** 1.4)
        icon_size = 70 + 12 * spread
        painter.drawPixmap(QRectF(center_x - icon_size / 2, center_y - icon_size / 2, icon_size, icon_size),
                           self._icon_pixmap, QRectF(self._icon_pixmap.rect()))
        painter.restore()

        for index in range(6):
            angle = seconds * 1.5 + index * math.pi / 3
            radius = 55 + 52 * spread
            x = center_x + math.cos(angle) * radius
            y = center_y + math.sin(angle) * radius * .48
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 122, 255, round(110 * spread)))
            painter.drawEllipse(QRectF(x - 2, y - 2, 4, 4))

        painter.setPen(QColor("#19191F"))
        title_font = QFont("Segoe UI Variable")
        title_font.setPixelSize(27)
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.drawText(
            QRectF(40, 205, self.WIDTH - 80, 40),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            "PDF Size Reducer",
        )

        painter.setPen(QColor("#777382"))
        subtitle_font = QFont("Segoe UI Variable")
        subtitle_font.setPixelSize(13)
        painter.setFont(subtitle_font)
        painter.drawText(
            QRectF(40, 246, self.WIDTH - 80, 28),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            "安全合并 · 智能压缩 · 高清图导出",
        )

        track = QRectF(91, 302, self.WIDTH - 182, 6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#E5E9EF"))
        painter.drawRoundedRect(track, 3, 3)
        shimmer_width = 120
        travel = track.width() + shimmer_width
        shimmer_x = track.x() - shimmer_width + (self._phase * 3.5) % travel
        shimmer = QLinearGradient(shimmer_x, 0, shimmer_x + shimmer_width, 0)
        shimmer.setColorAt(0.0, QColor(0, 122, 255, 0))
        shimmer.setColorAt(0.5, QColor(0, 122, 255, 220))
        shimmer.setColorAt(1.0, QColor(0, 122, 255, 0))
        painter.save()
        painter.setClipRect(track)
        painter.setBrush(shimmer)
        painter.drawRoundedRect(
            QRectF(shimmer_x, track.y(), shimmer_width, track.height()), 3, 3
        )
        painter.restore()

        dots = "." * ((self._phase // 16) % 4)
        painter.setPen(QColor("#0069DB"))
        status_font = QFont("Microsoft YaHei UI")
        status_font.setPixelSize(12)
        status_font.setWeight(QFont.Weight.Medium)
        painter.setFont(status_font)
        painter.drawText(
            QRectF(50, 327, self.WIDTH - 100, 30),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            f"{self.status_text}{dots}",
        )

        painter.setPen(QColor("#AAA7B6"))
        footer_font = QFont("Segoe UI Variable")
        footer_font.setPixelSize(10)
        painter.setFont(footer_font)
        painter.drawText(
            QRectF(50, 368, self.WIDTH - 100, 22),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            f"VERSION {APP_VERSION}  ·  100% LOCAL PROCESSING",
        )
        painter.end()


def add_shadow(widget: QWidget, blur: int = 24, y_offset: int = 6) -> None:
    if widget.property("card") or widget.objectName() == "emptyState":
        return
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y_offset)
    shadow.setColor(QColor(0, 0, 0, 22))
    widget.setGraphicsEffect(shadow)


class SmoothScrollArea(QScrollArea):
    """Wheel scrolling with momentum-like easing and touchpad support."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scroll_target = 0
        self._scroll_animation = QPropertyAnimation(
            self.verticalScrollBar(), b"value", self
        )
        self._scroll_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(event)
            return
        pixel_delta = event.pixelDelta().y()
        angle_delta = event.angleDelta().y()
        if pixel_delta:
            distance = pixel_delta * 1.35
        elif angle_delta:
            distance = angle_delta / 120.0 * 112
        else:
            super().wheelEvent(event)
            return

        bar = self.verticalScrollBar()
        if self._scroll_animation.state() != QAbstractAnimation.State.Running:
            self._scroll_target = bar.value()
        self._scroll_target = max(
            bar.minimum(),
            min(bar.maximum(), int(self._scroll_target - distance)),
        )
        travel = abs(self._scroll_target - bar.value())
        self._scroll_animation.stop()
        self._scroll_animation.setDuration(max(160, min(340, 170 + travel // 3)))
        self._scroll_animation.setStartValue(bar.value())
        self._scroll_animation.setEndValue(self._scroll_target)
        self._scroll_animation.start()
        event.accept()


class PremiumButton(QPushButton):
    """Primary action with a restrained animated glow."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("primaryButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(18)
        self._shadow.setOffset(0, 6)
        self._shadow.setColor(QColor(0, 0, 0, 0))
        self.setGraphicsEffect(self._shadow)
        self._glow_animation = QPropertyAnimation(
            self._shadow, b"blurRadius", self
        )
        self._glow_animation.setDuration(190)
        self._glow_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _animate_glow(self, radius: float) -> None:
        self._glow_animation.stop()
        self._glow_animation.setStartValue(self._shadow.blurRadius())
        self._glow_animation.setEndValue(radius)
        self._glow_animation.start()

    def enterEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._animate_glow(30)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._animate_glow(18)
        super().leaveEvent(event)


class StatusIndicator(QWidget):
    """Compact status light with a subtle pulse while work is active."""

    _COLORS = {
        "idle": QColor("#A1A1AA"),
        "working": QColor(ACCENT),
        "ready": QColor("#3BAA62"),
        "success": QColor("#2E9B56"),
        "error": QColor(ERROR),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self._state = "idle"
        self._phase = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(32)
        self._pulse_timer.timeout.connect(self._tick)

    def set_state(self, state: str) -> None:
        self._state = state if state in self._COLORS else "idle"
        self._phase = 0.0
        if self._state == "working":
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
        self.update()

    def _tick(self) -> None:
        self._phase += 0.12
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self._COLORS[self._state]
        if self._state == "working":
            breath = (math.sin(self._phase) + 1.0) / 2.0
            halo = QColor(color)
            halo.setAlpha(int(28 + breath * 35))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            radius = 7.0 + breath * 1.6
            painter.drawEllipse(
                QRectF(9 - radius, 9 - radius, radius * 2, radius * 2)
            )
        painter.setPen(QPen(QColor(255, 255, 255, 220), 1.2))
        painter.setBrush(color)
        painter.drawEllipse(QRectF(5, 5, 8, 8))
        painter.end()


class AnimatedProgressBar(QProgressBar):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTextVisible(False)
        self._animation = QPropertyAnimation(self, b"value", self)
        self._animation.setDuration(320)
        self._animation.setEasingCurve(QEasingCurve.Type.OutQuart)

    def set_smooth_value(self, value: int) -> None:
        self._animation.stop()
        self._animation.setStartValue(self.value())
        self._animation.setEndValue(max(0, min(100, value)))
        self._animation.start()


class WarmLoadingOrb(QWidget):
    """A calm, playful loading mark drawn at a smooth 60 FPS."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(126, 126)
        self._clock = QElapsedTimer()
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.start()

    def start(self) -> None:
        self._clock.restart()
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self._phase = self._clock.elapsed() / 1000.0
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center_x = self.width() / 2
        center_y = self.height() / 2
        breath = (math.sin(self._phase * 2.25) + 1.0) / 2.0

        # A soft breathing halo keeps the mark alive without looking busy.
        for index in range(4, 0, -1):
            radius = 31 + index * 6 + breath * 3
            alpha = max(5, 24 - index * 4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(94, 92, 230, alpha))
            painter.drawEllipse(
                QRectF(
                    center_x - radius,
                    center_y - radius,
                    radius * 2,
                    radius * 2,
                )
            )

        orbit_rect = QRectF(center_x - 45, center_y - 45, 90, 90)
        orbit_pen = QPen(QColor(94, 92, 230, 48), 1.5)
        orbit_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(orbit_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        start_angle = int((-self._phase * 48) % 360 * 16)
        painter.drawArc(orbit_rect, start_angle, 212 * 16)

        # Three unequal satellites make the motion feel organic rather than mechanical.
        satellites = (
            (0.0, 45.0, 4.2, QColor(94, 92, 230)),
            (2.25, 38.0, 3.2, QColor(175, 139, 255)),
            (4.35, 49.0, 2.7, QColor(82, 196, 255)),
        )
        for offset, radius, dot_size, color in satellites:
            angle = self._phase * (1.35 + radius / 155.0) + offset
            x = center_x + math.cos(angle) * radius
            y = center_y + math.sin(angle) * radius
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QRectF(x - dot_size, y - dot_size, dot_size * 2, dot_size * 2))

        tile_rect = QRectF(center_x - 25, center_y - 25, 50, 50)
        tile_gradient = QRadialGradient(center_x - 8, center_y - 10, 56)
        tile_gradient.setColorAt(0.0, QColor("#8583FF"))
        tile_gradient.setColorAt(1.0, QColor(ACCENT))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(tile_gradient)
        painter.drawRoundedRect(tile_rect, 15, 15)

        # A tiny paper glyph keeps the animation related to the task.
        paper = QRectF(center_x - 10, center_y - 13, 20, 26)
        painter.setBrush(QColor(255, 255, 255, 245))
        painter.drawRoundedRect(paper, 3.2, 3.2)
        line_pen = QPen(QColor(94, 92, 230, 180), 1.6)
        line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(line_pen)
        for line_y, width in ((center_y - 5, 11), (center_y, 13), (center_y + 5, 8)):
            painter.drawLine(
                QPoint(int(center_x - 6), int(line_y)),
                QPoint(int(center_x - 6 + width), int(line_y)),
            )
        painter.end()


class ReadingPanel(QWidget):
    """Friendly, truthful progress feedback while a PDF is being inspected."""

    cancel_requested = Signal()

    _TIPS = (
        "我在分辨文字、位图和矢量线条，页面本身不会被改动。",
        "正在把分散的图形对象重新理解为完整 Figure。",
        "稍后可以逐张预览，再决定哪些内容需要压缩。",
        "复杂文档会多花一点时间，但窗口仍然可以正常操作。",
    )

    def __init__(self, file_name: str, file_size: str) -> None:
        super().__init__()
        self.setMinimumHeight(470)
        self._tip_index = 0
        self._tip_animation: QPropertyAnimation | None = None
        self._elapsed_clock = QElapsedTimer()
        self._elapsed_clock.start()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 30, 36, 30)
        outer.addStretch(1)

        glass = QFrame()
        glass.setObjectName("readingGlass")
        glass.setMaximumWidth(570)
        glass.setMinimumWidth(430)
        add_shadow(glass, 34, 8)
        content = QVBoxLayout(glass)
        content.setContentsMargins(40, 28, 40, 28)
        content.setSpacing(10)

        self.orb = WarmLoadingOrb()
        content.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignHCenter)
        self.eyebrow = QLabel("正在打开 · 2%")
        self.eyebrow.setObjectName("readingEyebrow")
        self.eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self.eyebrow)
        title = QLabel("正在读懂这份 PDF")
        title.setObjectName("readingTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(title)
        file_label = QLabel(f"{file_name}  ·  {file_size}")
        file_label.setProperty("secondary", True)
        file_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        file_label.setWordWrap(True)
        content.addWidget(file_label)
        content.addSpacing(8)

        self.progress = AnimatedProgressBar()
        self.progress.setObjectName("readingProgress")
        self.progress.setRange(0, 100)
        self.progress.setValue(2)
        content.addWidget(self.progress)
        self.stage = QLabel("正在验证 PDF 并读取目录…")
        self.stage.setObjectName("readingStage")
        self.stage.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stage.setWordWrap(True)
        content.addWidget(self.stage)

        self.tip = QLabel(self._TIPS[0])
        self.tip.setObjectName("readingTip")
        self.tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tip.setWordWrap(True)
        self._tip_opacity = QGraphicsOpacityEffect(self.tip)
        self.tip.setGraphicsEffect(self._tip_opacity)
        content.addWidget(self.tip)

        self.meta = QLabel("已用 0.0 秒  ·  界面响应正常")
        self.meta.setObjectName("readingMeta")
        self.meta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self.meta, 0, Qt.AlignmentFlag.AlignHCenter)

        self.cancel_button = QPushButton("停止读取")
        self.cancel_button.setObjectName("scanCancelButton")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.clicked.connect(
            lambda _checked=False: self.cancel_requested.emit()
        )
        content.addWidget(
            self.cancel_button, 0, Qt.AlignmentFlag.AlignHCenter
        )

        outer.addWidget(glass, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)
        self._tip_timer = QTimer(self)
        self._tip_timer.setInterval(2600)
        self._tip_timer.timeout.connect(self._change_tip)
        self._tip_timer.start()
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(200)
        self._elapsed_timer.timeout.connect(self._update_elapsed)
        self._elapsed_timer.start()

    def update_progress(self, value: int, message: str) -> None:
        value = max(self.progress.value(), max(0, min(100, value)))
        self.progress.set_smooth_value(value)
        self.eyebrow.setText(f"正在分析 · {value}%")
        self.stage.setText(message)

    def complete(self, asset_count: int) -> None:
        self.progress.set_smooth_value(100)
        self.eyebrow.setText("分析完成 · 100%")
        self.stage.setText(f"找到了 {asset_count} 个可预览图形，正在为你铺开…")
        self.meta.setText(
            f"读取用时 {self._elapsed_seconds():.1f} 秒  ·  即将显示预览"
        )
        self.cancel_button.setText("读取完成")
        self.cancel_button.setEnabled(False)
        self._tip_timer.stop()
        self._elapsed_timer.stop()

    def mark_cancelling(self) -> None:
        self.stage.setText("正在停在一个安全的位置…")
        self.meta.setText("取消请求已收到  ·  不会生成或修改文件")
        self.cancel_button.setText("正在停止…")
        self.cancel_button.setEnabled(False)

    def stop(self) -> None:
        self.orb.stop()
        self._tip_timer.stop()
        self._elapsed_timer.stop()
        if self._tip_animation:
            self._tip_animation.stop()

    def _elapsed_seconds(self) -> float:
        return max(0, self._elapsed_clock.elapsed()) / 1000.0

    def _update_elapsed(self) -> None:
        self.meta.setText(
            f"已用 {self._elapsed_seconds():.1f} 秒  ·  界面响应正常"
        )

    def _change_tip(self) -> None:
        self._tip_animation = QPropertyAnimation(
            self._tip_opacity, b"opacity", self
        )
        self._tip_animation.setDuration(220)
        self._tip_animation.setStartValue(self._tip_opacity.opacity())
        self._tip_animation.setEndValue(0.0)
        self._tip_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def reveal_next() -> None:
            self._tip_index = (self._tip_index + 1) % len(self._TIPS)
            self.tip.setText(self._TIPS[self._tip_index])
            fade_in = QPropertyAnimation(self._tip_opacity, b"opacity", self)
            fade_in.setDuration(280)
            fade_in.setStartValue(0.0)
            fade_in.setEndValue(1.0)
            fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._tip_animation = fade_in
            fade_in.start()

        self._tip_animation.finished.connect(reveal_next)
        self._tip_animation.start()


class ClickableLabel(QLabel):
    clicked = Signal()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class SmoothCheckBox(QCheckBox):
    """QSS-styled checkbox with a crisp high-DPI check mark."""

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().paintEvent(event)
        if not self.isChecked():
            return
        option = QStyleOptionButton()
        self.initStyleOption(option)
        indicator = self.style().subElementRect(
            QStyle.SubElement.SE_CheckBoxIndicator, option, self
        )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = painter.pen()
        pen.setColor(QColor("white"))
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(
            QPoint(indicator.left() + 4, indicator.center().y()),
            QPoint(indicator.left() + 7, indicator.bottom() - 4),
        )
        painter.drawLine(
            QPoint(indicator.left() + 7, indicator.bottom() - 4),
            QPoint(indicator.right() - 3, indicator.top() + 4),
        )
        painter.end()


class AssetCard(QFrame):
    preview_requested = Signal(object)
    selection_changed = Signal(str, bool)

    def __init__(self, asset: PDFAsset, selected: bool = True) -> None:
        super().__init__()
        self.asset = asset
        self._source_pixmap: QPixmap | None = None
        self._hover_shadow: QGraphicsDropShadowEffect | None = None
        self._hover_animation: QPropertyAnimation | None = None
        self.setProperty("assetCard", True)
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 13, 13, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.checkbox = SmoothCheckBox(asset.display_name)
        self.checkbox.setChecked(selected)
        self.checkbox.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.checkbox.stateChanged.connect(self._selection_changed)
        header.addWidget(self.checkbox, 1)
        type_label = QLabel("FIGURE" if asset.kind == "figure" else "IMAGE")
        type_label.setObjectName("typePill")
        header.addWidget(type_label, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(header)

        self.preview = ClickableLabel("正在生成全景预览…")
        self.preview.setObjectName("previewImage")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(166)
        self.preview.setMaximumHeight(186)
        self.preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.preview.clicked.connect(lambda: self.preview_requested.emit(self.asset))
        layout.addWidget(self.preview)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        size_label = QLabel(asset.storage_label)
        size_label.setObjectName("sizePill")
        footer.addWidget(size_label)
        footer.addStretch(1)
        zoom = QLabel("点击放大  ↗")
        zoom.setObjectName("zoomHint")
        zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        zoom.mousePressEvent = lambda _event: self.preview_requested.emit(  # type: ignore[method-assign]
            self.asset
        )
        footer.addWidget(zoom)
        layout.addLayout(footer)

    def _selection_changed(self, state: int) -> None:
        self.selection_changed.emit(
            self.asset.key, state == Qt.CheckState.Checked.value
        )

    def set_selected(self, selected: bool) -> None:
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(selected)
        self.checkbox.blockSignals(False)

    def set_thumbnail(self, data: bytes) -> None:
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self.preview.setText("预览加载失败")
            return
        self._source_pixmap = pixmap
        self._update_preview_pixmap()

    def set_thumbnail_error(self, message: str) -> None:
        self.preview.setText(f"预览失败\n{message}")
        self.preview.setStyleSheet(f"color: {ERROR};")

    def _update_preview_pixmap(self) -> None:
        if not self._source_pixmap:
            return
        target = QSize(max(100, self.preview.width() - 12), 166)
        self.preview.setPixmap(
            self._source_pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._update_preview_pixmap()

    def enterEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        # The fade-in effect owns the graphics-effect slot briefly.  Hover
        # feedback begins after that transition instead of interrupting it.
        if self.graphicsEffect() is None:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(10)
            shadow.setOffset(0, 3)
            shadow.setColor(QColor(65, 58, 170, 34))
            self.setGraphicsEffect(shadow)
            animation = QPropertyAnimation(shadow, b"blurRadius", self)
            animation.setDuration(180)
            animation.setStartValue(10)
            animation.setEndValue(24)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._hover_shadow = shadow
            self._hover_animation = animation
            animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        shadow = self._hover_shadow
        if shadow is not None and self.graphicsEffect() is shadow:
            animation = QPropertyAnimation(shadow, b"blurRadius", self)
            animation.setDuration(150)
            animation.setStartValue(shadow.blurRadius())
            animation.setEndValue(8)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)

            def clear_shadow() -> None:
                if self.graphicsEffect() is shadow:
                    self.setGraphicsEffect(None)
                self._hover_shadow = None
                self._hover_animation = None

            animation.finished.connect(clear_shadow)
            self._hover_animation = animation
            animation.start()
        super().leaveEvent(event)


def _asset_scan_process(
    path: str,
    result_queue,
    cancel_event,
) -> None:
    """Inspect a PDF outside the GUI process so dense pages cannot hold its GIL."""
    try:
        state_before = get_pdf_source_state(path)
        assets, page_count = list_pdf_assets(
            Path(path),
            progress_callback=lambda value, message: result_queue.put(
                ("progress", value, message)
            ),
            cancel_event=cancel_event,
        )
        if get_pdf_source_state(path) != state_before:
            raise CompressionError(
                "源 PDF 在扫描期间发生变化，请重新加载后再试。"
            )
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        result_queue.put(("completed", assets, page_count, state_before))


class AssetScanWorker(QObject):
    progress = Signal(int, int, str)
    completed = Signal(int, object, object, int, object)
    failed = Signal(int, object, str)
    cancelled = Signal(int, object)

    def __init__(self, path: Path, generation: int) -> None:
        super().__init__()
        self.path = path
        self.generation = generation
        self.cancel_event = threading.Event()
        self._process_cancel_event = None

    def cancel(self) -> None:
        self.cancel_event.set()
        if self._process_cancel_event is not None:
            self._process_cancel_event.set()

    @Slot()
    def run(self) -> None:
        context = multiprocessing.get_context("spawn")
        result_queue = context.Queue()
        process_cancel_event = context.Event()
        self._process_cancel_event = process_cancel_event
        process = context.Process(
            target=_asset_scan_process,
            args=(str(self.path), result_queue, process_cancel_event),
            name="PDFAssetScanner",
            daemon=True,
        )
        started = False
        terminal_received = False
        cancel_started: float | None = None
        process_exited_at: float | None = None
        try:
            if self.cancel_event.is_set():
                self.cancelled.emit(self.generation, self.path)
                return
            process.start()
            started = True
            while not terminal_received:
                if self.cancel_event.is_set():
                    process_cancel_event.set()
                    if cancel_started is None:
                        cancel_started = time.monotonic()
                    elif process.is_alive() and time.monotonic() - cancel_started > 1:
                        process.terminate()
                        self.cancelled.emit(self.generation, self.path)
                        terminal_received = True
                        break
                try:
                    message = result_queue.get(timeout=0.05)
                except queue.Empty:
                    if not process.is_alive():
                        if process_exited_at is None:
                            process_exited_at = time.monotonic()
                        elif time.monotonic() - process_exited_at > 0.5:
                            if self.cancel_event.is_set():
                                self.cancelled.emit(self.generation, self.path)
                            else:
                                self.failed.emit(
                                    self.generation,
                                    self.path,
                                    "PDF 扫描进程意外结束。",
                                )
                            terminal_received = True
                    else:
                        process_exited_at = None
                    continue

                kind, *payload = message
                if kind == "progress":
                    value, text = payload
                    self.progress.emit(self.generation, int(value), str(text))
                elif kind == "completed":
                    assets, page_count, source_state = payload
                    self.completed.emit(
                        self.generation,
                        self.path,
                        assets,
                        int(page_count),
                        source_state,
                    )
                    terminal_received = True
                elif kind == "cancelled":
                    self.cancelled.emit(self.generation, self.path)
                    terminal_received = True
                elif kind == "failed":
                    self.failed.emit(
                        self.generation, self.path, str(payload[0])
                    )
                    terminal_received = True
        except Exception as exc:
            self.failed.emit(self.generation, self.path, f"无法完成 PDF 扫描：{exc}")
        finally:
            process_cancel_event.set()
            if process.is_alive():
                process.join(timeout=1.0)
            if process.is_alive():
                process.terminate()
            if started:
                process.join(timeout=1.0)
            if not process.is_alive():
                process.close()
            result_queue.close()
            result_queue.join_thread()
            self._process_cancel_event = None


def _thumbnail_process(
    path: str,
    indexed_assets: list[tuple[int, PDFAsset]],
    worker_number: int,
    result_queue,
    cancel_event,
) -> None:
    """Render one partition while keeping a single PDF document open."""
    delivered = set()
    try:
        for index, data, error_message in iter_asset_thumbnails(
            Path(path),
            indexed_assets,
            size=(360, 190),
            cancel_event=cancel_event,
        ):
            if error_message is not None:
                result_queue.put(("ready_error", index, error_message))
            else:
                result_queue.put(("ready", index, data))
            delivered.add(index)
    except Exception as exc:
        for index, _asset in indexed_assets:
            if index not in delivered:
                result_queue.put(("ready_error", index, str(exc)))
    finally:
        result_queue.put(("worker_done", worker_number))


def _thumbnail_worker_count(task_count: int) -> int:
    """Return a conservative, bounded number of persistent render workers."""
    if task_count <= 0:
        return 0
    configured = os.environ.get("PDF_SIZE_REDUCER_WORKERS", "").strip()
    if configured.isdigit():
        return max(1, min(task_count, 4, int(configured)))
    cpu_count = os.cpu_count() or 2
    return max(1, min(task_count, 4, max(2, cpu_count // 2)))


class ThumbnailWorker(QObject):
    ready = Signal(int, int, object)
    done = Signal(int)

    def __init__(
        self, path: Path, assets: list[PDFAsset], generation: int
    ) -> None:
        super().__init__()
        self.path = path
        self.assets = assets
        self.generation = generation
        self.cancel_event = threading.Event()
        self._process_cancel_event = None

    def cancel(self) -> None:
        self.cancel_event.set()
        if self._process_cancel_event is not None:
            self._process_cancel_event.set()

    @Slot()
    def run(self) -> None:
        context = multiprocessing.get_context("spawn")
        result_queue = context.Queue()
        process_cancel_event = context.Event()
        self._process_cancel_event = process_cancel_event
        worker_count = _thumbnail_worker_count(len(self.assets))
        if worker_count == 0:
            result_queue.close()
            result_queue.join_thread()
            self._process_cancel_event = None
            self.done.emit(self.generation)
            return
        indexed_assets = list(enumerate(self.assets))
        partitions = [
            indexed_assets[worker_number::worker_count]
            for worker_number in range(worker_count)
        ]
        processes = [
            context.Process(
                target=_thumbnail_process,
                args=(
                    str(self.path),
                    partitions[worker_number],
                    worker_number,
                    result_queue,
                    process_cancel_event,
                ),
                name=f"PDFThumbnailRenderer-{worker_number + 1}",
                daemon=True,
            )
            for worker_number in range(worker_count)
        ]
        started_processes = []
        terminal_received = False
        process_exited_at: float | None = None
        cancel_started: float | None = None
        completed_items = 0
        completed_workers: set[int] = set()
        try:
            if self.cancel_event.is_set():
                self.done.emit(self.generation)
                return
            for process in processes:
                process.start()
                started_processes.append(process)
            while not terminal_received:
                if self.cancel_event.is_set():
                    process_cancel_event.set()
                    if cancel_started is None:
                        cancel_started = time.monotonic()
                    elif time.monotonic() - cancel_started > 1:
                        for process in processes:
                            if process.is_alive():
                                process.terminate()
                        self.done.emit(self.generation)
                        terminal_received = True
                        break
                try:
                    message = result_queue.get(timeout=0.05)
                except queue.Empty:
                    if not any(process.is_alive() for process in processes):
                        if process_exited_at is None:
                            process_exited_at = time.monotonic()
                        elif time.monotonic() - process_exited_at > 0.5:
                            self.done.emit(self.generation)
                            terminal_received = True
                    else:
                        process_exited_at = None
                    continue

                kind, *payload = message
                if kind == "ready":
                    index, data = payload
                    self.ready.emit(self.generation, int(index), data)
                    completed_items += 1
                elif kind == "ready_error":
                    index, error_message = payload
                    self.ready.emit(
                        self.generation,
                        int(index),
                        RuntimeError(str(error_message)),
                    )
                    completed_items += 1
                elif kind == "worker_done":
                    completed_workers.add(int(payload[0]))
                if (
                    completed_items >= len(self.assets)
                    or len(completed_workers) >= worker_count
                ):
                    self.done.emit(self.generation)
                    terminal_received = True
        except Exception as exc:
            for index in range(len(self.assets)):
                self.ready.emit(self.generation, index, RuntimeError(f"无法生成缩略图：{exc}"))
            self.done.emit(self.generation)
        finally:
            process_cancel_event.set()
            for process in processes:
                if process.is_alive():
                    process.join(timeout=0.4)
                if process.is_alive():
                    process.terminate()
                if process in started_processes:
                    process.join(timeout=0.6)
                if not process.is_alive():
                    process.close()
            result_queue.close()
            result_queue.join_thread()
            self._process_cancel_event = None


def _run_pdf_process(
    worker, target, arguments: tuple, name: str, *, complete=None, cancel_after=3.0,
) -> None:
    """Monitor one job; final destinations are owned by the caller, not the child."""
    context = multiprocessing.get_context("spawn")
    result_queue = context.Queue()
    process_cancel = context.Event()
    start_event = context.Event()
    process = context.Process(
        target=gated_worker,
        args=(target, arguments, result_queue, process_cancel, start_event),
        name=name,
        daemon=True,
    )
    started = False
    job = None
    terminal = None
    try:
        if worker.cancel_event.is_set():
            terminal = ("cancelled",)
            return
        job = WorkerJob()
        process.start()
        started = True
        job.attach(process)
        start_event.set()
        exited_at = None
        cancel_started = None
        last_progress = 0
        while True:
            if worker.cancel_event.is_set():
                process_cancel.set()
                if cancel_started is None:
                    cancel_started = time.monotonic()
                elif time.monotonic() - cancel_started >= cancel_after:
                    terminal = ("cancelled",)
                    break
            try:
                kind, *payload = result_queue.get(timeout=0.05)
            except queue.Empty:
                if not process.is_alive():
                    if exited_at is None:
                        exited_at = time.monotonic()
                    elif time.monotonic() - exited_at > 0.5:
                        if worker.cancel_event.is_set():
                            terminal = ("cancelled",)
                        else:
                            terminal = ("failed", "PDF 后台处理进程意外结束。")
                        break
                continue
            if kind == "progress":
                last_progress = max(last_progress, min(99, int(payload[0])))
                worker.progress.emit(last_progress, str(payload[1]))
            elif kind == "completed":
                if worker.cancel_event.is_set():
                    terminal = ("cancelled",)
                else:
                    terminal = ("completed", payload[0])
                break
            elif kind == "cancelled":
                terminal = ("cancelled",)
                break
            elif kind == "failed":
                terminal = ("failed", str(payload[0]))
                break
            elif kind == "item" and hasattr(worker, "item_ready"):
                item = worker.decode_item(payload[0]) if hasattr(worker, "decode_item") else payload[0]
                worker.item_ready.emit(item)
    except Exception as exc:
        terminal = ("failed", f"后台处理失败：{exc}")
    finally:
        process_cancel.set()
        if job is not None:
            job.close()
        if started:
            process.join(timeout=0.5)
            if process.is_alive():
                process.terminate()
                process.join(timeout=2)
            if not process.is_alive():
                process.close()
        else:
            process.close()
        result_queue.close()
        result_queue.join_thread()
        # Emit only after stopping the child and all its native descendants.
        if terminal is not None:
            kind, *payload = terminal
            if kind == "completed":
                try:
                    if worker.cancel_event.is_set():
                        raise CompressionCancelled("任务已取消。")
                    result = complete(payload[0]) if complete else payload[0]
                except CompressionCancelled:
                    worker.cancelled.emit()
                except Exception as exc:
                    worker.failed.emit(str(exc))
                else:
                    worker.completed.emit(result)
            elif kind == "cancelled":
                worker.cancelled.emit()
            else:
                worker.failed.emit(payload[0])


def _run_staged_pdf_process(worker, target, arguments: tuple, name: str) -> None:
    """Only this parent may replace the user's output, including after cancellation."""
    try:
        source_arg, destination_arg, *remaining = arguments
        sources = source_arg if isinstance(source_arg, (tuple, list)) else [source_arg]
        destination = Path(destination_arg).expanduser().resolve()
        source_states = {Path(path).expanduser().resolve(): get_pdf_source_state(path) for path in sources}
        if destination in source_states:
            raise CompressionError("输出文件不能覆盖源 PDF。")
        if destination.suffix.lower() != ".pdf":
            raise CompressionError("结果必须保存为 PDF 文件。")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".pdf_desktop_job_", dir=destination.parent) as directory:
            candidate = Path(directory) / "result.pdf"

            def install(result):
                if result.output_path.resolve() != candidate or not candidate.is_file():
                    raise CompressionError("后台任务未生成有效的候选文件。")
                _atomic_install(
                    candidate, destination, source_states=source_states,
                    cancel_event=worker.cancel_event,
                    max_bytes=result.target_bytes if isinstance(result, CompressionResult) else None,
                )
                return replace(result, output_path=destination)

            _run_pdf_process(
                worker, target, (source_arg, candidate, *remaining), name, complete=install,
            )
    except CompressionCancelled:
        worker.cancelled.emit()
    except Exception as exc:
        worker.failed.emit(str(exc))


def _compression_process(source, destination, target, options, result_queue, cancel_event):
    try:
        result = compress_pdf(
            source, destination, target,
            progress_callback=lambda value, message: result_queue.put(("progress", value, message)),
            cancel_event=cancel_event,
            **options,
        )
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        result_queue.put(("completed", result))


class CompressionWorker(QObject):
    progress = Signal(int, str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        source: Path,
        destination: Path,
        target: int,
        image_xrefs: set[int],
        vector_pages: set[int],
        figure_regions: dict[int, list[tuple[float, float, float, float]]],
        source_state: PDFSourceState | None = None,
    ) -> None:
        super().__init__()
        self.source = source
        self.destination = destination
        self.target = target
        self.image_xrefs = image_xrefs
        self.vector_pages = vector_pages
        self.figure_regions = figure_regions
        self.source_state = source_state
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @Slot()
    def run(self) -> None:
        options = {
            "selected_image_xrefs": self.image_xrefs,
            "selected_vector_pages": self.vector_pages,
            "selected_figure_regions": self.figure_regions,
            "expected_source_state": self.source_state,
        }
        _run_staged_pdf_process(
            self, _compression_process,
            (self.source, self.destination, self.target, options), "PDFCompressor",
        )


def _merge_process(sources, destination, result_queue, cancel_event, expected_source_states=None) -> None:
    """Keep PDF parsing and copying outside the UI process."""
    try:
        result = merge_pdfs(
            sources,
            destination,
            progress_callback=lambda value, message: result_queue.put(
                ("progress", value, message)
            ),
            cancel_event=cancel_event,
            expected_source_states=expected_source_states,
        )
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        result_queue.put(("completed", result))


def _checked_merge_process(sources, destination, expected_source_states, result_queue, cancel_event):
    _merge_process(sources, destination, result_queue, cancel_event, expected_source_states)


class MergeWorker(QObject):
    progress = Signal(int, str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, sources: list[Path], destination: Path, expected_source_states=None) -> None:
        super().__init__()
        self.sources = sources
        self.destination = destination
        self.expected_source_states = expected_source_states
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @Slot()
    def run(self) -> None:
        target = _merge_process
        args = (self.sources, self.destination)
        if self.expected_source_states is not None:
            target = _checked_merge_process
            args += (self.expected_source_states,)
        _run_staged_pdf_process(
            self, target, args, "PDFMerger"
        )


def _graphics_export_process(
    source,
    destination,
    assets,
    formats,
    source_state,
    result_queue,
    cancel_event,
):
    """Export graphics outside the GUI process."""
    try:
        result = export_pdf_graphics(
            source,
            destination,
            assets,
            formats=formats,
            expected_source_state=source_state,
            progress_callback=lambda value, message: result_queue.put(
                ("progress", value, message)
            ),
            cancel_event=cancel_event,
        )
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        result_queue.put(("completed", result))


class GraphicsExportWorker(QObject):
    """Cancellable, staged writer for a complete graphics export directory."""

    progress = Signal(int, str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        source: Path,
        destination: Path,
        assets: list[PDFAsset],
        source_state: PDFSourceState | None,
        formats: frozenset[str] = frozenset({"svg"}),
    ) -> None:
        super().__init__()
        self.source = source
        self.destination = destination
        self.assets = list(assets)
        self.source_state = source_state
        self.formats = frozenset(formats)
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @Slot()
    def run(self) -> None:
        try:
            source = self.source.expanduser().resolve()
            destination = self.destination.expanduser().resolve()
            current_state = get_pdf_source_state(source)
            if self.source_state is not None and current_state != self.source_state:
                raise CompressionError("源 PDF 已更改，请重新加载后再导出。")
            if destination.exists():
                raise CompressionError("导出文件夹已经存在；为安全起见不会覆盖。")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(
                prefix=".pdf_graphics_job_", dir=destination.parent
            ) as directory:
                candidate = Path(directory) / "export"

                def install(result: GraphicsExportResult) -> GraphicsExportResult:
                    if result.output_directory.resolve() != candidate.resolve():
                        raise CompressionError("后台任务返回了无效的导出位置。")
                    install_graphics_export(
                        candidate,
                        destination,
                        source,
                        current_state,
                        self.cancel_event,
                    )
                    return replace(
                        result,
                        output_directory=destination,
                        manifest_path=destination / MANIFEST_NAME,
                    )

                _run_pdf_process(
                    self,
                    _graphics_export_process,
                    (source, candidate, self.assets, self.formats, current_state),
                    "PDFGraphicsExporter",
                    complete=install,
                )
        except CompressionCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class GraphicsExportOptionsDialog(QDialog):
    """Small checkbox-based format chooser shown before folder selection."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("选择高清图导出格式")
        self.setModal(True)
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel("需要导出哪些格式？")
        title.setProperty("title", True)
        layout.addWidget(title)
        hint = QLabel("可以同时勾选多种格式；右侧已勾选的图形会按所选格式导出。")
        hint.setProperty("secondary", True)
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.svg_check = QCheckBox("SVG · 矢量编辑与无限缩放")
        self.svg_check.setChecked(True)
        self.png_check = QCheckBox("PNG · 600 DPI 高清图片")
        self.pdf_check = QCheckBox("PDF · 每张图单独一页，优先保留原生矢量")
        for checkbox in (self.svg_check, self.png_check, self.pdf_check):
            checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
            checkbox.toggled.connect(self._update_accept_enabled)
            layout.addWidget(checkbox)

        note = QLabel(
            "说明：原本是位图的内容在 SVG/PDF 中仍按原始像素嵌入，"
            "不会被虚假标记为真矢量。"
        )
        note.setProperty("secondary", True)
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addSpacing(4)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("继续选择保存位置")
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.accept)
        layout.addWidget(self.buttons)
        self._update_accept_enabled()

    def selected_formats(self) -> frozenset[str]:
        selected: set[str] = set()
        if self.svg_check.isChecked():
            selected.add("svg")
        if self.png_check.isChecked():
            selected.add("png")
        if self.pdf_check.isChecked():
            selected.add("pdf")
        return frozenset(selected)

    def _update_accept_enabled(self) -> None:
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            bool(self.selected_formats())
        )


def _preview_process(path, asset, destination, source_state, result_queue, cancel_event):
    try:
        if cancel_event.is_set():
            raise CompressionCancelled("预览已取消。")
        before = get_pdf_source_state(path)
        if source_state is not None and before != source_state:
            raise CompressionError("源 PDF 已更改，请重新加载后预览。")
        data = render_asset_image(path, asset, dpi=240)
        if get_pdf_source_state(path) != before:
            raise CompressionError("源 PDF 已更改，请重新加载后预览。")
        if cancel_event.is_set():
            raise CompressionCancelled("预览已取消。")
        Path(destination).write_bytes(data)
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        # Large PNGs stay off the IPC pipe, which also keeps cancellation safe.
        result_queue.put(("completed", None))


class PreviewRenderWorker(QObject):
    progress = Signal(int, str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, path: Path, asset: PDFAsset, source_state=None) -> None:
        super().__init__()
        self.path = path
        self.asset = asset
        self.source_state = source_state
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @Slot()
    def run(self) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="pdf-preview-") as directory:
                image_path = Path(directory) / "preview.png"
                _run_pdf_process(
                    self, _preview_process,
                    (self.path, self.asset, image_path, self.source_state), "PDFPreview",
                    complete=lambda _result: image_path.read_bytes(), cancel_after=1.0,
                )
        except Exception as exc:
            self.failed.emit(str(exc))


def _merge_inspection_process(paths, result_queue, cancel_event):
    for path in paths:
        if cancel_event.is_set():
            result_queue.put(("cancelled",))
            return
        result_queue.put(("item", inspect_merge_input(path)))
    result_queue.put(("completed", None))


class MergeInspectionWorker(QObject):
    progress = Signal(int, str)
    item_ready = Signal(object)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, paths):
        super().__init__()
        self.paths = paths
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    @Slot()
    def run(self):
        _run_pdf_process(self, _merge_inspection_process, (self.paths,), "PDFMergeInspection", cancel_after=1.0)


def _page_render_process(requests, max_side, directory, result_queue, cancel_event):
    for number, (ref, state) in enumerate(requests):
        if cancel_event.is_set():
            result_queue.put(("cancelled",))
            return
        try:
            data = render_page_png(ref, state, max_side)
            output = Path(directory) / f"{number}.png"
            output.write_bytes(data)
            item = (ref, state, output, "")
        except Exception as exc:
            item = (ref, state, None, str(exc))
        result_queue.put(("item", item))
    result_queue.put(("completed", None))


class PageRenderWorker(QObject):
    progress = Signal(int, str)
    item_ready = Signal(object)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, requests, max_side):
        super().__init__()
        self.requests, self.max_side = requests, max_side
        self.directory = None
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def decode_item(self, item):
        ref, state, filename, error = item
        if error:
            return ref, state, b"", error
        path = Path(filename).resolve()
        if path.parent != self.directory or path.stat().st_size > 16 * 1024**2:
            raise CompressionError("页面预览结果无效。")
        data = path.read_bytes()
        path.unlink()
        return ref, state, data, ""

    @Slot()
    def run(self):
        try:
            with tempfile.TemporaryDirectory(prefix="pdf-composer-render-") as directory:
                self.directory = Path(directory).resolve()
                _run_pdf_process(self, _page_render_process,
                                 (self.requests, self.max_side, self.directory),
                                 "PDFPagePreview", cancel_after=1.0)
        except Exception as exc:
            self.failed.emit(str(exc))


def _compose_process(sources, destination, pages, bookmarks, states, result_queue, cancel_event):
    try:
        result = compose_pdf(pages, destination, expected_source_states=states,
                             bookmarks=bookmarks, cancel_event=cancel_event,
                             progress_callback=lambda value, message: result_queue.put(("progress", value, message)))
    except CompressionCancelled:
        result_queue.put(("cancelled",))
    except Exception as exc:
        result_queue.put(("failed", str(exc)))
    else:
        result_queue.put(("completed", result))


class PageCompositionWorker(MergeWorker):
    def __init__(self, sources, destination, states, pages, bookmarks):
        super().__init__(sources, destination, states)
        self.pages, self.bookmarks = pages, bookmarks

    @Slot()
    def run(self):
        _run_staged_pdf_process(self, _compose_process,
                               (self.sources, self.destination, self.pages, self.bookmarks, self.expected_source_states),
                               "PDFPageComposer")


class PDFComposerDialog(ComposerDialog):
    def __init__(self, parent, initial_paths=None, protected_paths=()):
        super().__init__(parent, initial_paths, protected_paths, MergeInspectionWorker, PageRenderWorker, PDFMergeDialog)
        self.setWindowIcon(make_app_icon())


class SmoothGraphicsView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._zoom = 1.0

    def wheelEvent(self, event: QWheelEvent) -> None:
        factor = 1.14 if event.angleDelta().y() > 0 else 1 / 1.14
        next_zoom = self._zoom * factor
        if 0.08 <= next_zoom <= 12:
            self.scale(factor, factor)
            self._zoom = next_zoom
        event.accept()

    def fit_item(self, item: QGraphicsPixmapItem) -> None:
        self.resetTransform()
        self.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)
        self._zoom = max(self.transform().m11(), 0.01)

    def actual_size(self) -> None:
        self.resetTransform()
        self._zoom = 1.0


class PreviewDialog(QDialog):
    def __init__(self, path: Path, asset: PDFAsset, parent: QWidget, source_state=None) -> None:
        super().__init__(parent)
        self.path = path
        self.asset = asset
        self.source_state = source_state
        self._closing = False
        self.finished.connect(self._cancel_render)
        self.thread: QThread | None = None
        self.worker: PreviewRenderWorker | None = None
        self.pixmap_item: QGraphicsPixmapItem | None = None
        self.setWindowTitle(f"高清预览 · {asset.title or asset.display_name}")
        self.setWindowIcon(make_app_icon())
        self.resize(1080, 760)
        self.setMinimumSize(760, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel(asset.display_name)
        title.setProperty("title", True)
        subtitle = QLabel(f"{asset.storage_label} · 滚轮缩放 · 按住左键拖动")
        subtitle.setProperty("secondary", True)
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        toolbar.addLayout(title_box, 1)
        minus = QPushButton("−")
        minus.setFixedWidth(42)
        plus = QPushButton("+")
        plus.setFixedWidth(42)
        fit_button = QPushButton("适应窗口")
        actual_button = QPushButton("100%")
        toolbar.addWidget(minus)
        toolbar.addWidget(plus)
        toolbar.addWidget(fit_button)
        toolbar.addWidget(actual_button)
        root.addLayout(toolbar)

        self.scene = QGraphicsScene(self)
        self.view = SmoothGraphicsView(self.scene)
        root.addWidget(self.view, 1)
        self.status = QLabel("正在后台生成高清预览…")
        self.status.setProperty("secondary", True)
        root.addWidget(self.status)

        self.loading_orb = WarmLoadingOrb()
        self.loading_card = QFrame()
        self.loading_card.setObjectName("readingGlass")
        self.loading_card.setFixedSize(390, 250)
        loading_layout = QVBoxLayout(self.loading_card)
        loading_layout.setContentsMargins(28, 18, 28, 22)
        loading_layout.setSpacing(3)
        loading_layout.addWidget(
            self.loading_orb, 0, Qt.AlignmentFlag.AlignHCenter
        )
        loading_title = QLabel("正在冲洗高清全景")
        loading_title.setObjectName("readingTitle")
        loading_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_layout.addWidget(loading_title)
        self.loading_message = QLabel("细小字符和线条会完整保留，请稍候…")
        self.loading_message.setProperty("secondary", True)
        self.loading_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_layout.addWidget(self.loading_message)
        self.loading_proxy = self.scene.addWidget(self.loading_card)
        self.scene.setSceneRect(self.loading_proxy.boundingRect())

        minus.clicked.connect(lambda: self._scale(1 / 1.18))
        plus.clicked.connect(lambda: self._scale(1.18))
        fit_button.clicked.connect(self._fit)
        actual_button.clicked.connect(self.view.actual_size)
        self._start_render()

    def _scale(self, factor: float) -> None:
        next_zoom = self.view._zoom * factor
        if 0.08 <= next_zoom <= 12:
            self.view.scale(factor, factor)
            self.view._zoom = next_zoom

    def _fit(self) -> None:
        if self.pixmap_item:
            self.view.fit_item(self.pixmap_item)

    def _start_render(self) -> None:
        self.thread = QThread(self)
        self.worker = PreviewRenderWorker(self.path, self.asset, self.source_state)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.completed.connect(self._render_completed)
        self.worker.failed.connect(self._render_failed)
        self.worker.completed.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.cancelled.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self._render_thread_finished)
        self.thread.start()

    def _cancel_render(self, _result=0) -> None:
        self._closing = True
        if self.worker is not None:
            self.worker.cancel()
        if self.thread is None:
            self.deleteLater()

    def _render_thread_finished(self) -> None:
        thread, self.thread = self.thread, None
        self.worker = None
        if thread is not None:
            thread.deleteLater()
        if self._closing:
            self.deleteLater()

    @Slot(object)
    def _render_completed(self, data: bytes) -> None:
        if self._closing:
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._render_failed("无法读取预览图像。")
            return
        self.loading_orb.stop()
        self.scene.clear()
        self.pixmap_item = self.scene.addPixmap(pixmap)
        self.scene.setSceneRect(self.pixmap_item.boundingRect())
        self.view.fit_item(self.pixmap_item)
        self.status.setText(
            f"高清全景：{pixmap.width()} × {pixmap.height()} 像素"
        )

    @Slot(str)
    def _render_failed(self, message: str) -> None:
        if self._closing:
            return
        self.loading_orb.stop()
        self.loading_message.setText("生成失败，请关闭窗口后重试。")
        self.loading_message.setStyleSheet(f"color: {ERROR};")
        self.status.setText(f"高清预览失败：{message}")
        self.status.setStyleSheet(f"color: {ERROR};")


class PDFMergeDialog(MergeDialog):
    def __init__(self, parent, initial_paths=None, protected_paths=()):
        super().__init__(parent, initial_paths, protected_paths, MergeInspectionWorker)
        self.setWindowIcon(make_app_icon())


class Toast(QFrame):
    def __init__(self, parent: QWidget, text: str) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 11, 16, 11)
        label = QLabel(text)
        layout.addWidget(label)
        self.adjustSize()
        self.move(parent.width() - self.width() - 26, 108)
        self.raise_()

        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        self._fade_in = QPropertyAnimation(effect, b"opacity", self)
        self._fade_in.setDuration(220)
        self._fade_in.setStartValue(0.0)
        self._fade_in.setEndValue(1.0)
        self._fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_in.start()
        QTimer.singleShot(2600, self._fade_out)

    def _fade_out(self) -> None:
        effect = self.graphicsEffect()
        if not isinstance(effect, QGraphicsOpacityEffect):
            self.deleteLater()
            return
        self._fade_animation = QPropertyAnimation(effect, b"opacity", self)
        self._fade_animation.setDuration(260)
        self._fade_animation.setStartValue(effect.opacity())
        self._fade_animation.setEndValue(0.0)
        self._fade_animation.finished.connect(self.deleteLater)
        self._fade_animation.start()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setWindowIcon(make_app_icon())
        self.resize(1400, 880)
        self.setMinimumSize(900, 600)
        self.setAcceptDrops(True)

        self.input_path: Path | None = None
        self.input_source_state: PDFSourceState | None = None
        self.output_path: Path | None = None
        self.output_custom = False
        self.last_output: Path | None = None
        self.assets: list[PDFAsset] = []
        self.asset_cards: dict[str, AssetCard] = {}
        self.selected_asset_keys: set[str] = set()
        self.assets_loading = False
        self.scan_generation = 0
        self.preview_generation = 0
        self.scan_thread: QThread | None = None
        self.scan_worker: AssetScanWorker | None = None
        self.thumbnail_thread: QThread | None = None
        self.thumbnail_worker: ThumbnailWorker | None = None
        self.compression_thread: QThread | None = None
        self.compression_worker: CompressionWorker | None = None
        self.merge_thread: QThread | None = None
        self.merge_worker: MergeWorker | None = None
        self.graphics_export_thread: QThread | None = None
        self.graphics_export_worker: GraphicsExportWorker | None = None
        self.merge_load_after = True
        self.processing_busy = False
        self._closing = False
        self.preview_dialogs: list[PreviewDialog] = []
        self._fade_animations: list[QPropertyAnimation] = []
        self.loading_panel: ReadingPanel | None = None
        self._asset_population_generation = 0

        self._build_ui()

    def showEvent(self, event):
        super().showEvent(event)
        fit_initial_window(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "_responsive_tabs"):
            return
        narrow = event.size().width() < 850
        if narrow == self._using_responsive_tabs:
            return
        self._using_responsive_tabs = narrow
        if narrow:
            self._body_layout.removeWidget(self._sidebar_shell)
            self._body_layout.removeWidget(self._preview_panel)
            self._sidebar_shell.setMinimumWidth(0)
            self._sidebar_shell.setMaximumWidth(16777215)
            self._responsive_tabs.addTab(self._sidebar_shell, "压缩设置")
            self._responsive_tabs.addTab(self._preview_panel, "图片预览")
            self._body_layout.addWidget(self._responsive_tabs, 1)
            self._responsive_tabs.show()
        else:
            self._responsive_tabs.removeTab(1)
            self._responsive_tabs.removeTab(0)
            self._responsive_tabs.hide()
            self._sidebar_shell.setFixedWidth(340)
            self._body_layout.addWidget(self._sidebar_shell)
            self._body_layout.addWidget(self._preview_panel, 1)
            self._sidebar_shell.show()
            self._preview_panel.show()

    def _card(self) -> QFrame:
        frame = QFrame()
        frame.setProperty("card", True)
        return frame

    def _step_header(
        self,
        number: str,
        title: str,
        action: QPushButton | None = None,
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(9)
        badge = QLabel(number)
        badge.setObjectName("stepBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(badge)
        label = QLabel(title)
        label.setObjectName("cardTitle")
        row.addWidget(label)
        row.addStretch(1)
        if action is not None:
            action.setProperty("quiet", True)
            action.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(action)
        return row

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("topBar")
        top_bar.setFixedHeight(68)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(24, 10, 24, 10)
        top_layout.setSpacing(13)

        icon_label = QLabel()
        icon_label.setPixmap(make_app_icon().pixmap(38, 38))
        icon_label.setFixedSize(40, 40)
        top_layout.addWidget(icon_label)
        brand = QVBoxLayout()
        brand.setSpacing(1)
        title = QLabel("PDF Size Reducer")
        title.setObjectName("appTitle")
        subtitle = QLabel("轻松合并 · 智能定容 · 本地处理")
        subtitle.setObjectName("appSubtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        top_layout.addLayout(brand)
        top_layout.addStretch(1)


        privacy = QFrame()
        privacy.setObjectName("privacyPill")
        privacy_layout = QHBoxLayout(privacy)
        privacy_layout.setContentsMargins(11, 5, 12, 5)
        privacy_layout.setSpacing(6)
        privacy_dot = QLabel("●")
        privacy_dot.setObjectName("privacyDot")
        privacy_text = QLabel("100% 本地处理")
        privacy_text.setObjectName("privacyText")
        privacy_layout.addWidget(privacy_dot)
        privacy_layout.addWidget(privacy_text)
        top_layout.addWidget(privacy)
        outer.addWidget(top_bar)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(18, 16, 18, 18)
        body_layout.setSpacing(16)
        outer.addWidget(body, 1)

        sidebar_shell = QWidget()
        sidebar_shell.setObjectName("sidebarShell")
        sidebar_shell.setFixedWidth(340)
        sidebar_shell_layout = QVBoxLayout(sidebar_shell)
        sidebar_shell_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_shell_layout.setSpacing(10)

        sidebar_scroll = SmoothScrollArea()
        sidebar_scroll.setObjectName("sidebarScroll")
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(3, 3, 10, 10)
        sidebar_layout.setSpacing(12)
        sidebar_scroll.setWidget(sidebar)
        sidebar_shell_layout.addWidget(sidebar_scroll, 1)

        action_dock = QFrame()
        action_dock.setObjectName("actionDock")
        action_dock_layout = QVBoxLayout(action_dock)
        action_dock_layout.setContentsMargins(3, 0, 10, 4)
        action_dock_layout.setSpacing(9)
        sidebar_shell_layout.addWidget(action_dock, 0)
        body_layout.addWidget(sidebar_shell)

        file_card = self._card()
        add_shadow(file_card, 24, 5)
        file_layout = QVBoxLayout(file_card)
        file_layout.setContentsMargins(17, 15, 17, 16)
        file_layout.setSpacing(11)
        self.file_button = QPushButton("选择 PDF")
        self.file_button.clicked.connect(self.choose_input)
        file_layout.addLayout(
            self._step_header("01", "选择要压缩的 PDF", self.file_button)
        )
        self.input_info = QLabel("拖入 PDF，或点击“选择 PDF”")
        self.input_info.setObjectName("fieldValue")
        self.input_info.setWordWrap(True)
        file_layout.addWidget(self.input_info)
        self.merge_button = QPushButton("组合或替换 PDF 页面…")
        self.merge_button.setProperty("quiet", True)
        self.merge_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.merge_button.clicked.connect(lambda: self.open_merge_dialog())
        file_layout.addWidget(self.merge_button)
        self.export_graphics_button = QPushButton("导出已选高清图…")
        self.export_graphics_button.setProperty("quiet", True)
        self.export_graphics_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_graphics_button.setToolTip(
            "自主勾选 SVG、PNG、PDF；完整 Figure 优先保留原有矢量"
        )
        self.export_graphics_button.setEnabled(False)
        self.export_graphics_button.clicked.connect(lambda: self.export_all_graphics())
        sidebar_layout.addWidget(file_card)

        target_card = self._card()
        add_shadow(target_card, 24, 5)
        target_layout = QVBoxLayout(target_card)
        target_layout.setContentsMargins(17, 15, 17, 16)
        target_layout.setSpacing(10)
        target_layout.addLayout(self._step_header("02", "设置目标大小"))
        target_row = QHBoxLayout()
        target_row.setSpacing(9)
        self.target_edit = QLineEdit("5")
        self.target_edit.setPlaceholderText("输入目标大小")
        self.target_edit.textChanged.connect(self._target_changed)
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["MB", "KB"])
        self.unit_combo.setFixedWidth(82)
        self.unit_combo.currentTextChanged.connect(self._target_changed)
        target_row.addWidget(self.target_edit, 1)
        target_row.addWidget(self.unit_combo)
        target_layout.addLayout(target_row)
        target_hint = QLabel("自动搜索最清晰且不超过目标的结果")
        target_hint.setProperty("secondary", True)
        target_hint.setWordWrap(True)
        target_layout.addWidget(target_hint)
        self.selection_info = QLabel("选择文件后，在右侧勾选需要压缩的图片")
        self.selection_info.setObjectName("selectionInfo")
        self.selection_info.setWordWrap(True)
        target_layout.addWidget(self.selection_info)
        self.start_button = PremiumButton("开始压缩")
        self.start_button.clicked.connect(self.start_compression)
        self.start_button.setEnabled(False)
        target_layout.addWidget(self.start_button)
        sidebar_layout.addWidget(target_card)

        output_card = self._card()
        add_shadow(output_card, 24, 5)
        output_layout = QVBoxLayout(output_card)
        output_layout.setContentsMargins(17, 15, 17, 16)
        output_layout.setSpacing(11)
        self.output_button = QPushButton("更改…")
        self.output_button.clicked.connect(self.choose_output)
        output_layout.addLayout(
            self._step_header("03", "确认保存位置", self.output_button)
        )
        self.output_info = QLabel("选择 PDF 后自动生成保存位置")
        self.output_info.setObjectName("fieldValue")
        self.output_info.setWordWrap(True)
        output_layout.addWidget(self.output_info)
        sidebar_layout.addWidget(output_card)
        sidebar_layout.addStretch(1)

        status_card = self._card()
        add_shadow(status_card, 22, 4)
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(13, 9, 13, 9)
        status_layout.setSpacing(5)
        status_row = QHBoxLayout()
        status_row.setSpacing(7)
        self.status_indicator = StatusIndicator()
        status_row.addWidget(self.status_indicator)
        self.status_label = QLabel("等待选择文件")
        self.status_label.setObjectName("statusLabel")
        status_row.addWidget(self.status_label, 1)
        status_layout.addLayout(status_row)
        self.progress_bar = AnimatedProgressBar()
        self.progress_bar.setRange(0, 100)
        status_layout.addWidget(self.progress_bar)
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setProperty("secondary", True)
        status_layout.addWidget(self.result_label)
        action_dock_layout.addWidget(status_card)

        action_row = QHBoxLayout()
        action_row.setSpacing(9)
        self.cancel_button = QPushButton("取消任务")
        self.cancel_button.setProperty("quiet", True)
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_compression)
        self.open_button = QPushButton("打开输出文件夹")
        self.open_button.setProperty("quiet", True)
        self.open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self.open_output_folder)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.open_button)
        action_dock_layout.addLayout(action_row)
        safety = QLabel("原 PDF 不变 · 未勾选内容保持原样")
        safety.setObjectName("safetyNote")
        safety.setAlignment(Qt.AlignmentFlag.AlignCenter)
        safety.setWordWrap(True)
        action_dock_layout.addWidget(safety)

        preview_panel = self._card()
        preview_panel.setObjectName("previewPanel")
        add_shadow(preview_panel, 30, 7)
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(0)
        body_layout.addWidget(preview_panel, 1)
        self._body_layout = body_layout
        self._sidebar_shell = sidebar_shell
        self._preview_panel = preview_panel
        self._responsive_tabs = QTabWidget()
        self._responsive_tabs.setObjectName("responsiveTabs")
        self._using_responsive_tabs = False

        preview_header = QWidget()
        preview_header_layout = QVBoxLayout(preview_header)
        preview_header_layout.setContentsMargins(22, 17, 22, 14)
        preview_header_layout.setSpacing(11)
        title_row = QHBoxLayout()
        preview_title_box = QVBoxLayout()
        preview_title_box.setSpacing(2)
        preview_title = QLabel("选择需要压缩的图片")
        preview_title.setProperty("title", True)
        preview_subtitle = QLabel("勾选要缩减的图片；未勾选的内容保持原样")
        preview_subtitle.setProperty("secondary", True)
        preview_title_box.addWidget(preview_title)
        preview_title_box.addWidget(preview_subtitle)
        title_row.addLayout(preview_title_box)
        title_row.addStretch(1)
        self.preview_count = QLabel("尚未选择 PDF")
        self.preview_count.setObjectName("countPill")
        title_row.addWidget(self.preview_count)
        preview_header_layout.addLayout(title_row)
        controls = QHBoxLayout()
        controls.setSpacing(10)
        segmented = QFrame()
        segmented.setObjectName("segmentedControl")
        segment_layout = QHBoxLayout(segmented)
        segment_layout.setContentsMargins(3, 3, 3, 3)
        segment_layout.setSpacing(2)
        self.all_button = QPushButton("全选")
        self.none_button = QPushButton("清空选择")
        self.figures_button = QPushButton("仅选论文插图")
        for button in (
            self.all_button,
            self.none_button,
            self.figures_button,
        ):
            button.setProperty("segment", True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_button.clicked.connect(lambda: self._set_selection(None, True))
        self.none_button.clicked.connect(lambda: self._set_selection(None, False))
        self.figures_button.clicked.connect(
            lambda: self._set_selection("figure", True)
        )
        segment_layout.addWidget(self.all_button)
        segment_layout.addWidget(self.none_button)
        controls.addWidget(segmented)
        controls.addStretch(1)
        self.more_tools_button = QPushButton("更多：插图筛选 / 导出")
        self.more_tools_button.setProperty("quiet", True)
        self.more_tools_button.setCheckable(True)
        controls.addWidget(self.more_tools_button)
        preview_header_layout.addLayout(controls)
        self.more_tools = QWidget()
        more_layout = QHBoxLayout(self.more_tools)
        more_layout.setContentsMargins(0, 0, 0, 0)
        self.figures_button.setProperty("quiet", True)
        more_layout.addWidget(self.figures_button)
        more_layout.addWidget(self.export_graphics_button)
        more_layout.addStretch(1)
        self.more_tools.setVisible(False)
        self.more_tools_button.toggled.connect(self.more_tools.setVisible)
        preview_header_layout.addWidget(self.more_tools)
        preview_layout.addWidget(preview_header)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {BORDER};")
        preview_layout.addWidget(divider)

        self.preview_scroll = SmoothScrollArea()
        self.preview_scroll.setWidgetResizable(True)
        self.preview_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.preview_container = QWidget()
        self.preview_container.setObjectName("previewCanvas")
        self.preview_container.setStyleSheet("background: #F8F8FA;")
        self.preview_grid = QGridLayout(self.preview_container)
        self.preview_grid.setContentsMargins(16, 16, 16, 18)
        self.preview_grid.setHorizontalSpacing(14)
        self.preview_grid.setVerticalSpacing(14)
        self.preview_grid.setColumnStretch(0, 1)
        self.preview_grid.setColumnStretch(1, 1)
        self.preview_scroll.setWidget(self.preview_container)
        preview_layout.addWidget(self.preview_scroll, 1)

        self._show_empty_state("选择 PDF 后，在这里预览图片")
        self._set_asset_controls_enabled(False)

    def _show_empty_state(self, message: str) -> None:
        self._clear_preview_grid()
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(26, 72, 26, 72)
        layout.addStretch(1)

        empty = QFrame()
        empty.setObjectName("emptyState")
        empty.setMaximumWidth(480)
        add_shadow(empty, 30, 8)
        empty_layout = QVBoxLayout(empty)
        empty_layout.setContentsMargins(38, 30, 38, 32)
        empty_layout.setSpacing(9)
        icon = QLabel()
        icon.setPixmap(make_app_icon().pixmap(72, 72))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(icon)
        eyebrow = QLabel("第一步：选择要压缩的 PDF")
        eyebrow.setObjectName("emptyEyebrow")
        eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(eyebrow)
        title = QLabel(message)
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(title)
        hint = QLabel("选择目标大小，只降低你勾选的图片内容")
        hint.setProperty("secondary", True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        empty_layout.addWidget(hint)
        empty_layout.addSpacing(5)
        drop_hint = QLabel("将 PDF 拖到窗口任意位置")
        drop_hint.setObjectName("emptyDropPill")
        drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(
            drop_hint, 0, Qt.AlignmentFlag.AlignHCenter
        )
        layout.addWidget(empty, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        self.preview_grid.addWidget(holder, 0, 0, 1, 2)

    def _show_loading_state(self, path: Path) -> None:
        self._clear_preview_grid()
        self.loading_panel = ReadingPanel(
            path.name, format_bytes(path.stat().st_size)
        )
        self.loading_panel.cancel_requested.connect(self.cancel_scan)
        self.preview_grid.addWidget(self.loading_panel, 0, 0, 1, 2)

    def _clear_preview_grid(self) -> None:
        if self.loading_panel:
            self.loading_panel.stop()
            self.loading_panel = None
        while self.preview_grid.count():
            item = self.preview_grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.asset_cards.clear()

    def _set_asset_controls_enabled(self, enabled: bool) -> None:
        self.all_button.setEnabled(enabled)
        self.none_button.setEnabled(enabled)
        self.figures_button.setEnabled(enabled)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self.processing_busy or self._closing:
            event.ignore()
            return
        urls = event.mimeData().urls()
        if any(url.toLocalFile().lower().endswith(".pdf") for url in urls):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        if self.assets_loading or self.processing_busy or self._closing:
            Toast(self, "当前任务完成后即可选择其他 PDF")
            event.ignore()
            return
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if Path(url.toLocalFile()).suffix.lower() == ".pdf"
            and Path(url.toLocalFile()).is_file()
        ]
        if len(paths) > 1:
            self.open_merge_dialog(paths)
            event.acceptProposedAction()
        elif paths:
            self._load_input(paths[0])
            event.acceptProposedAction()

    def choose_input(self) -> None:
        selected, _filter = QFileDialog.getOpenFileName(
            self, "选择要压缩的 PDF", "", "PDF 文件 (*.pdf);;所有文件 (*.*)"
        )
        if selected:
            self._load_input(Path(selected))

    def export_all_graphics(self, formats=None) -> None:
        """Export exactly the Figures/images checked in the preview list."""
        if self.processing_busy or self.assets_loading or self._closing:
            return
        try:
            if not self.input_path or not self.input_path.is_file():
                raise ValueError("请先选择一个存在的 PDF 文件。")
            if not self.assets:
                raise ValueError("这份 PDF 中没有识别到可导出的 Figure 或独立图片。")
            selected_assets = [
                asset
                for asset in self.assets
                if asset.key in self.selected_asset_keys
            ]
            if not selected_assets:
                raise ValueError("请先在右侧勾选至少一个需要导出的图形。")
            if self.input_source_state is None:
                raise ValueError("PDF 尚未读取完成，请稍候。")
            if get_pdf_source_state(self.input_path) != self.input_source_state:
                raise ValueError("源 PDF 已更改，请重新加载后再导出。")
        except (ValueError, OSError, RuntimeError) as exc:
            self._show_error(str(exc))
            return

        if formats is None:
            options = GraphicsExportOptionsDialog(self)
            if options.exec() != QDialog.DialogCode.Accepted:
                options.deleteLater()
                return
            selected_formats = options.selected_formats()
            options.deleteLater()
        else:
            selected_formats = frozenset(formats)
        if not selected_formats:
            self._show_error("请至少勾选一种导出格式。")
            return

        parent = QFileDialog.getExistingDirectory(
            self,
            "选择高清图保存位置（将自动新建文件夹）",
            str(self.input_path.parent),
        )
        if not parent:
            return
        destination = suggest_graphics_export_directory(self.input_path, parent)
        self.progress_bar.setValue(0)
        self.status_label.setText(
            f"正在准备导出 {len(selected_assets)} 个已选图形…"
        )
        self.status_indicator.set_state("working")
        self.result_label.clear()
        self.result_label.setStyleSheet("")
        self.open_button.setText("打开高清图文件夹")
        self._set_busy(True)

        self.graphics_export_thread = QThread(self)
        self.graphics_export_worker = GraphicsExportWorker(
            self.input_path,
            destination,
            selected_assets,
            self.input_source_state,
            selected_formats,
        )
        self.graphics_export_worker.moveToThread(self.graphics_export_thread)
        self.graphics_export_thread.started.connect(self.graphics_export_worker.run)
        self.graphics_export_worker.progress.connect(self._graphics_export_progress)
        self.graphics_export_worker.completed.connect(self._graphics_export_completed)
        self.graphics_export_worker.failed.connect(self._graphics_export_failed)
        self.graphics_export_worker.cancelled.connect(self._graphics_export_cancelled)
        self.graphics_export_worker.completed.connect(self.graphics_export_thread.quit)
        self.graphics_export_worker.failed.connect(self.graphics_export_thread.quit)
        self.graphics_export_worker.cancelled.connect(self.graphics_export_thread.quit)
        self.graphics_export_thread.finished.connect(
            self.graphics_export_worker.deleteLater
        )
        current_thread = self.graphics_export_thread
        self.graphics_export_thread.finished.connect(
            lambda thread=current_thread: self._graphics_export_thread_finished(thread)
        )
        self.graphics_export_thread.start()

    def _graphics_export_thread_finished(self, thread: QThread) -> None:
        if self.graphics_export_thread is thread:
            self.graphics_export_worker = None
            self.graphics_export_thread = None

    @Slot(int, str)
    def _graphics_export_progress(self, value: int, message: str) -> None:
        self.progress_bar.set_smooth_value(value)
        self.status_label.setText(message)

    @Slot(object)
    def _graphics_export_completed(self, result: GraphicsExportResult) -> None:
        self._set_busy(False)
        self.progress_bar.set_smooth_value(100)
        self.status_label.setText("已选高清图导出完成")
        self.status_indicator.set_state("success")
        self.last_output = result.output_directory
        self.open_button.setText("打开高清图文件夹")
        self.open_button.setEnabled(True)
        self.result_label.setText(
            f"{result.item_count} 项 · {result.svg_count} 个 SVG · "
            f"{result.png_count} 个 PNG · {result.pdf_count} 个 PDF\n"
            f"{format_bytes(result.total_bytes)} · 矢量保持 / 原像素无损嵌入"
        )
        self.result_label.setStyleSheet(f"color: {SUCCESS}; font-weight: 650;")
        Toast(self, f"高清图导出完成 · {result.item_count} 项")

    @Slot(str)
    def _graphics_export_failed(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.setText("高清图导出失败")
        self.status_indicator.set_state("error")
        self.result_label.setText(message)
        self.result_label.setStyleSheet(f"color: {ERROR}; font-weight: 650;")
        self._show_error(message)

    @Slot()
    def _graphics_export_cancelled(self) -> None:
        self._set_busy(False)
        self.status_label.setText("高清图导出已取消")
        self.status_indicator.set_state("idle")
        self.result_label.setText("没有生成不完整的导出文件夹，源 PDF 未发生变化。")

    def open_merge_dialog(self, initial_paths: list[Path] | None = None) -> None:
        if (self.assets_loading or self.processing_busy or self._closing
                or (self.merge_thread and self.merge_thread.isRunning())
                or (self.compression_thread and self.compression_thread.isRunning())):
            Toast(self, "当前任务完成后即可合成 PDF。")
            return
        initial_paths = ([self.input_path] if self.input_path else []) if initial_paths is None else initial_paths
        dialog = PDFComposerDialog(self, initial_paths, [self.input_path] if self.input_path else [])
        if dialog.exec() != QDialog.DialogCode.Accepted:
            dialog.deleteLater()
            return
        if dialog.quick_merge_request is not None:
            sources, destination, states, self.merge_load_after = dialog.quick_merge_request
            dialog.deleteLater()
            self._start_merge(sources, destination.resolve(), states)
            return
        sources, destination, states = dialog.source_paths(), dialog.output_path().resolve(), dialog.source_states()
        pages, bookmarks = dialog.plan.pages(), dialog.plan.bookmarks()
        self.merge_load_after = dialog.load_after_merge()
        dialog.deleteLater()
        self._start_merge(sources, destination, states, pages, bookmarks)

    def open_quick_merge_dialog(self, initial_paths: list[Path] | None = None) -> None:
        compression_running = bool(
            self.compression_thread and self.compression_thread.isRunning()
        )
        merge_running = bool(self.merge_thread and self.merge_thread.isRunning())
        if (
            self.assets_loading or self.processing_busy or self._closing
            or compression_running or merge_running
        ):
            Toast(self, "当前任务完成后即可合并 PDF。")
            return
        if initial_paths is None:
            initial_paths = [self.input_path] if self.input_path else []
        protected = [self.input_path] if self.input_path else []
        dialog = PDFMergeDialog(self, initial_paths, protected)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            dialog.deleteLater()
            return
        sources = dialog.source_paths()
        destination = dialog.output_path().resolve()
        source_states = dialog.source_states()
        self.merge_load_after = dialog.load_after_merge()
        dialog.deleteLater()
        self._start_merge(sources, destination, source_states)

    def _start_merge(self, sources: list[Path], destination: Path, expected_source_states=None, pages=None, bookmarks=None) -> None:
        self.progress_bar.setValue(0)
        self.status_label.setText("正在准备合并…")
        self.status_indicator.set_state("working")
        self.result_label.clear()
        self.result_label.setStyleSheet("")
        self.open_button.setText("打开输出文件夹")
        self._set_busy(True)

        self.merge_thread = QThread(self)
        self.merge_worker = (MergeWorker(sources, destination, expected_source_states) if pages is None else
                             PageCompositionWorker(sources, destination, expected_source_states, pages, bookmarks))
        self.merge_worker.moveToThread(self.merge_thread)
        self.merge_thread.started.connect(self.merge_worker.run)
        self.merge_worker.progress.connect(self._merge_progress)
        self.merge_worker.completed.connect(self._merge_completed)
        self.merge_worker.failed.connect(self._merge_failed)
        self.merge_worker.cancelled.connect(self._merge_cancelled)
        self.merge_worker.completed.connect(self.merge_thread.quit)
        self.merge_worker.failed.connect(self.merge_thread.quit)
        self.merge_worker.cancelled.connect(self.merge_thread.quit)
        self.merge_thread.finished.connect(self.merge_worker.deleteLater)
        current_thread = self.merge_thread
        self.merge_thread.finished.connect(
            lambda thread=current_thread: self._merge_thread_finished(thread)
        )
        self.merge_thread.start()

    def _merge_thread_finished(self, thread: QThread) -> None:
        if self.merge_thread is thread:
            self.merge_worker = None
            self.merge_thread = None

    @Slot(int, str)
    def _merge_progress(self, value: int, message: str) -> None:
        self.progress_bar.set_smooth_value(value)
        self.status_label.setText(message)

    @Slot(object)
    def _merge_completed(self, result: MergeResult) -> None:
        self._set_busy(False)
        self.progress_bar.set_smooth_value(100)
        engine = "Rust 守卫 · C++/MuPDF 原生合并" if result.native_worker_used else "兼容模式"
        self.status_label.setText(f"PDF 合并完成 · {engine}")
        self.status_indicator.set_state("success")
        self.last_output = result.output_path
        self.open_button.setEnabled(True)
        self.result_label.setText(
            f"{result.source_count} 个 PDF · {result.page_count} 页\n"
            f"{format_bytes(result.input_bytes)}  →  "
            f"{format_bytes(result.output_bytes)} · {engine}"
        )
        self.result_label.setStyleSheet(f"color: {SUCCESS}; font-weight: 650;")
        if self.merge_load_after and not self._closing:
            Toast(self, "合并完成 · 正在载入压缩工作区")
            QTimer.singleShot(
                0, lambda path=result.output_path: self._load_merge_result(path)
            )
        else:
            Toast(self, f"合并完成 · {result.page_count} 页")

    def _load_merge_result(self, path: Path) -> None:
        if not self._closing:
            self._load_input(path)
            self.result_label.setText(
                "合并文件已保存。读取完成后设置目标大小，点击“开始智能压缩”。"
            )
            self.result_label.setStyleSheet("")
            self.open_button.setEnabled(True)

    @Slot(str)
    def _merge_failed(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.setText("合并失败")
        self.status_indicator.set_state("error")
        self.result_label.setText(message)
        self.result_label.setStyleSheet(f"color: {ERROR}; font-weight: 650;")
        self._show_error(message)

    @Slot()
    def _merge_cancelled(self) -> None:
        self._set_busy(False)
        self.status_label.setText("合并任务已取消")
        self.status_indicator.set_state("idle")
        self.result_label.setText("没有生成合并文件，源 PDF 未发生变化。")

    def _load_input(self, path: Path) -> None:
        if not path.is_file():
            self._show_error("请选择一个存在的 PDF 文件。")
            return
        self.input_path = path
        self.input_source_state = None
        self.output_custom = False
        self.input_info.setText(f"{path.name}  ·  {format_bytes(path.stat().st_size)}")
        self.scan_generation += 1
        generation = self.scan_generation
        self.assets_loading = True
        self.assets = []
        self.selected_asset_keys.clear()
        self.file_button.setEnabled(False)
        self.merge_button.setEnabled(False)
        self.export_graphics_button.setEnabled(False)
        self.file_button.setText("读取中…")
        self.start_button.setEnabled(False)
        self.selection_info.setText("正在识别完整 Figure，请稍候…")
        self.preview_count.setText("分析中…")
        self.status_label.setText("正在分析 PDF 图形结构…")
        self.status_indicator.set_state("working")
        self.progress_bar.setValue(2)
        self._show_loading_state(path)
        self._set_asset_controls_enabled(False)

        size = path.stat().st_size
        if size >= 1024**2:
            suggested = max(0.1, size / 1024**2 * 0.6)
            self.target_edit.setText(f"{suggested:.2f}".rstrip("0").rstrip("."))
            self.unit_combo.setCurrentText("MB")
        else:
            suggested = max(20, size / 1024 * 0.6)
            self.target_edit.setText(str(round(suggested)))
            self.unit_combo.setCurrentText("KB")
        self._set_default_output()
        self.result_label.clear()
        self.open_button.setEnabled(False)

        self.scan_thread = QThread(self)
        self.scan_worker = AssetScanWorker(path, generation)
        self.scan_worker.moveToThread(self.scan_thread)
        self.scan_thread.started.connect(self.scan_worker.run)
        self.scan_worker.progress.connect(self._scan_progress)
        self.scan_worker.completed.connect(self._assets_loaded)
        self.scan_worker.failed.connect(self._assets_failed)
        self.scan_worker.cancelled.connect(self._assets_scan_cancelled)
        self.scan_worker.completed.connect(self.scan_thread.quit)
        self.scan_worker.failed.connect(self.scan_thread.quit)
        self.scan_worker.cancelled.connect(self.scan_thread.quit)
        self.scan_thread.finished.connect(self.scan_worker.deleteLater)
        current_thread = self.scan_thread
        self.scan_thread.finished.connect(
            lambda thread=current_thread: self._scan_thread_finished(thread)
        )
        self.scan_thread.start()

    def _scan_thread_finished(self, thread: QThread) -> None:
        if self.scan_thread is thread:
            self.scan_worker = None
            self.scan_thread = None

    def cancel_scan(self) -> None:
        if not self.assets_loading or not self.scan_worker:
            return
        self.scan_worker.cancel()
        self.status_label.setText("正在安全停止 PDF 读取…")
        if self.loading_panel:
            self.loading_panel.mark_cancelling()

    @Slot(int, int, str)
    def _scan_progress(self, generation: int, value: int, message: str) -> None:
        if generation != self.scan_generation:
            return
        self.progress_bar.set_smooth_value(value)
        self.status_label.setText(message)
        if self.loading_panel:
            self.loading_panel.update_progress(value, message)

    @Slot(int, object, object, int, object)
    def _assets_loaded(
        self,
        generation: int,
        path: Path,
        assets: list[PDFAsset],
        page_count: int,
        source_state: PDFSourceState,
    ) -> None:
        if generation != self.scan_generation or path != self.input_path:
            return
        self.assets = assets
        self.input_source_state = source_state
        self.selected_asset_keys = {asset.key for asset in assets}
        self.progress_bar.set_smooth_value(100)
        if self.loading_panel:
            self.loading_panel.complete(len(assets))
        QTimer.singleShot(
            460,
            lambda: self._reveal_loaded_assets(
                generation, path, assets, page_count
            ),
        )

    def _reveal_loaded_assets(
        self,
        generation: int,
        path: Path,
        assets: list[PDFAsset],
        page_count: int,
    ) -> None:
        if generation != self.scan_generation or path != self.input_path:
            return
        self.status_label.setText(
            f"已读完 {page_count} 页，正在平滑铺开 {len(assets)} 个预览…"
        )
        self._populate_assets(path, assets, generation, page_count)

    @Slot(int, object, str)
    def _assets_failed(self, generation: int, path: Path, message: str) -> None:
        if generation != self.scan_generation or path != self.input_path:
            return
        self.assets_loading = False
        self.file_button.setEnabled(True)
        self.merge_button.setEnabled(True)
        self.export_graphics_button.setEnabled(False)
        self.file_button.setText("选择 PDF")
        self.assets = []
        self.input_source_state = None
        self.selected_asset_keys.clear()
        self.start_button.setEnabled(True)
        self.selection_info.setText(f"Figure 识别失败：{message}")
        self.preview_count.setText("读取失败")
        self._show_empty_state("无法读取 Figure 列表")
        self.status_label.setText("PDF 已选择，但 Figure 识别失败")
        self.status_indicator.set_state("error")
        self.progress_bar.setValue(0)

    @Slot(int, object)
    def _assets_scan_cancelled(self, generation: int, path: Path) -> None:
        if generation != self.scan_generation or path != self.input_path:
            return
        self.assets_loading = False
        self.file_button.setEnabled(True)
        self.merge_button.setEnabled(True)
        self.export_graphics_button.setEnabled(False)
        self.file_button.setText("选择 PDF")
        self.assets = []
        self.input_source_state = None
        self.selected_asset_keys.clear()
        self.start_button.setEnabled(False)
        self.selection_info.setText("读取已停止，原 PDF 没有发生任何变化。")
        self.preview_count.setText("已停止")
        self._show_empty_state("已停止读取这份 PDF")
        self.status_label.setText("PDF 读取已停止")
        self.status_indicator.set_state("idle")
        self.progress_bar.setValue(0)

    def _populate_assets(
        self,
        path: Path,
        assets: list[PDFAsset],
        generation: int,
        page_count: int,
    ) -> None:
        self._clear_preview_grid()
        self._asset_population_generation = generation
        if not assets:
            self._show_empty_state("没有识别到 Figure 或独立位图")
            self.preview_count.setText("0 个图形")
            self._set_asset_controls_enabled(False)
            self._finish_asset_population(path, assets, generation, page_count)
            return
        self.preview_count.setText(f"正在准备预览 · 0 / {len(assets)}")
        self._set_asset_controls_enabled(False)
        self._populate_asset_batch(path, assets, generation, page_count, 0)

    def _populate_asset_batch(
        self,
        path: Path,
        assets: list[PDFAsset],
        generation: int,
        page_count: int,
        start_index: int,
    ) -> None:
        if (
            generation != self.scan_generation
            or generation != self._asset_population_generation
            or path != self.input_path
        ):
            return
        end_index = min(len(assets), start_index + 4)
        for index in range(start_index, end_index):
            asset = assets[index]
            card = AssetCard(asset, selected=True)
            card.preview_requested.connect(self._open_preview)
            card.selection_changed.connect(self._asset_selection_changed)
            self.preview_grid.addWidget(card, index // 2, index % 2)
            self.asset_cards[asset.key] = card
            self._fade_in(card, (index - start_index) * 42)
        self.preview_count.setText(
            f"正在准备预览 · {end_index} / {len(assets)}"
        )
        if end_index < len(assets):
            QTimer.singleShot(
                8,
                lambda: self._populate_asset_batch(
                    path, assets, generation, page_count, end_index
                ),
            )
            return
        self._finish_asset_population(path, assets, generation, page_count)

    def _finish_asset_population(
        self,
        path: Path,
        assets: list[PDFAsset],
        generation: int,
        page_count: int,
    ) -> None:
        if generation != self.scan_generation or path != self.input_path:
            return
        final_row = (len(assets) + 1) // 2
        self.preview_grid.setRowStretch(final_row, 1)
        total_storage = sum(asset.storage_bytes for asset in assets)
        self.preview_count.setText(
            f"{len(assets)} 项 · 约 {format_bytes(total_storage)}"
            if assets
            else "0 个图形"
        )
        self._set_asset_controls_enabled(bool(assets))
        self.preview_scroll.verticalScrollBar().setValue(0)

        self._start_thumbnail_loading(path, assets)
        self.assets_loading = False
        self.file_button.setEnabled(True)
        self.merge_button.setEnabled(True)
        self.file_button.setText("选择 PDF")
        self.start_button.setEnabled(True)
        self._update_selection_info()
        self._update_export_graphics_button()
        self.status_label.setText(
            f"已读完 {page_count} 页，选择图形后即可开始压缩"
        )
        self.status_indicator.set_state("ready")

    def _start_thumbnail_loading(
        self, path: Path, assets: list[PDFAsset]
    ) -> None:
        if not assets:
            return

        if self.thumbnail_worker:
            self.thumbnail_worker.cancel()
        self.preview_generation += 1
        generation = self.preview_generation
        self.thumbnail_thread = QThread(self)
        self.thumbnail_worker = ThumbnailWorker(path, assets, generation)
        self.thumbnail_worker.moveToThread(self.thumbnail_thread)
        self.thumbnail_thread.started.connect(self.thumbnail_worker.run)
        self.thumbnail_worker.ready.connect(self._thumbnail_ready)
        self.thumbnail_worker.done.connect(self.thumbnail_thread.quit)
        self.thumbnail_thread.finished.connect(self.thumbnail_worker.deleteLater)
        self.thumbnail_thread.start()

    def _fade_in(self, widget: QWidget, delay: int) -> None:
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", widget)
        animation.setDuration(340)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_animations.append(animation)

        def start() -> None:
            animation.start()

        def cleanup() -> None:
            widget.setGraphicsEffect(None)
            if animation in self._fade_animations:
                self._fade_animations.remove(animation)

        animation.finished.connect(cleanup)
        QTimer.singleShot(delay, start)

    @Slot(int, int, object)
    def _thumbnail_ready(
        self, generation: int, index: int, result: bytes | Exception
    ) -> None:
        if generation != self.preview_generation or not (0 <= index < len(self.assets)):
            return
        card = self.asset_cards.get(self.assets[index].key)
        if not card:
            return
        if isinstance(result, Exception):
            card.set_thumbnail_error(str(result))
        else:
            card.set_thumbnail(result)

    @Slot(object)
    def _open_preview(self, asset: PDFAsset) -> None:
        if not self.input_path:
            return
        for existing in self.preview_dialogs:
            if existing.path == self.input_path and existing.asset.key == asset.key and not existing._closing:
                existing.show()
                existing.raise_()
                existing.activateWindow()
                return
        dialog = PreviewDialog(self.input_path, asset, self, self.input_source_state)
        self.preview_dialogs.append(dialog)
        dialog.finished.connect(
            lambda _result, current=dialog: self._remove_preview_dialog(current)
        )
        dialog.show()

    def _remove_preview_dialog(self, dialog: PreviewDialog) -> None:
        if dialog in self.preview_dialogs:
            self.preview_dialogs.remove(dialog)

    @Slot(str, bool)
    def _asset_selection_changed(self, key: str, selected: bool) -> None:
        if selected:
            self.selected_asset_keys.add(key)
        else:
            self.selected_asset_keys.discard(key)
        self._update_selection_info()
        self._update_export_graphics_button()

    def _set_selection(self, kind: str | None, value: bool) -> None:
        for asset in self.assets:
            selected = value if kind is None else asset.kind == kind
            card = self.asset_cards.get(asset.key)
            if card:
                card.set_selected(selected)
            if selected:
                self.selected_asset_keys.add(asset.key)
            else:
                self.selected_asset_keys.discard(asset.key)
        self._update_selection_info()
        self._update_export_graphics_button()

    def _update_export_graphics_button(self) -> None:
        selected = any(
            asset.key in self.selected_asset_keys for asset in self.assets
        )
        self.export_graphics_button.setEnabled(
            selected
            and not self.processing_busy
            and not self.assets_loading
            and self.input_path is not None
            and not self._closing
        )

    def _update_selection_info(self) -> None:
        selected = [
            asset for asset in self.assets if asset.key in self.selected_asset_keys
        ]
        figures = sum(asset.kind == "figure" for asset in selected)
        images = sum(asset.kind == "image" for asset in selected)
        storage = sum(asset.storage_bytes for asset in selected)
        self.selection_info.setText(
            f"已选 {len(selected)}/{len(self.assets)} · Figure {figures} · "
            f"位图 {images} · 约 {format_bytes(storage)}"
        )

    def _target_changed(self) -> None:
        if self.input_path and not self.output_custom:
            self._set_default_output()

    def _set_default_output(self) -> None:
        if not self.input_path:
            return
        label = self.target_edit.text().strip() or "目标"
        label = re.sub(r"[^0-9A-Za-z._-]", "_", label)
        unit = self.unit_combo.currentText()
        name = f"{self.input_path.stem}_压缩至{label}{unit}.pdf"
        self.output_path = self.input_path.with_name(name)
        self.output_info.setText(str(self.output_path))

    def choose_output(self) -> None:
        if not self.input_path:
            self._show_error("请先选择要处理的 PDF 文件。")
            return
        initial = str(self.output_path or self.input_path.with_suffix(".compressed.pdf"))
        selected, _filter = QFileDialog.getSaveFileName(
            self, "保存压缩后的 PDF", initial, "PDF 文件 (*.pdf)"
        )
        if selected:
            self.output_path = Path(selected)
            self.output_custom = True
            self.output_info.setText(str(self.output_path))

    def _target_bytes(self) -> int:
        try:
            value = Decimal(self.target_edit.text().strip())
        except InvalidOperation as exc:
            raise ValueError("请输入有效的目标大小。") from exc
        if not value.is_finite() or value <= 0:
            raise ValueError("目标大小必须大于 0。")
        multiplier = 1024**2 if self.unit_combo.currentText() == "MB" else 1024
        size = int(value * multiplier)
        if size < 1:
            raise ValueError("目标大小至少需要 1 字节。")
        return size

    def start_compression(self) -> None:
        if self.processing_busy or self._closing:
            return
        try:
            if self.assets_loading:
                raise ValueError("正在识别 PDF 中的 Figure，请稍候。")
            if not self.input_path or not self.input_path.is_file():
                raise ValueError("请先选择一个存在的 PDF 文件。")
            if self.input_source_state is not None and get_pdf_source_state(self.input_path) != self.input_source_state:
                raise ValueError("源 PDF 已更改，请重新加载后再压缩。")
            target = self._target_bytes()
            if not self.output_path:
                self._set_default_output()
            assert self.output_path is not None
            if self.input_path.resolve() == self.output_path.resolve():
                raise ValueError("输出文件不能覆盖原 PDF。")
            if self.output_path.exists():
                answer = QMessageBox.question(
                    self,
                    APP_NAME,
                    f"输出文件已经存在：\n{self.output_path.name}\n\n是否覆盖？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return

            selected = [
                asset
                for asset in self.assets
                if asset.key in self.selected_asset_keys
            ]
            image_xrefs = {
                asset.xref
                for asset in selected
                if asset.kind == "image" and asset.xref is not None
            }
            vector_pages = {
                asset.page_numbers[0]
                for asset in selected
                if asset.kind == "vector"
            }
            figure_regions: dict[
                int, list[tuple[float, float, float, float]]
            ] = {}
            for asset in selected:
                if asset.kind == "figure" and asset.rect is not None:
                    figure_regions.setdefault(asset.page_numbers[0], []).append(
                        asset.rect
                    )
        except (ValueError, OSError, RuntimeError) as exc:
            self._show_error(str(exc))
            return

        self.progress_bar.setValue(0)
        self.status_label.setText("正在准备压缩…")
        self.status_indicator.set_state("working")
        self.result_label.clear()
        self.result_label.setStyleSheet("")
        self.open_button.setText("打开输出文件夹")
        self._set_busy(True)

        self.compression_thread = QThread(self)
        self.compression_worker = CompressionWorker(
            self.input_path,
            self.output_path,
            target,
            image_xrefs,
            vector_pages,
            figure_regions,
            self.input_source_state,
        )
        self.compression_worker.moveToThread(self.compression_thread)
        self.compression_thread.started.connect(self.compression_worker.run)
        self.compression_worker.progress.connect(self._compression_progress)
        self.compression_worker.completed.connect(self._compression_completed)
        self.compression_worker.failed.connect(self._compression_failed)
        self.compression_worker.cancelled.connect(self._compression_cancelled)
        self.compression_worker.completed.connect(self.compression_thread.quit)
        self.compression_worker.failed.connect(self.compression_thread.quit)
        self.compression_worker.cancelled.connect(self.compression_thread.quit)
        self.compression_thread.finished.connect(self.compression_worker.deleteLater)
        current_thread = self.compression_thread
        self.compression_thread.finished.connect(
            lambda thread=current_thread: self._compression_thread_finished(thread)
        )
        self.compression_thread.start()

    def _compression_thread_finished(self, thread: QThread) -> None:
        if self.compression_thread is thread:
            self.compression_worker = None
            self.compression_thread = None

    @Slot(int, str)
    def _compression_progress(self, value: int, message: str) -> None:
        self.progress_bar.set_smooth_value(value)
        self.status_label.setText(message)

    @Slot(object)
    def _compression_completed(self, result: CompressionResult) -> None:
        self._set_busy(False)
        self.progress_bar.set_smooth_value(100)
        self.status_label.setText("压缩完成")
        self.status_indicator.set_state("success")
        self.last_output = result.output_path
        self.open_button.setEnabled(True)
        vector_resolution = (
            "最低 1 像素" if result.vector_dpi == 0 else f"最高 {result.vector_dpi} DPI"
        )
        if result.method == "images":
            method = (
                f"{result.images_processed} 张位图 · "
                + ("最低 1 像素" if result.image_scale == 0 else f"保留 {result.image_scale:.0%} 分辨率")
            )
        elif result.method == "vectors":
            method = (
                f"{result.figures_processed} 张 Figure · "
                f"{vector_resolution}"
            )
        elif result.method == "images_vectors":
            method = (
                f"{result.figures_processed} 张 Figure + "
                f"{result.images_processed} 张位图 · {vector_resolution}"
            )
        elif result.method == "lossless":
            method = "无损结构优化"
        elif result.method == "copied":
            method = "原文件已满足目标"
        else:
            method = result.method
        if result.native_worker_used:
            method += " · C++ 高速引擎"
        if result.planned_mode:
            method += " · 全局预算规划"
        self.result_label.setText(
            f"{format_bytes(result.original_bytes)}  →  "
            f"{format_bytes(result.output_bytes)}\n"
            f"减少 {result.saved_ratio:.1%} · {method}"
        )
        self.result_label.setStyleSheet(f"color: {SUCCESS}; font-weight: 650;")
        Toast(self, f"压缩完成 · {format_bytes(result.output_bytes)}")

    @Slot(str)
    def _compression_failed(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.setText("处理失败")
        self.status_indicator.set_state("error")
        self.result_label.setText(message)
        self.result_label.setStyleSheet(f"color: {ERROR}; font-weight: 650;")
        self._show_error(message)

    @Slot()
    def _compression_cancelled(self) -> None:
        self._set_busy(False)
        self.status_label.setText("任务已取消")
        self.status_indicator.set_state("idle")
        self.result_label.setText("没有生成输出文件。")

    def cancel_compression(self) -> None:
        if (
            self.graphics_export_worker
            and self.graphics_export_thread
            and self.graphics_export_thread.isRunning()
        ):
            self.graphics_export_worker.cancel()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("正在安全取消高清图导出…")
        elif self.merge_worker and self.merge_thread and self.merge_thread.isRunning():
            self.merge_worker.cancel()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("正在安全取消合并…")
        elif self.compression_worker:
            self.compression_worker.cancel()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("正在安全取消…")

    def _set_busy(self, busy: bool) -> None:
        self.processing_busy = busy
        self.file_button.setEnabled(not busy)
        self.merge_button.setEnabled(not busy)
        self._update_export_graphics_button()
        self.output_button.setEnabled(not busy)
        self.target_edit.setEnabled(not busy)
        self.unit_combo.setEnabled(not busy)
        self.start_button.setEnabled(
            not busy and not self.assets_loading and self.input_path is not None
        )
        self.cancel_button.setEnabled(busy)
        self._set_asset_controls_enabled(not busy and bool(self.assets))
        for card in self.asset_cards.values():
            card.checkbox.setEnabled(not busy)
        if busy:
            self.open_button.setEnabled(False)

    def open_output_folder(self) -> None:
        if not self.last_output:
            return
        try:
            folder = self.last_output if self.last_output.is_dir() else self.last_output.parent
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except OSError as exc:
            self._show_error(f"无法打开输出文件夹：{exc}")

    def _show_error(self, message: str) -> None:
        if not self._closing:
            QMessageBox.critical(self, APP_NAME, message)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._closing = True
        for dialog in list(self.preview_dialogs):
            dialog.close()
        if self.scan_worker:
            self.scan_worker.cancel()
        if self.thumbnail_worker:
            self.thumbnail_worker.cancel()
        if self.compression_worker:
            self.compression_worker.cancel()
        if self.merge_worker:
            self.merge_worker.cancel()
        if self.graphics_export_worker:
            self.graphics_export_worker.cancel()
        if any(thread.isRunning() for thread in self.findChildren(QThread)):
            self.setEnabled(False)
            self.status_label.setText("正在结束后台任务…")
            QTimer.singleShot(100, self.close)
            event.ignore()
            return
        event.accept()


def _workflow_self_test() -> int:
    """Exercise the real spawned writers in source and frozen Windows builds."""
    import pymupdf as fitz
    from PIL import Image
    from io import BytesIO

    with tempfile.TemporaryDirectory(prefix="pdf-workflow-self-test-") as directory:
        workspace = Path(directory)
        sources = [workspace / "first.pdf", workspace / "second.pdf"]
        for index, path in enumerate(sources):
            with fitz.open() as document:
                document.new_page().insert_text((40, 40), f"Workflow test {index}")
                document.save(path)
        merged = workspace / "merged.pdf"
        compressed = workspace / "compressed.pdf"
        results, failures = [], []
        merger = MergeWorker(sources, merged)
        merger.completed.connect(results.append)
        merger.failed.connect(failures.append)
        merger.cancelled.connect(lambda: failures.append("Unexpected cancellation"))
        merger.run()
        if failures or len(results) != 1 or not results[0].native_worker_used:
            return 9
        # Extra legal whitespace makes the compression child exercise the
        # actual lossless writer rather than the already-small copy branch.
        original_size = merged.stat().st_size
        with merged.open("ab") as stream:
            stream.write(b"\n" * 50000)
        compressor_worker = CompressionWorker(
            merged, compressed, original_size + 10000, set(), set(), {}
        )
        compressor_worker.completed.connect(results.append)
        compressor_worker.failed.connect(failures.append)
        compressor_worker.cancelled.connect(lambda: failures.append("Unexpected cancellation"))
        compressor_worker.run()
        if failures or len(results) != 2 or results[-1].method != "lossless":
            return 10
        with fitz.open(compressed) as document:
            if document.page_count != 2 or any(
                f"Workflow test {index}" not in document[index].get_text()
                for index in range(2)
            ):
                return 11
        preview = PreviewRenderWorker(
            compressed, PDFAsset("self-test", "figure", (0,), rect=(10, 10, 300, 100)),
            get_pdf_source_state(compressed),
        )
        preview.completed.connect(results.append)
        preview.failed.connect(failures.append)
        preview.run()
        if failures or len(results) != 3 or not results[-1].startswith(b"\x89PNG"):
            return 12

        # Exercise the native Figure planner inside the outer Windows job,
        # not only the lossless Python path and native merge command.
        native_source, native_output = workspace / "native.pdf", workspace / "native-out.pdf"
        bitmap = Image.new("RGB", (640, 320))
        bitmap.putdata([
            ((x * 17 + y * 29) % 256, (x * 37 + y * 11) % 256, (x * 7 + y * 43) % 256)
            for y in range(320) for x in range(640)
        ])
        buffer = BytesIO()
        bitmap.save(buffer, format="PNG")
        with fitz.open() as document:
            page = document.new_page(width=360, height=240)
            page.insert_image(fitz.Rect(20, 20, 340, 180), stream=buffer.getvalue())
            page.draw_rect(fitz.Rect(20, 20, 340, 200), color=(0, 0, 1), width=2)
            page.insert_text((35, 55), "Searchable planner test")
            document.save(native_source)
        planner = CompressionWorker(
            native_source, native_output, 180_000, set(), set(),
            {0: [(20, 20, 340, 200)]}, get_pdf_source_state(native_source),
        )
        planner.completed.connect(results.append)
        planner.failed.connect(failures.append)
        planner.run()
        if failures or len(results) != 4 or not results[-1].native_worker_used or not results[-1].planned_mode:
            return 13
        with fitz.open(native_output) as document:
            if "Searchable planner test" not in document[0].get_text():
                return 14

        cancelled = []
        # An existing destination survives cancellation at the final checkpoint.
        previous = compressed.read_bytes()
        cancellation = MergeWorker(sources, compressed)
        cancellation.cancelled.connect(lambda: cancelled.append(True))
        cancellation.failed.connect(failures.append)
        cancellation.progress.connect(lambda value, _text: cancellation.cancel() if value == 99 else None)
        cancellation.run()
        if failures or not cancelled or compressed.read_bytes() != previous:
            return 15
    return 0


def _graphics_export_self_test() -> int:
    """Exercise the staged graphics writer in source and frozen builds."""
    import pymupdf as fitz
    from PIL import Image
    from io import BytesIO

    with tempfile.TemporaryDirectory(prefix="pdf-graphics-self-test-") as directory:
        workspace = Path(directory)
        source = workspace / "graphics.pdf"
        image_stream = BytesIO()
        Image.new("RGB", (120, 80), (68, 119, 220)).save(image_stream, "PNG")
        with fitz.open() as document:
            page = document.new_page(width=320, height=240)
            page.draw_rect(fitz.Rect(20, 20, 210, 150), color=(0, 0, 1), width=2)
            page.insert_text((35, 55), "Vector export self-test")
            page.insert_image(fitz.Rect(55, 75, 175, 135), stream=image_stream.getvalue())
            page.insert_text((25, 175), "Figure 1. Self-test", fontsize=10)
            document.save(source)
        assets, _page_count = list_pdf_assets(source)
        if not assets:
            return 21
        destination = workspace / "graphics-export"
        results: list[GraphicsExportResult] = []
        failures: list[str] = []
        worker = GraphicsExportWorker(
            source,
            destination,
            assets,
            get_pdf_source_state(source),
            frozenset({"svg", "png", "pdf"}),
        )
        worker.completed.connect(results.append)
        worker.failed.connect(failures.append)
        worker.cancelled.connect(lambda: failures.append("Unexpected cancellation"))
        worker.run()
        if failures or len(results) != 1:
            return 22
        manifest = destination / MANIFEST_NAME
        svgs = list(destination.glob("*.svg"))
        pdfs = list(destination.glob("*.pdf"))
        if (
            not manifest.is_file()
            or len(svgs) != results[0].svg_count
            or len(pdfs) != results[0].pdf_count
            or results[0].formats != ("pdf", "png", "svg")
        ):
            return 23
        if not any(b"<path" in path.read_bytes() for path in svgs):
            return 24
    return 0


def _bootloader_splash_alive() -> bool:
    try:
        import pyi_splash  # type: ignore[import-not-found]

        return bool(pyi_splash.is_alive())
    except (ImportError, RuntimeError, ConnectionError, OSError):
        return False


def _update_bootloader_splash(message: str) -> None:
    try:
        import pyi_splash  # type: ignore[import-not-found]

        if pyi_splash.is_alive():
            pyi_splash.update_text(message)
    except (ImportError, RuntimeError, ConnectionError, OSError):
        pass


def _close_bootloader_splash() -> None:
    try:
        import pyi_splash  # type: ignore[import-not-found]

        if pyi_splash.is_alive():
            pyi_splash.close()
    except (ImportError, RuntimeError, ConnectionError, OSError):
        pass


def _startup_self_test() -> int:
    """Verify both packaged early feedback and the Qt animation."""
    bootloader_alive = _bootloader_splash_alive()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    splash = AnimatedStartupSplash()
    splash.show()
    app.processEvents()
    first = splash.grab().toImage()
    splash.set_status("正在验证动态启动画面")
    deadline = time.monotonic() + 0.18
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    second = splash.grab().toImage()
    animated = first != second and splash._phase > 0
    _close_bootloader_splash()
    splash.close()
    splash.deleteLater()
    app.processEvents()
    if getattr(sys, "frozen", False) and not bootloader_alive:
        return 31
    return 0 if animated else 32


def _compression_range_self_test() -> int:
    """Exercise targets below the former image-quality floor in frozen builds."""
    import random
    from io import BytesIO
    import pymupdf as fitz
    from PIL import Image
    from compressor import _collect_images, _compress_candidate

    with tempfile.TemporaryDirectory(prefix="pdf-quality-range-") as directory:
        root = Path(directory)
        source, normal, minimum, output = (root / name for name in ("source.pdf", "normal.pdf", "minimum.pdf", "output.pdf"))
        rng = random.Random(23)
        image = Image.frombytes("RGB", (500, 500), rng.randbytes(500 * 500 * 3))
        buffer = BytesIO()
        image.save(buffer, "PNG")
        with fitz.open() as document:
            page = document.new_page(width=300, height=300)
            page.insert_image(page.rect, stream=buffer.getvalue())
            page.insert_text((10, 20), "Keep text")
            document.save(source)
        with fitz.open(source) as document:
            locations = _collect_images(document)
        _compress_candidate(source, normal, locations, [], {}, False, .25, 45, 180, 1, 1, None, None)
        _compress_candidate(source, minimum, locations, [], {}, False, 0, 1, 0, 1, 1, None, None)
        target = (normal.stat().st_size + minimum.stat().st_size) // 2
        if not minimum.stat().st_size < target < normal.stat().st_size:
            return 41
        result = compress_pdf(source, output, target, compress_vectors=False)
        with fitz.open(output) as document:
            return 0 if output.stat().st_size <= target and result.image_scale < .25 and "Keep text" in document[0].get_text() else 42


def main() -> None:
    if "--startup-self-test" in sys.argv:
        raise SystemExit(_startup_self_test())
    if any(argument.endswith("-self-test") for argument in sys.argv[1:]):
        _close_bootloader_splash()
    if "--native-worker-self-test" in sys.argv:
        raise SystemExit(0 if find_native_worker() is not None else 8)
    if "--workflow-self-test" in sys.argv:
        raise SystemExit(_workflow_self_test())
    if "--graphics-export-self-test" in sys.argv:
        raise SystemExit(_graphics_export_self_test())
    if "--page-enhancement-self-test" in sys.argv:
        from page_enhance_ui import smoke_test
        raise SystemExit(smoke_test())
    if "--compression-range-self-test" in sys.argv:
        raise SystemExit(_compression_range_self_test())
    if "--merge-ui-self-test" in sys.argv:
        from merge_ui import smoke_test
        raise SystemExit(smoke_test(PDFMergeDialog, MergeWorker, APP_STYLE))
    if "--composer-self-test" in sys.argv:
        from composer_ui import smoke_test
        raise SystemExit(smoke_test(PDFComposerDialog, PageCompositionWorker, APP_STYLE))
    if "--simple-composer-self-test" in sys.argv:
        from composer_ui import smoke_test
        raise SystemExit(smoke_test(PDFComposerDialog, PageCompositionWorker, APP_STYLE, simple=True))
    if sys.platform.startswith("win"):
        try:
            from ctypes import windll

            windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "OpenAI.PDFSizeReducer.Qt3"
            )
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(make_app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)
    startup_splash = AnimatedStartupSplash()
    startup_splash.set_status("正在加载本地处理引擎")
    startup_splash.show()
    app.processEvents()
    _update_bootloader_splash("Opening the application interface...")
    _close_bootloader_splash()

    startup_splash.set_status("正在准备 PDF 工作区")
    window = MainWindow()
    launch_pdf = next(
        (
            Path(argument)
            for argument in sys.argv[1:]
            if argument.lower().endswith(".pdf")
            and Path(argument).is_file()
        ),
        None,
    )

    def reveal_window() -> None:
        startup_splash.set_status("启动完成")
        startup_splash.finish(window)
        if launch_pdf is not None:
            QTimer.singleShot(
                0, lambda selected=launch_pdf: window._load_input(selected)
            )

    # Start a complete unfold-and-fold cycle once initialization is finished;
    # synchronous setup must not skip the animation's opening frames.
    startup_splash._clock.restart()
    startup_splash._phase = 0
    startup_splash.update()
    QTimer.singleShot(1800, reveal_window)
    sys.exit(app.exec())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
