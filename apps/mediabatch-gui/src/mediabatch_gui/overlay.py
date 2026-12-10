"""In-window confirmation sheet and toasts. The app never opens a native message box."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import icons
from .theme import Theme


def _rgba(css: str) -> QColor:
    inner = css[css.index("(") + 1 : css.index(")")]
    r, g, b, a = (int(float(x)) for x in inner.split(","))
    return QColor(r, g, b, a)


class ConfirmOverlay(QWidget):
    """Dims the window and shows a centred card. Esc or a click on the backdrop = cancel.

    Focus is trapped inside the card while it is open and goes back to where it was afterwards.
    """

    def __init__(self, parent: QWidget, theme: Theme) -> None:
        super().__init__(parent)
        self.setObjectName("overlay")
        self.theme = theme
        self.hide()
        self._on_ok: Callable[[], None] | None = None
        self._return_focus: QWidget | None = None
        self.card = QFrame(self)
        self.card.setObjectName("overlayCard")
        self.card.setFixedWidth(420)
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(12)
        self.icon = QLabel()
        self.icon.setFixedSize(34, 34)
        head.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.title.setWordWrap(True)
        head.addWidget(self.title, 1)
        lay.addLayout(head)
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setObjectName("stat")
        lay.addWidget(self.body)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.cancel_btn = QPushButton("Keep going")
        self.ok_btn = QPushButton("Confirm")
        self.ok_btn.setObjectName("danger")
        for b in (self.cancel_btn, self.ok_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            btns.addWidget(b)
        lay.addLayout(btns)
        self.cancel_btn.clicked.connect(self.close_overlay)
        self.ok_btn.clicked.connect(self._confirm)
        parent.installEventFilter(self)

    def set_theme(self, t: Theme) -> None:
        self.theme = t
        self.update()

    def ask(
        self,
        title: str,
        body: str,
        *,
        ok: str,
        cancel: str = "Cancel",
        on_ok: Callable[[], None],
        danger: bool = True,
        icon: str = "alert",
    ) -> None:
        self._on_ok = on_ok
        self.title.setText(title)
        self.body.setText(body)
        self.ok_btn.setText(ok)
        self.cancel_btn.setText(cancel)
        self.ok_btn.setObjectName("danger" if danger else "primary")
        self.ok_btn.style().unpolish(self.ok_btn)
        self.ok_btn.style().polish(self.ok_btn)
        color = self.theme.warn if danger else self.theme.accent
        self.icon.setPixmap(icons.pixmap(icon, color, 34))
        self._return_focus = QWidget.focusWidget(self.window()) if self.window() else None
        self._fit()
        self.show()
        self.raise_()
        self.cancel_btn.setFocus()

    @property
    def is_open(self) -> bool:
        return self.isVisible()

    def _confirm(self) -> None:
        cb = self._on_ok
        self.close_overlay()
        if cb is not None:
            cb()

    def close_overlay(self) -> None:
        self.hide()
        self._on_ok = None
        if self._return_focus is not None:
            self._return_focus.setFocus()

    def _fit(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.setGeometry(parent.rect())
        self.card.adjustSize()
        self.card.move((self.width() - self.card.width()) // 2, (self.height() - self.card.height()) // 2)

    def eventFilter(self, obj: QObject, ev: QEvent) -> bool:
        if ev.type() == QEvent.Type.Resize and self.isVisible():
            self._fit()
        return False

    def paintEvent(self, _e: QPaintEvent) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), _rgba(self.theme.backdrop))
        p.end()

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if not self.card.geometry().contains(e.position().toPoint()):
            self.close_overlay()

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.close_overlay()
        elif e.key() == Qt.Key.Key_Tab:
            self._cycle_focus()
        else:
            super().keyPressEvent(e)

    def focusNextPrevChild(self, _next: bool) -> bool:
        self._cycle_focus()
        return True

    def focused_button(self) -> QWidget | None:
        """The dialog button that holds (or will hold) keyboard focus.

        ``hasFocus()`` is only true while the top-level window is active; the
        window's focus widget is tracked even when it is not (e.g. a
        background window or a headless X server without a window manager).
        """
        w = self.window().focusWidget() if self.window() else None
        return w if w in (self.ok_btn, self.cancel_btn) else None

    def _cycle_focus(self) -> None:
        (self.ok_btn if self.focused_button() is self.cancel_btn else self.cancel_btn).setFocus()


class Toast(QFrame):
    """A short message in the bottom-right corner that fades out by itself."""

    def __init__(self, parent: QWidget, theme: Theme) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.theme = theme
        self.hide()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 16, 10)
        lay.setSpacing(10)
        self.icon = QLabel()
        self.icon.setFixedSize(20, 20)
        lay.addWidget(self.icon)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(360)
        lay.addWidget(self.text)
        self._fx = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fx)
        self._fade = QPropertyAnimation(self._fx, b"opacity", self)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self._fade.finished.connect(lambda: self.hide() if self._fx.opacity() < 0.05 else None)

    def set_theme(self, t: Theme) -> None:
        self.theme = t

    def show_message(self, text: str, kind: str = "info", ms: int = 3800) -> None:
        name, color = {
            "ok": ("check", self.theme.ok),
            "warn": ("alert", self.theme.warn),
            "error": ("x", self.theme.err),
        }.get(kind, ("info", self.theme.accent))
        self.icon.setPixmap(icons.pixmap(name, color, 20))
        self.text.setText(text)
        width = self.text.fontMetrics().horizontalAdvance(text) + 4
        self.text.setMinimumWidth(min(width, 360))
        self.adjustSize()
        self.place()
        self._fade.stop()
        self._fx.setOpacity(1.0)
        self.show()
        self.raise_()
        self._timer.start(ms)

    bottom_offset = 20

    def place(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.move(
                parent.width() - self.width() - 20, parent.height() - self.height() - self.bottom_offset
            )

    def _fade_out(self) -> None:
        self._fade.setDuration(400)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.start()
