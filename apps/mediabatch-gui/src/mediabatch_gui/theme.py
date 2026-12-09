"""Two themes from one set of tokens; every colour in the stylesheet comes from here."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    bg: str
    surface: str
    surface2: str
    border: str
    text: str
    text2: str
    muted: str
    accent: str
    accent2: str
    ok: str
    warn: str
    err: str
    sel: str
    backdrop: str  # overlay dim, rgba()


DARK = Theme(
    name="dark",
    bg="#02050b",
    surface="#0a1222",
    surface2="#0e1b30",
    border="#1c2a44",
    text="#e8eefb",
    text2="#a9b6cf",
    muted="#6b7a96",
    accent="#22d3ee",
    accent2="#8b5cf6",
    ok="#34d399",
    warn="#fbbf24",
    err="#f87171",
    sel="#13284a",
    backdrop="rgba(2, 5, 11, 170)",
)

LIGHT = Theme(
    name="light",
    bg="#eef2f8",
    surface="#ffffff",
    surface2="#f4f7fc",
    border="#d5deeb",
    text="#0e1726",
    text2="#3d4b63",
    muted="#7a879d",
    accent="#0891b2",
    accent2="#7c3aed",
    ok="#059669",
    warn="#b45309",
    err="#dc2626",
    sel="#dbeafe",
    backdrop="rgba(14, 23, 38, 110)",
)

THEMES = {t.name: t for t in (DARK, LIGHT)}


def stylesheet(t: Theme, assets: dict[str, str] | None = None) -> str:
    a = assets or {}
    grad = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t.accent}, stop:1 {t.accent2})"
    return f"""
* {{ font-size: 13px; }}
QWidget#root, QMainWindow {{ background: {t.bg}; color: {t.text}; }}
QWidget {{ color: {t.text}; }}
QLabel#title {{ font-size: 17px; font-weight: 700; }}
QLabel#subtitle, QLabel#muted {{ color: {t.muted}; }}
QLabel#cardTitle {{ font-weight: 600; font-size: 13px; }}
QLabel#hint {{ color: {t.muted}; font-size: 12px; }}
QLabel#stat {{ color: {t.text2}; }}
QLabel#preview {{ color: {t.text2}; font-family: "JetBrains Mono", "Cascadia Mono", "DejaVu Sans Mono", monospace;
  font-size: 12px; background: {t.surface2}; border: 1px solid {t.border}; border-radius: 8px; padding: 6px 8px; }}
QFrame#header {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QFrame#card, QFrame#panel {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 14px; }}
QFrame#card[on="false"] QLabel#cardTitle {{ color: {t.muted}; }}
QFrame#drop {{ background: {t.surface}; border: 1.5px dashed {t.border}; border-radius: 14px; }}
QFrame#drop[hover="true"] {{ border-color: {t.accent}; background: {t.surface2}; }}
QFrame#overlayCard {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 16px; }}
QFrame#toast {{ background: {t.surface2}; border: 1px solid {t.border}; border-radius: 12px; }}
QPushButton {{ background: {t.surface2}; border: 1px solid {t.border}; border-radius: 9px; padding: 7px 12px;
  color: {t.text}; }}
QPushButton:hover {{ border-color: {t.accent}; }}
QPushButton:focus {{ border-color: {t.accent}; }}
QPushButton:pressed {{ background: {t.sel}; }}
QPushButton:disabled {{ color: {t.muted}; border-color: {t.border}; }}
QPushButton#primary {{ background: {grad}; border: none; color: #04121a; font-weight: 700; padding: 9px 18px; }}
QPushButton#primary:hover {{ background: {grad}; border: 1px solid {t.text}; }}
QPushButton#primary:disabled {{ background: {t.border}; color: {t.muted}; }}
QPushButton#danger {{ color: {t.err}; }}
QPushButton#danger:hover {{ border-color: {t.err}; }}
QPushButton#ghost {{ background: transparent; border: 1px solid transparent; padding: 6px; }}
QPushButton#ghost:hover {{ border-color: {t.border}; background: {t.surface2}; }}
QPushButton#seg {{ border-radius: 7px; padding: 5px 10px; background: transparent; border: 1px solid transparent; }}
QPushButton#seg:checked {{ background: {t.sel}; border: 1px solid {t.accent}; color: {t.text}; font-weight: 600; }}
QPushButton#chip {{ border-radius: 10px; padding: 2px 8px; font-size: 12px; color: {t.text2}; }}
QFrame#segbar {{ background: {t.surface2}; border: 1px solid {t.border}; border-radius: 9px; }}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{ background: {t.surface2}; border: 1px solid {t.border};
  border-radius: 8px; padding: 5px 8px; color: {t.text}; selection-background-color: {t.accent2}; }}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {{ border-color: {t.accent}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{a.get("chevron", "")}"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {t.surface}; border: 1px solid {t.border}; selection-background-color:
  {t.sel}; selection-color: {t.text}; outline: 0; padding: 4px; }}
QLineEdit[invalid="true"] {{ border-color: {t.err}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0;
  border: none; }}
QSlider::groove:horizontal {{ height: 4px; background: {t.border}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {grad}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {t.text}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QProgressBar {{ background: {t.surface2}; border: 1px solid {t.border}; border-radius: 6px; height: 12px;
  text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {grad}; border-radius: 5px; }}
QTableView {{ background: {t.surface}; alternate-background-color: {t.surface2}; border: none;
  gridline-color: transparent; selection-background-color: {t.sel}; selection-color: {t.text}; outline: 0; }}
QTableView::item {{ padding: 4px 6px; border: none; }}
QHeaderView::section {{ background: {t.surface}; color: {t.muted}; border: none; border-bottom: 1px solid {t.border};
  padding: 6px; font-size: 12px; font-weight: 600; }}
QPlainTextEdit {{ background: {t.surface2}; border: 1px solid {t.border}; border-radius: 10px; color: {t.text2};
  font-family: "JetBrains Mono", "Cascadia Mono", "DejaVu Sans Mono", monospace; font-size: 12px; padding: 4px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.border}; border-radius: 4px; min-width: 30px; }}
QSplitter::handle {{ background: transparent; }}
QCheckBox {{ spacing: 8px; color: {t.text2}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; image: url("{a.get("box", "")}"); }}
QCheckBox::indicator:checked {{ image: url("{a.get("check", "")}"); }}
QCheckBox::indicator:disabled {{ opacity: 0.5; }}
QToolTip {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border}; padding: 6px; }}
"""
