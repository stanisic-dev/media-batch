# PyInstaller spec: one windowed executable, no console. Run from the repo root:
#   uv run --with pyinstaller pyinstaller --noconfirm packaging/media-batch.spec
# ruff: noqa
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
ICON = str(ROOT / "packaging" / "media-batch.ico")

# Qt modules the app never imports; leaving them out keeps the exe around 60 MB smaller.
EXCLUDES = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtMultimedia", "PySide6.QtNetwork", "PySide6.QtPdf", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtSql", "PySide6.QtTest", "tkinter", "rembg", "onnxruntime",
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT / "packages" / "mediabatch-core" / "src"), str(ROOT / "apps" / "mediabatch-gui" / "src")],
    hiddenimports=["PySide6.QtSvg"],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="media-batch",
    console=False,
    icon=ICON,
    version=str(ROOT / "packaging" / "version.txt") if sys.platform == "win32" else None,
    upx=False,
    runtime_tmpdir=None,
)
if sys.platform == "darwin":
    app = BUNDLE(exe, name="media-batch.app", icon=None, bundle_identifier="dev.stanisic.media-batch")
