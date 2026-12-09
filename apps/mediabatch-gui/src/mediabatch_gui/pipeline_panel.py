"""The right-hand column: one card per pipeline step, producing a ``Pipeline``."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mediabatch import background
from mediabatch.encode import Format, avif_available
from mediabatch.imageops import Corner
from mediabatch.naming import NameContext, render, validate_pattern
from mediabatch.pipeline import Pipeline
from mediabatch.presets import PRESETS, Fit
from mediabatch.video import find_ffmpeg

from . import icons
from .theme import Theme
from .widgets import Segmented, StepCard, label, row

CUSTOM = "__custom__"


def _slider(lo: int, hi: int, value: int) -> QSlider:
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(lo, hi)
    s.setValue(value)
    s.setMinimumWidth(140)
    return s


def _spin(lo: int, hi: int, value: int, suffix: str = "") -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(value)
    s.setSuffix(suffix)
    s.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
    s.setFixedWidth(84)
    s.setAlignment(Qt.AlignmentFlag.AlignRight)
    return s


class PipelinePanel(QWidget):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sample: Path | None = None
        self._theme: Theme | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(10)

        # resize
        self.resize_card = StepCard(
            "resize", "Resize", "Fit each picture to a social size. Never upscales unless you ask."
        )
        self.preset = QComboBox()
        for key, p in PRESETS.items():
            self.preset.addItem(f"{p.label}  ·  {p.width}×{p.height}", key)
        self.preset.addItem("Custom size", CUSTOM)
        self.preset.setMinimumWidth(240)
        self.width_spin = _spin(16, 10000, 1200, " px")
        self.height_spin = _spin(16, 10000, 630, " px")
        self.custom_row = row(label("W"), self.width_spin, label("H"), self.height_spin)
        self.fit = Segmented([("cover", "Fill && crop"), ("contain", "Fit inside"), ("pad", "Pad")], "cover")
        self.upscale = QCheckBox("Allow upscaling small pictures")
        for w in (self.preset, self.custom_row, self.fit, self.upscale):
            self.resize_card.body_layout.addWidget(w)
        lay.addWidget(self.resize_card)

        # format
        self.format_card = StepCard("layers", "Format & quality", switchable=False)
        self.format = Segmented(
            [("keep", "Keep"), ("webp", "WebP"), ("avif", "AVIF"), ("jpeg", "JPEG"), ("png", "PNG")], "webp"
        )
        if not avif_available():
            self.format.set_enabled_value("avif", False, "This Pillow build has no AVIF encoder")
        self.quality = _slider(30, 100, 82)
        self.quality_label = label("82", "stat")
        self.quality_label.setFixedWidth(28)
        self.format_card.body_layout.addWidget(self.format)
        self.format_card.body_layout.addWidget(
            row(label("Quality"), self.quality, self.quality_label, stretch_last=False)
        )
        lay.addWidget(self.format_card)

        # watermark
        self.wm_card = StepCard("stamp", "Watermark", "Place your logo on every image.", on=False)
        self.logo_path = QLineEdit()
        self.logo_path.setPlaceholderText("logo.png (transparent PNG works best)")
        self.logo_btn = QPushButton("Choose…")
        self.corner = QComboBox()
        for c in Corner:
            self.corner.addItem(c.value.replace("-", " ").capitalize(), c.value)
        self.corner.setCurrentIndex(list(Corner).index(Corner.BOTTOM_RIGHT))
        self.wm_size = _slider(5, 60, 18)
        self.wm_opacity = _slider(10, 100, 85)
        self.wm_card.body_layout.addWidget(row(self.logo_btn, self.logo_path, stretch_last=True))
        self.wm_card.body_layout.addWidget(row(label("Corner"), self.corner))
        self.wm_card.body_layout.addWidget(
            row(label("Size"), self.wm_size, label("Opacity"), self.wm_opacity)
        )
        lay.addWidget(self.wm_card)

        # privacy
        self.exif_card = StepCard(
            "shield",
            "Strip metadata",
            "Removes EXIF, GPS location, camera serials and ICC. Orientation is kept.",
        )
        lay.addWidget(self.exif_card)

        # rename
        self.rename_card = StepCard(
            "cursor", "Rename", "Tokens: {stem} {n:03} {preset} {w} {h} {date} {parent} {ext}", on=False
        )
        self.pattern = QLineEdit("{parent}_{n:03}_{preset}")
        self.pattern.setAccessibleName("Rename pattern")
        self.rename_preview = QLabel()
        self.rename_preview.setObjectName("preview")
        self.rename_preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.keep_tree = QCheckBox("Mirror sub-folders in the output")
        self.keep_tree.setChecked(True)
        for w in (self.pattern, self.rename_preview, self.keep_tree):
            self.rename_card.body_layout.addWidget(w)
        lay.addWidget(self.rename_card)

        # video
        self.video_card = StepCard("clapper", "Video", "Poster frames and looping GIF previews via ffmpeg.")
        self.thumb = QCheckBox("Thumbnail at")
        self.thumb.setChecked(True)
        self.thumb_at = _spin(0, 100, 25, " %")
        self.gif = QCheckBox("GIF preview")
        self.gif.setChecked(True)
        self.gif_len = _spin(1, 30, 3, " s")
        self.gif_fps = _spin(4, 30, 12, " fps")
        self.gif_width = _spin(120, 1280, 480, " px")
        self.video_card.body_layout.addWidget(row(self.thumb, self.thumb_at))
        self.video_card.body_layout.addWidget(row(self.gif, self.gif_len, self.gif_fps, self.gif_width))
        self.ffmpeg_hint = label("", "hint")
        self.ffmpeg_hint.setWordWrap(True)
        self.video_card.body_layout.addWidget(self.ffmpeg_hint)
        lay.addWidget(self.video_card)

        # background removal
        has_rembg = background.available()
        self.bg_card = StepCard(
            "scissors",
            "Remove background",
            "Cuts out the subject with the rembg model (loaded on first use)."
            if has_rembg
            else "Optional: pip install 'mediabatch-core[rembg]' to enable.",
            on=False,
        )
        if not has_rembg and self.bg_card.switch is not None:
            self.bg_card.switch.setEnabled(False)
        lay.addWidget(self.bg_card)
        lay.addStretch(1)

        self._wire()
        self._refresh()

    # ---- wiring -----------------------------------------------------------------------------------
    def _wire(self) -> None:
        for sig in (
            self.preset.currentIndexChanged,
            self.corner.currentIndexChanged,
            self.quality.valueChanged,
            self.wm_size.valueChanged,
            self.wm_opacity.valueChanged,
            self.width_spin.valueChanged,
            self.height_spin.valueChanged,
            self.thumb_at.valueChanged,
            self.gif_len.valueChanged,
            self.gif_fps.valueChanged,
            self.gif_width.valueChanged,
        ):
            sig.connect(self._refresh)
        for sig2 in (self.pattern.textChanged, self.logo_path.textChanged):
            sig2.connect(self._refresh)
        for box in (self.upscale, self.keep_tree, self.thumb, self.gif):
            box.toggled.connect(self._refresh)
        for card in self.cards():
            card.toggled.connect(self._refresh)
            card.toggled.connect(lambda _on, c=card: self._theme and c.set_theme(self._theme))
        self.fit.changed.connect(self._refresh)
        self.format.changed.connect(self._refresh)
        self.logo_btn.clicked.connect(self._pick_logo)

    def cards(self) -> list[StepCard]:
        return [
            self.resize_card,
            self.format_card,
            self.wm_card,
            self.exif_card,
            self.rename_card,
            self.video_card,
            self.bg_card,
        ]

    def _pick_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose a logo",
            "",
            "Images (*.png *.webp *.jpg *.jpeg)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            self.logo_path.setText(path)
            self.logo_path.setCursorPosition(0)

    def set_sample(self, path: Path | None) -> None:
        self._sample = path
        self._refresh()

    def _refresh(self) -> None:
        custom = self.preset.currentData() == CUSTOM
        self.custom_row.setVisible(custom)
        self.quality_label.setText(str(self.quality.value()))
        fmt = self.format.value()
        self.quality.setEnabled(fmt not in ("png", "keep"))
        ff = find_ffmpeg()
        self.ffmpeg_hint.setText("" if ff else "ffmpeg not found on PATH — videos will be listed as failed.")
        self.ffmpeg_hint.setVisible(not ff)
        self.thumb_at.setEnabled(self.thumb.isChecked())
        for w in (self.gif_len, self.gif_fps, self.gif_width):
            w.setEnabled(self.gif.isChecked())
        try:
            validate_pattern(self.pattern.text())
            ok = True
        except ValueError as exc:
            ok = False
            self.rename_preview.setText(f"⚠ {exc}")
        self.pattern.setProperty("invalid", "false" if ok else "true")
        self.pattern.style().unpolish(self.pattern)
        self.pattern.style().polish(self.pattern)
        if ok:
            self.rename_preview.setText(self._preview())
        self.changed.emit()

    def _preview(self) -> str:
        src = self._sample or Path("summer/IMG_0421.jpg")
        p = self.pipeline(validate=False)
        frame = p.frame
        stem = render(
            p.rename,
            NameContext(
                src=src,
                index=1,
                preset=p.preset or (f"{frame[0]}x{frame[1]}" if frame else "orig"),
                width=frame[0] if frame else 0,
                height=frame[1] if frame else 0,
                day=date.today(),
            ),
        )
        ext = p.format.suffix or src.suffix.lower()
        return f"{src.name}  →  {stem}{ext}"

    # ---- model --------------------------------------------------------------------------------------
    def pipeline(self, *, validate: bool = True) -> Pipeline:
        custom = self.preset.currentData() == CUSTOM
        on = self.resize_card.is_on()
        p = Pipeline(
            preset=(None if custom else str(self.preset.currentData())) if on else None,
            width=self.width_spin.value() if on and custom else None,
            height=self.height_spin.value() if on and custom else None,
            fit=Fit(self.fit.value()),
            upscale=self.upscale.isChecked(),
            format=Format(self.format.value()),
            quality=self.quality.value(),
            watermark=self.logo_path.text().strip() or None if self.wm_card.is_on() else None,
            watermark_corner=Corner(str(self.corner.currentData())),
            watermark_scale=self.wm_size.value() / 100,
            watermark_opacity=self.wm_opacity.value() / 100,
            strip_exif=self.exif_card.is_on(),
            remove_background=self.bg_card.is_on(),
            rename=self.pattern.text() if self.rename_card.is_on() else "{stem}",
            keep_tree=self.keep_tree.isChecked(),
            video_thumbnail=self.video_card.is_on() and self.thumb.isChecked(),
            thumbnail_at=self.thumb_at.value() / 100,
            video_gif=self.video_card.is_on() and self.gif.isChecked(),
            gif_duration=float(self.gif_len.value()),
            gif_fps=self.gif_fps.value(),
            gif_width=self.gif_width.value(),
        )
        if validate:
            if self.wm_card.is_on() and p.watermark is None:
                raise ValueError("Watermark is on, but no logo is chosen.")
            p.validate()
        return p

    def load(self, p: Pipeline) -> None:
        """Set every control from a saved pipeline."""
        self.resize_card.set_on(p.frame is not None)
        if p.preset is not None:
            self.preset.setCurrentIndex(self.preset.findData(p.preset))
        elif p.width and p.height:
            self.preset.setCurrentIndex(self.preset.findData(CUSTOM))
            self.width_spin.setValue(p.width)
            self.height_spin.setValue(p.height)
        self.fit.set_value(p.fit.value)
        self.upscale.setChecked(p.upscale)
        self.format.set_value(p.format.value)
        self.quality.setValue(p.quality)
        self.wm_card.set_on(p.watermark is not None)
        self.logo_path.setText(p.watermark or "")
        self.logo_path.setCursorPosition(len(self.logo_path.text()))
        self.logo_path.setToolTip(p.watermark or "")
        self.corner.setCurrentIndex(self.corner.findData(p.watermark_corner.value))
        self.wm_size.setValue(round(p.watermark_scale * 100))
        self.wm_opacity.setValue(round(p.watermark_opacity * 100))
        self.exif_card.set_on(p.strip_exif)
        self.rename_card.set_on(p.rename != "{stem}")
        if p.rename != "{stem}":
            self.pattern.setText(p.rename)
        self.keep_tree.setChecked(p.keep_tree)
        self.thumb.setChecked(p.video_thumbnail)
        self.gif.setChecked(p.video_gif)
        self.video_card.set_on(p.video_thumbnail or p.video_gif)
        self.thumb_at.setValue(round(p.thumbnail_at * 100))
        self.gif_len.setValue(round(p.gif_duration))
        self.gif_fps.setValue(p.gif_fps)
        self.gif_width.setValue(p.gif_width)
        self._refresh()

    def set_theme(self, t: Theme) -> None:
        self._theme = t
        for c in self.cards():
            c.set_theme(t)
        self.logo_btn.setIcon(icons.icon("folder-open", t.text2, 16))
