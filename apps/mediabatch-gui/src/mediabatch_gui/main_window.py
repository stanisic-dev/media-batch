"""The main window: files on the left, pipeline on the right, run bar at the bottom."""

from __future__ import annotations

import contextlib
from pathlib import Path

from PySide6.QtCore import QItemSelection, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from mediabatch import __version__
from mediabatch.media import discover
from mediabatch.pipeline import FileResult, Pipeline, Status, Task
from mediabatch.runner import Summary, default_workers

from . import icons
from .controller import BatchController
from .model import FileModel, human_size
from .overlay import ConfirmOverlay, Toast
from .pipeline_panel import PipelinePanel
from .theme import DARK, THEMES, Theme, stylesheet
from .widgets import DropZone, label


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings = settings or QSettings("stanisic-dev", "media-batch")
        self.theme: Theme = THEMES.get(str(self.settings.value("theme", "dark")), DARK)
        self.setWindowTitle("media-batch")
        self.setWindowIcon(icons.app_icon())
        self.resize(1360, 860)
        self.setMinimumSize(QSize(980, 640))
        self.controller = BatchController()
        self.model = FileModel(self.theme)
        self._batch_log: list[str] = []
        self._showing: Path | None = None
        self._last_summary: Summary | None = None

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._header())

        body = QSplitter(Qt.Orientation.Horizontal)
        body.setChildrenCollapsible(False)
        body.setHandleWidth(12)
        body.addWidget(self._files_column())
        body.addWidget(self._pipeline_column())
        body.setStretchFactor(0, 3)
        body.setStretchFactor(1, 2)
        body.setSizes([800, 520])
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(16, 14, 16, 0)
        wl.addWidget(body)
        outer.addWidget(wrap, 1)
        self.run_bar = self._run_bar()
        outer.addWidget(self.run_bar)

        self.overlay = ConfirmOverlay(root, self.theme)
        self.toast = Toast(root, self.theme)
        self.toast.bottom_offset = self.run_bar.sizeHint().height() + 16

        self.controller.file_started.connect(self._on_started)
        self.controller.file_finished.connect(self._on_finished)
        self.controller.batch_finished.connect(self._on_batch_done)
        self.controller.batch_failed.connect(lambda msg: self.toast.show_message(msg, "error"))
        self.panel.changed.connect(self._save_pipeline_later)
        QShortcut(QKeySequence("Ctrl+O"), self, self._add_folder)
        QShortcut(QKeySequence("Ctrl+Return"), self, self._run_clicked)
        QShortcut(QKeySequence("Ctrl+T"), self, self.toggle_theme)

        self._restore()
        self.apply_theme(self.theme)
        self._show_batch_log()
        self._update_state()

    # ---- layout -----------------------------------------------------------------------------------
    def _header(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("header")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 10, 14, 10)
        lay.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(icons.render_svg(icons.MARK_SVG, 34))
        lay.addWidget(mark)
        col = QVBoxLayout()
        col.setSpacing(0)
        title = QLabel("media-batch")
        title.setObjectName("title")
        sub = label(f"Batch images and videos for every channel  ·  v{__version__}", "subtitle")
        col.addWidget(title)
        col.addWidget(sub)
        lay.addLayout(col)
        lay.addStretch(1)
        self.counts_label = label("", "stat")
        lay.addWidget(self.counts_label)
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("ghost")
        self.theme_btn.setToolTip("Switch theme (Ctrl+T)")
        self.theme_btn.setAccessibleName("Switch theme")
        self.theme_btn.setIconSize(QSize(20, 20))
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        lay.addWidget(self.theme_btn)
        return bar

    def _files_column(self) -> QWidget:
        col = QWidget()
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.drop = DropZone()
        self.drop.dropped.connect(self.add_paths)
        self.add_files_btn = QPushButton("Files")
        self.add_folder_btn = QPushButton("Folder")
        self.clear_btn = QPushButton("Clear")
        for b in (self.add_files_btn, self.add_folder_btn, self.clear_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.drop.buttons.addWidget(b)
        self.add_files_btn.clicked.connect(self._add_files)
        self.add_folder_btn.clicked.connect(self._add_folder)
        self.clear_btn.clicked.connect(self._clear_clicked)
        lay.addWidget(self.drop)

        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(10)
        table_panel = QFrame()
        table_panel.setObjectName("panel")
        tl = QVBoxLayout(table_panel)
        tl.setContentsMargins(6, 6, 6, 6)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        hh = self.table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hh.resizeSection(0, 34)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hh.resizeSection(1, 230)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.selectionModel().selectionChanged.connect(self._on_select)
        tl.addWidget(self.table)
        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.addStretch(1)
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(self.empty_icon)
        et = QLabel("No files yet")
        et.setObjectName("cardTitle")
        et.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(et)
        eh = label(
            "Drop a folder above or press Ctrl+O. Every file gets a row with its status and result.", "hint"
        )
        eh.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eh.setWordWrap(True)
        el.addWidget(eh)
        el.addStretch(1)
        tl.addWidget(self.empty, 1)
        split.addWidget(table_panel)

        log_panel = QFrame()
        log_panel.setObjectName("panel")
        ll = QVBoxLayout(log_panel)
        ll.setContentsMargins(12, 10, 12, 12)
        ll.setSpacing(8)
        head = QHBoxLayout()
        self.log_icon = QLabel()
        head.addWidget(self.log_icon)
        self.log_title = QLabel("Batch log")
        self.log_title.setObjectName("cardTitle")
        head.addWidget(self.log_title, 1)
        self.batch_log_btn = QPushButton("Show batch log")
        self.batch_log_btn.setObjectName("chip")
        self.batch_log_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.batch_log_btn.clicked.connect(self._show_batch_log)
        head.addWidget(self.batch_log_btn)
        ll.addLayout(head)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Each file reports every step here. Select a file to see only its log.")
        self.log.setMaximumBlockCount(5000)
        ll.addWidget(self.log)
        split.addWidget(log_panel)
        split.setSizes([460, 200])
        lay.addWidget(split, 1)
        return col

    def _pipeline_column(self) -> QWidget:
        col = QWidget()
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        title = QLabel("Pipeline")
        title.setObjectName("cardTitle")
        lay.addWidget(title)
        self.panel = PipelinePanel()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.panel)
        scroll.setMinimumWidth(430)
        lay.addWidget(scroll, 1)
        return col

    def _run_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("header")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(12)
        self.out_icon = QLabel()
        lay.addWidget(self.out_icon)
        self.out_dir = QLineEdit(str(Path.home() / "media-batch-out"))
        self.out_dir.setAccessibleName("Output folder")
        self.out_dir.setMinimumWidth(220)
        lay.addWidget(self.out_dir, 2)
        self.out_btn = QPushButton("Choose…")
        self.out_btn.clicked.connect(self._pick_out)
        lay.addWidget(self.out_btn)
        lay.addWidget(label("Threads"))
        self.workers = QSpinBox()
        self.workers.setRange(1, 32)
        self.workers.setValue(default_workers())
        self.workers.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.workers.setFixedWidth(48)
        self.workers.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.workers)
        prog = QVBoxLayout()
        prog.setSpacing(4)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setFixedHeight(12)
        self.stat = label("Ready", "stat")
        prog.addWidget(self.progress)
        prog.addWidget(self.stat)
        lay.addLayout(prog, 3)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.clicked.connect(self._cancel_clicked)
        self.run_btn = QPushButton("Run batch")
        self.run_btn.setObjectName("primary")
        self.run_btn.setIconSize(QSize(16, 16))
        self.run_btn.setToolTip("Ctrl+Enter")
        self.run_btn.clicked.connect(self._run_clicked)
        for b in (self.cancel_btn, self.run_btn, self.out_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.cancel_btn)
        lay.addWidget(self.run_btn)
        return bar

    # ---- theme ------------------------------------------------------------------------------------
    def apply_theme(self, t: Theme) -> None:
        self.theme = t
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(stylesheet(t, icons.stylesheet_assets(t.name, t.accent, t.muted, t.surface)))
        self.model.set_theme(t)
        self.panel.set_theme(t)
        self.drop.set_theme(t)
        self.overlay.set_theme(t)
        self.toast.set_theme(t)
        self.theme_btn.setIcon(icons.icon("sun" if t.name == "dark" else "moon", t.text2, 20))
        self.add_files_btn.setIcon(icons.icon("file-plus", t.text2, 16))
        self.add_folder_btn.setIcon(icons.icon("folder-plus", t.text2, 16))
        self.clear_btn.setIcon(icons.icon("trash", t.text2, 16))
        self.out_btn.setIcon(icons.icon("folder-open", t.text2, 16))
        self.cancel_btn.setIcon(icons.icon("stop", t.err, 16))
        self.run_btn.setIcon(icons.icon("play", "#04121a", 16))
        self.out_icon.setPixmap(icons.pixmap("save", t.muted, 18))
        self.empty_icon.setPixmap(icons.pixmap("image", t.muted, 44))
        self.log_icon.setPixmap(icons.pixmap("list", t.accent, 18))
        self.batch_log_btn.setIcon(icons.icon("list", t.text2, 14))
        self.settings.setValue("theme", t.name)

    def toggle_theme(self) -> None:
        self.apply_theme(THEMES["light" if self.theme.name == "dark" else "dark"])

    # ---- files ------------------------------------------------------------------------------------
    def add_paths(self, paths: list[Path]) -> int:
        if self.controller.running:
            self.toast.show_message("Wait for the batch to finish before adding files.", "warn")
            return 0
        found = discover(paths)
        added = self.model.add(found)
        if found and not added:
            self.toast.show_message("Those files are already in the list.", "info")
        elif not found:
            self.toast.show_message("No images or videos in what you dropped.", "warn")
        else:
            self.toast.show_message(f"Added {added} file{'s' if added != 1 else ''}.", "ok", 2200)
        self.panel.set_sample(self.model.rows[0].path if self.model.rows else None)
        self._update_state()
        return added

    def _add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Add files",
            "",
            "Media (*.jpg *.jpeg *.png *.webp *.avif *.tif *.tiff *.bmp *.gif *.mp4 *.mov "
            "*.m4v *.mkv *.webm *.avi)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if files:
            self.add_paths([Path(f) for f in files])

    def _add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Add a folder", "", QFileDialog.Option.DontUseNativeDialog | QFileDialog.Option.ShowDirsOnly
        )
        if folder:
            self.add_paths([Path(folder)])

    def _pick_out(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Output folder", self.out_dir.text(), QFileDialog.Option.DontUseNativeDialog
        )
        if folder:
            self.out_dir.setText(folder)

    def _clear_clicked(self) -> None:
        if not self.model.rows:
            return
        n = len(self.model.rows)
        self.overlay.ask(
            "Clear the file list?",
            f"{n} file{'s' if n != 1 else ''} will be removed from the list. Nothing on disk is deleted.",
            ok="Clear list",
            cancel="Keep files",
            on_ok=self.clear,
            icon="trash",
        )

    def clear(self) -> None:
        self.model.clear()
        self._batch_log.clear()
        self.log.clear()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.stat.setText("Ready")
        self.panel.set_sample(None)
        self._update_state()

    # ---- run --------------------------------------------------------------------------------------
    def _run_clicked(self) -> None:
        if self.controller.running or not self.model.rows:
            if not self.model.rows:
                self.toast.show_message("Add some files first.", "warn")
            return
        try:
            pipeline = self.panel.pipeline()
        except ValueError as exc:
            self.toast.show_message(str(exc), "error", 5000)
            return
        out = Path(self.out_dir.text().strip()).expanduser()
        if not self.out_dir.text().strip():
            self.toast.show_message("Choose an output folder.", "warn")
            return
        self.start(pipeline, out)

    def start(self, pipeline: Pipeline, out: Path) -> list[Task]:
        self.model.reset_status()
        self._batch_log.clear()
        self._show_batch_log()
        try:
            tasks = self.controller.start(self.model.paths(), pipeline, out, self.workers.value())
        except (ValueError, RuntimeError, OSError) as exc:
            self.toast.show_message(str(exc), "error", 5000)
            return []
        self.progress.setRange(0, max(1, len(tasks)))
        self.progress.setValue(0)
        self._append(f"▶ {len(tasks)} files · {self.workers.value()} threads · output {out}")
        self.stat.setText(f"0 / {len(tasks)}")
        self._update_state()
        return tasks

    def _cancel_clicked(self) -> None:
        if not self.controller.running:
            return
        done = self.progress.value()
        total = self.progress.maximum()
        self.overlay.ask(
            "Stop this batch?",
            f"{done} of {total} files are done and stay on disk. Files in progress are stopped cleanly; "
            "nothing is left half-written.",
            ok="Stop batch",
            cancel="Keep going",
            on_ok=self.controller.cancel,
            icon="alert",
        )

    def _on_started(self, task: Task) -> None:
        self.model.set_running(task.src)

    def _on_finished(self, r: FileResult, done: int, total: int) -> None:
        self.model.set_result(r)
        self.progress.setValue(done)
        mark = {Status.OK: "✓", Status.SKIPPED: "–", Status.FAILED: "✗"}.get(r.status, "■")
        self._append(f"{mark} {r.task.src.name}: {r.message} ({r.seconds:.2f}s)")
        c = self.model.counts()
        failed = f" · {c[Status.FAILED]} failed" if c[Status.FAILED] else ""
        self.stat.setText(f"{done} / {total}{failed}")
        if self._showing == r.task.src:
            self._show_file_log(r.task.src)
        self._update_counts()

    def _on_batch_done(self, s: Summary) -> None:
        self._last_summary = s
        size = f"{human_size(s.bytes_in)} → {human_size(s.bytes_out)}"
        text = (
            f"{s.ok} done · {s.skipped} skipped · {s.failed} failed"
            + (f" · {s.cancelled} cancelled" if s.cancelled else "")
            + f" · {size} · {s.seconds:.1f}s"
        )
        self.stat.setText(text)
        self._append(f"■ {text}")
        if s.was_cancelled:
            self.toast.show_message(f"Stopped. {s.ok} files finished.", "warn")
        elif s.failed:
            self.toast.show_message(
                f"Finished with {s.failed} failed file(s). Select one to see why.", "error", 6000
            )
        else:
            self.toast.show_message(f"All {s.ok} files done in {s.seconds:.1f}s.", "ok")
        self._update_state()

    # ---- log --------------------------------------------------------------------------------------
    def _append(self, line: str) -> None:
        self._batch_log.append(line)
        if self._showing is None:
            self.log.appendPlainText(line)

    def _show_batch_log(self) -> None:
        self._showing = None
        self.log_title.setText("Batch log")
        self.log.setPlainText("\n".join(self._batch_log))
        self.log.moveCursor(self.log.textCursor().MoveOperation.End)
        self.batch_log_btn.setVisible(False)
        self.table.clearSelection()

    def _show_file_log(self, path: Path) -> None:
        i = self.model.row_for(path)
        if i < 0:
            return
        row = self.model.rows[i]
        self._showing = path
        self.log_title.setText(f"Log · {row.path.name}")
        lines = [str(row.path), *row.log] if row.log else [str(row.path), f"status: {row.status.value}"]
        if row.status is Status.FAILED and row.message not in "\n".join(lines):
            lines.append(row.message)
        self.log.setPlainText("\n".join(lines))
        self.batch_log_btn.setVisible(True)

    def _on_select(self, selected: QItemSelection, _deselected: QItemSelection) -> None:
        idx = selected.indexes()
        if idx:
            self._show_file_log(self.model.rows[idx[0].row()].path)

    # ---- state ------------------------------------------------------------------------------------
    def _update_counts(self) -> None:
        rows = self.model.rows
        images = sum(r.kind.value == "image" for r in rows)
        videos = len(rows) - images
        total = sum(r.size for r in rows)
        self.counts_label.setText(f"{images} images · {videos} videos · {human_size(total)}" if rows else "")

    def _update_state(self) -> None:
        running = self.controller.running
        has = bool(self.model.rows)
        self.run_btn.setEnabled(has and not running)
        self.cancel_btn.setVisible(running)
        self.panel.setEnabled(not running)
        for w in (
            self.add_files_btn,
            self.add_folder_btn,
            self.clear_btn,
            self.out_dir,
            self.out_btn,
            self.workers,
        ):
            w.setEnabled(not running)
        self.clear_btn.setEnabled(has and not running)
        self.table.setVisible(has)
        self.empty.setVisible(not has)
        self.drop.headline.setText("Drop more folders or files" if has else "Drop folders or files here")
        self._update_counts()

    # ---- persistence ------------------------------------------------------------------------------
    def _restore(self) -> None:
        raw = self.settings.value("pipeline")
        if isinstance(raw, str) and raw:
            with contextlib.suppress(ValueError, TypeError):
                self.panel.load(Pipeline.from_json(raw))
        out = self.settings.value("out_dir")
        if isinstance(out, str) and out:
            self.out_dir.setText(out)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._save_pipeline)

    def _save_pipeline_later(self) -> None:
        if hasattr(self, "_save_timer"):
            self._save_timer.start()

    def _save_pipeline(self) -> None:
        p = self.panel.pipeline(validate=False)
        if p.watermark and not Path(p.watermark).is_file():
            p.watermark = None
        self.settings.setValue("pipeline", p.to_json())
        self.settings.setValue("out_dir", self.out_dir.text())

    def resizeEvent(self, e: QResizeEvent) -> None:
        super().resizeEvent(e)
        if self.toast.isVisible():
            root = self.centralWidget()
            if root is not None:
                self.toast.move(
                    root.width() - self.toast.width() - 20, root.height() - self.toast.height() - 20
                )

    def closeEvent(self, e: QCloseEvent) -> None:
        if self.controller.running:
            e.ignore()
            self.overlay.ask(
                "Quit while a batch is running?",
                "The batch is stopped first. Finished files stay on disk.",
                ok="Stop and quit",
                cancel="Keep going",
                on_ok=self._stop_and_quit,
                icon="stop",
            )
            return
        self._save_pipeline()
        super().closeEvent(e)

    def _stop_and_quit(self) -> None:
        self.controller.cancel()
        self.controller.wait(10)
        self.close()
