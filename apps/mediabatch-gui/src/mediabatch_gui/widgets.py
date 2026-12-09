"""Small reusable widgets: toggle switch, segmented control, drop zone, step card."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QDropEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import icons
from .theme import Theme


class Toggle(QAbstractButton):
    """An animated on/off switch. Keyboard: Space toggles, like a checkbox."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._pos = 1.0 if checked else 0.0
        self._on = QColor("#22d3ee")
        self._off = QColor("#1c2a44")
        self._knob = QColor("#e8eefb")
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def set_colors(self, theme: Theme) -> None:
        self._on, self._off, self._knob = QColor(theme.accent), QColor(theme.border), QColor("#ffffff")
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(38, 22)

    def _animate(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _get_knob(self) -> float:
        return self._pos

    def _set_knob(self, v: float) -> None:
        self._pos = v
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    def paintEvent(self, _e: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 2, 36, 18)
        track = QColor(self._off)
        if self._pos > 0:
            track = QColor(
                round(self._off.red() + (self._on.red() - self._off.red()) * self._pos),
                round(self._off.green() + (self._on.green() - self._off.green()) * self._pos),
                round(self._off.blue() + (self._on.blue() - self._off.blue()) * self._pos),
            )
        if not self.isEnabled():
            track.setAlpha(90)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, 9, 9)
        if self.hasFocus():
            focus = QColor(self._on)
            focus.setAlpha(120)
            p.setPen(focus)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 10, 10)
            p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._knob)
        x = 3 + self._pos * 18
        p.drawEllipse(QRectF(x, 4, 14, 14))
        p.end()

    def hitButton(self, pos: object) -> bool:  # whole widget is clickable
        return True


class Segmented(QFrame):
    """A row of mutually exclusive buttons, like a segmented control."""

    changed = Signal(str)

    def __init__(
        self, options: Sequence[tuple[str, str]], current: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("segbar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        for value, label in options:
            b = QPushButton(label)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.setChecked(value == current)
            b.clicked.connect(lambda _c=False, v=value: self.changed.emit(v))
            self._group.addButton(b)
            self._buttons[value] = b
            lay.addWidget(b)

    def value(self) -> str:
        for v, b in self._buttons.items():
            if b.isChecked():
                return v
        return next(iter(self._buttons))

    def set_value(self, value: str) -> None:
        if value in self._buttons:
            self._buttons[value].setChecked(True)

    def set_enabled_value(self, value: str, enabled: bool, tip: str = "") -> None:
        self._buttons[value].setEnabled(enabled)
        self._buttons[value].setToolTip(tip)


class DropZone(QFrame):
    """Accepts dropped files and folders. Emits the local paths."""

    dropped = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setProperty("hover", False)
        self.setMinimumHeight(92)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(14)
        self.icon = QLabel()
        self.icon.setFixedSize(40, 40)
        lay.addWidget(self.icon)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.headline = QLabel("Drop folders or files here")
        self.headline.setObjectName("cardTitle")
        self.sub = QLabel(
            "Images (JPG, PNG, WebP, AVIF, TIFF…) and videos (MP4, MOV, MKV, WebM). Sub-folders included."
        )
        self.sub.setObjectName("hint")
        self.sub.setWordWrap(True)
        col.addWidget(self.headline)
        col.addWidget(self.sub)
        lay.addLayout(col, 1)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(8)
        lay.addLayout(self.buttons)

    def set_theme(self, t: Theme) -> None:
        self.icon.setPixmap(icons.pixmap("upload", t.accent, 40))

    def _set_hover(self, on: bool) -> None:
        self.setProperty("hover", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._set_hover(True)

    def dragLeaveEvent(self, e: QDragLeaveEvent) -> None:
        self._set_hover(False)

    def dropEvent(self, e: QDropEvent) -> None:
        self._set_hover(False)
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.dropped.emit(paths)
            e.acceptProposedAction()


class StepCard(QFrame):
    """A pipeline step: icon, title, hint, optional on/off switch and a body that greys out when off."""

    toggled = Signal(bool)

    def __init__(
        self,
        icon_name: str,
        title: str,
        hint: str = "",
        *,
        switchable: bool = True,
        on: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.icon_name = icon_name
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.icon = QLabel()
        self.icon.setFixedSize(30, 30)
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(self.icon)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.title = QLabel(title)
        self.title.setObjectName("cardTitle")
        texts.addWidget(self.title)
        self.hint = QLabel(hint)
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.hint.setVisible(bool(hint))
        texts.addWidget(self.hint)
        head.addLayout(texts, 1)
        self.switch: Toggle | None = None
        if switchable:
            self.switch = Toggle(on)
            self.switch.setAccessibleName(f"{title} on/off")
            self.switch.toggled.connect(self._on_toggle)
            head.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(head)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(40, 0, 0, 0)
        self.body_layout.setSpacing(8)
        outer.addWidget(self.body)
        self._on_toggle(on if switchable else True, emit=False)

    def is_on(self) -> bool:
        return self.switch.isChecked() if self.switch is not None else True

    def set_on(self, on: bool) -> None:
        if self.switch is not None:
            self.switch.setChecked(on)

    def _on_toggle(self, on: bool, emit: bool = True) -> None:
        self.body.setEnabled(on)
        self.body.setVisible(on)
        self.setProperty("on", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        if emit:
            self.toggled.emit(on)

    def set_theme(self, t: Theme) -> None:
        self.icon.setPixmap(icons.pixmap(self.icon_name, t.accent if self.is_on() else t.muted, 22))
        if self.switch is not None:
            self.switch.set_colors(t)


def row(*widgets: QWidget, stretch_last: bool = False, spacing: int = 8) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for i, x in enumerate(widgets):
        lay.addWidget(x, 1 if stretch_last and i == len(widgets) - 1 else 0)
    if not stretch_last:
        lay.addStretch(1)
    return w


def label(text: str, name: str = "muted") -> QLabel:
    lab = QLabel(text)
    lab.setObjectName(name)
    return lab
