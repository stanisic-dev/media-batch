"""Run a planned batch on a thread pool with progress events and cancel."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from enum import StrEnum

from .cancel import CancelToken
from .pipeline import FileResult, Processor, Status, Task


class EventKind(StrEnum):
    STARTED = "started"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class Event:
    kind: EventKind
    task: Task
    result: FileResult | None = None
    done: int = 0
    total: int = 0


@dataclass(slots=True)
class Summary:
    total: int = 0
    ok: int = 0
    failed: int = 0
    skipped: int = 0
    cancelled: int = 0
    seconds: float = 0.0
    bytes_in: int = 0
    bytes_out: int = 0
    results: list[FileResult] = field(default_factory=list)

    @property
    def was_cancelled(self) -> bool:
        return self.cancelled > 0

    def add(self, r: FileResult) -> None:
        self.results.append(r)
        self.bytes_in += r.bytes_in
        self.bytes_out += r.bytes_out
        if r.status is Status.OK:
            self.ok += 1
        elif r.status is Status.FAILED:
            self.failed += 1
        elif r.status is Status.SKIPPED:
            self.skipped += 1
        else:
            self.cancelled += 1


def default_workers() -> int:
    """Pillow and ffmpeg release the GIL for the heavy parts, so threads scale; leave one core free."""
    return max(1, min(8, (os.cpu_count() or 2) - 1))


class BatchRunner:
    """Process ``tasks`` with ``workers`` threads.

    ``on_event`` is called from worker threads (GUIs must marshal it to their own thread). Events for a
    task always arrive STARTED then FINISHED; ``done`` counts finished tasks including cancelled ones, so
    ``done == total`` exactly once, at the end.
    """

    def __init__(
        self,
        processor: Processor,
        tasks: list[Task],
        *,
        workers: int | None = None,
        on_event: Callable[[Event], None] | None = None,
    ) -> None:
        self.processor = processor
        self.tasks = list(tasks)
        self.workers = workers or default_workers()
        self.on_event = on_event or (lambda _e: None)
        self.token = CancelToken()
        self._lock = threading.Lock()
        self._done = 0
        self._summary = Summary(total=len(self.tasks))

    def cancel(self) -> None:
        self.token.cancel()

    def _finish(self, r: FileResult) -> None:
        with self._lock:
            self._summary.add(r)
            self._done += 1
            done = self._done
        self.on_event(Event(EventKind.FINISHED, r.task, r, done, len(self.tasks)))

    def _one(self, task: Task) -> None:
        if self.token.cancelled:
            self._finish(FileResult(task=task, status=Status.CANCELLED, message="cancelled before start"))
            return
        self.on_event(Event(EventKind.STARTED, task, None, self._done, len(self.tasks)))
        self._finish(self.processor.process(task, self.token))

    def run(self) -> Summary:
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.workers, thread_name_prefix="mediabatch") as pool:
            futures: list[Future[None]] = [pool.submit(self._one, t) for t in self.tasks]
            wait(futures)
            for f in futures:
                exc = f.exception()
                if exc is not None:  # pragma: no cover - process() never raises
                    raise exc
        self._summary.seconds = time.perf_counter() - t0
        self._summary.results.sort(key=lambda r: r.task.index)
        return self._summary
