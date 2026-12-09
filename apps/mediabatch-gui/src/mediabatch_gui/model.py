"""The file list: a Qt table model over the planned tasks and their results."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt
from PySide6.QtGui import QColor

from mediabatch.media import Kind, kind_of
from mediabatch.pipeline import FileResult, Status

from . import icons
from .theme import Theme

_Index = QModelIndex | QPersistentModelIndex


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"  # pragma: no cover


@dataclass(slots=True)
class Row:
    path: Path
    kind: Kind
    size: int
    status: Status = Status.PENDING
    message: str = ""
    seconds: float = 0.0
    bytes_out: int = 0
    log: list[str] = field(default_factory=list)


class FileModel(QAbstractTableModel):
    COLUMNS = ("", "File", "Type", "Size", "Result", "Time")

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.rows: list[Row] = []
        self._by_path: dict[Path, int] = {}
        self.theme = theme

    def set_theme(self, t: Theme) -> None:
        self.theme = t
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, len(self.COLUMNS) - 1))

    def rowCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.COLUMNS[section]
        return None

    def add(self, paths: list[Path]) -> int:
        """Append new media files; already listed files are ignored. Returns how many were added."""
        fresh = []
        for p in paths:
            key = p.resolve()
            kind = kind_of(p)
            if key in self._by_path or kind is None:
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            fresh.append(Row(p, kind, size))
            self._by_path[key] = -1
        if not fresh:
            return 0
        start = len(self.rows)
        self.beginInsertRows(QModelIndex(), start, start + len(fresh) - 1)
        self.rows.extend(fresh)
        self._reindex()
        self.endInsertRows()
        return len(fresh)

    def clear(self) -> None:
        self.beginResetModel()
        self.rows.clear()
        self._by_path.clear()
        self.endResetModel()

    def _reindex(self) -> None:
        self._by_path = {r.path.resolve(): i for i, r in enumerate(self.rows)}

    def paths(self) -> list[Path]:
        return [r.path for r in self.rows]

    def reset_status(self) -> None:
        for r in self.rows:
            r.status, r.message, r.seconds, r.bytes_out, r.log = Status.PENDING, "", 0.0, 0, []
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, len(self.COLUMNS) - 1))

    def row_for(self, path: Path) -> int:
        return self._by_path.get(path.resolve(), -1)

    def set_running(self, path: Path) -> None:
        i = self.row_for(path)
        if i >= 0:
            self.rows[i].status = Status.RUNNING
            self.rows[i].message = "working…"
            self._changed(i)

    def set_result(self, r: FileResult) -> None:
        i = self.row_for(r.task.src)
        if i < 0:
            return
        row = self.rows[i]
        row.status, row.message, row.seconds, row.bytes_out = r.status, r.message, r.seconds, r.bytes_out
        row.log = list(r.log)
        if r.status is Status.OK and r.bytes_in:
            outs = ", ".join(o.path.name for o in r.task.outputs)
            row.message = f"{outs}  ·  {human_size(r.bytes_out)}"
        self._changed(i)

    def _changed(self, i: int) -> None:
        self.dataChanged.emit(self.index(i, 0), self.index(i, len(self.COLUMNS) - 1))

    def counts(self) -> dict[Status, int]:
        out = dict.fromkeys(Status, 0)
        for r in self.rows:
            out[r.status] += 1
        return out

    def data(self, index: _Index, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        col = index.column()
        t = self.theme
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 1:
                return row.path.name
            if col == 2:
                return "Video" if row.kind is Kind.VIDEO else "Image"
            if col == 3:
                return human_size(row.size)
            if col == 4:
                return row.message or ("waiting" if row.status is Status.PENDING else row.status.value)
            if col == 5:
                return f"{row.seconds:.2f}s" if row.seconds else ""
        if role == Qt.ItemDataRole.DecorationRole:
            if col == 0:
                name, color = {
                    Status.PENDING: ("clock", t.muted),
                    Status.RUNNING: ("spin", t.accent),
                    Status.OK: ("check", t.ok),
                    Status.SKIPPED: ("skip", t.muted),
                    Status.FAILED: ("x", t.err),
                    Status.CANCELLED: ("stop", t.warn),
                }[row.status]
                return icons.icon(name, color, 16)
            if col == 1:
                return icons.icon("film" if row.kind is Kind.VIDEO else "image", t.text2, 16)
        if role == Qt.ItemDataRole.ForegroundRole:
            if col == 4 and row.status is Status.FAILED:
                return QColor(t.err)
            if col in (2, 3, 5) or (col == 4 and row.status in (Status.PENDING, Status.SKIPPED)):
                return QColor(t.muted)
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(row.path) if col == 1 else (row.message or None)
        if role == Qt.ItemDataRole.TextAlignmentRole and col in (3, 5):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None
