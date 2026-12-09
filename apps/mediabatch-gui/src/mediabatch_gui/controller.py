"""Runs a batch off the GUI thread and turns runner callbacks into Qt signals."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from mediabatch.pipeline import Pipeline, Processor, Task, plan
from mediabatch.runner import BatchRunner, Event, EventKind, Summary


class BatchController(QObject):
    # Signals emitted from worker threads are queued onto the GUI thread by Qt.
    file_started = Signal(object)  # Task
    file_finished = Signal(object, int, int)  # FileResult, done, total
    batch_finished = Signal(object)  # Summary
    batch_failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._runner: BatchRunner | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, files: list[Path], pipeline: Pipeline, out_dir: Path, workers: int) -> list[Task]:
        """Plan and start. Raises ``ValueError``/``RuntimeError`` synchronously for bad settings."""
        if self.running:
            raise RuntimeError("a batch is already running")
        tasks = plan(files, pipeline, out_dir)
        processor = Processor(pipeline)
        self._runner = BatchRunner(processor, tasks, workers=workers, on_event=self._on_event)
        runner = self._runner

        def work() -> None:
            try:
                summary: Summary = runner.run()
            except Exception as exc:  # pragma: no cover - runner isolates per-file errors
                self.batch_failed.emit(f"{type(exc).__name__}: {exc}")
                return
            self.batch_finished.emit(summary)

        self._thread = threading.Thread(target=work, name="mediabatch-batch", daemon=True)
        self._thread.start()
        return tasks

    def cancel(self) -> None:
        if self._runner is not None:
            self._runner.cancel()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _on_event(self, e: Event) -> None:
        if e.kind is EventKind.STARTED:
            self.file_started.emit(e.task)
        elif e.result is not None:
            self.file_finished.emit(e.result, e.done, e.total)
