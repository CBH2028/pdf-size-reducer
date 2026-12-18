"""Window controls and screen-aware initial placement for PDF dialogs."""
from PySide6.QtCore import Qt, QTimer


def configure_window(dialog):
    dialog.setWindowFlag(Qt.WindowType.WindowSystemMenuHint, True)
    dialog.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
    dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
    dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, True)


def fit_initial_window(dialog):
    """Fit the first display to the screen, including native window borders."""
    if getattr(dialog, "_initial_window_placed", False):
        return
    dialog._initial_window_placed = True

    def place():
        screen = dialog.screen()
        if screen is None or not dialog.isVisible() or dialog.isMaximized():
            return
        available = screen.availableGeometry()
        frame = dialog.frameGeometry()
        extra_width = max(0, frame.width() - dialog.width())
        extra_height = max(0, frame.height() - dialog.height())
        width = max(1, available.width() - extra_width)
        height = max(1, available.height() - extra_height)
        dialog.setMinimumSize(min(dialog.minimumWidth(), width), min(dialog.minimumHeight(), height))
        dialog.resize(min(dialog.width(), width), min(dialog.height(), height))
        frame = dialog.frameGeometry()
        frame.moveCenter(available.center())
        dialog.move(frame.topLeft())

    QTimer.singleShot(0, place)
