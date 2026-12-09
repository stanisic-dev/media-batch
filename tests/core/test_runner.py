import threading
import time
from pathlib import Path

from mediabatch.pipeline import FileResult, Pipeline, Processor, Status, Task, plan
from mediabatch.runner import BatchRunner, Event, EventKind, default_workers


def test_runs_all_and_reports_events(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    files = [make_img(f"{i}.png") for i in range(12)]
    p = Pipeline(preset="og-image")
    tasks = plan(files, p, tmp_path / "out")
    events: list[Event] = []
    lock = threading.Lock()

    def on(e: Event) -> None:
        with lock:
            events.append(e)

    s = BatchRunner(Processor(p), tasks, workers=4, on_event=on).run()
    assert (s.total, s.ok, s.failed, s.cancelled) == (12, 12, 0, 0)
    assert [r.task.index for r in s.results] == list(range(1, 13))
    finished = [e for e in events if e.kind is EventKind.FINISHED]
    assert sorted(e.done for e in finished) == list(range(1, 13))
    assert sum(e.kind is EventKind.STARTED for e in events) == 12
    assert s.bytes_out > 0 and s.seconds > 0 and not s.was_cancelled


def test_mixed_results_are_counted(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    good = make_img("ok.png")
    bad = tmp_path / "in" / "bad.png"
    bad.write_bytes(b"nope")
    clip = tmp_path / "in" / "c.mp4"
    clip.write_bytes(b"x")
    p = Pipeline(video_thumbnail=False)
    s = BatchRunner(Processor(p), plan([good, bad, clip], p, tmp_path / "o"), workers=2).run()
    assert (s.ok, s.failed, s.skipped) == (1, 1, 1)


class SlowProcessor(Processor):
    def __init__(self, started: threading.Event) -> None:
        super().__init__(Pipeline())
        self.started = started

    def process(self, task: Task, cancel=None) -> FileResult:  # type: ignore[no-untyped-def]
        self.started.set()
        assert cancel is not None
        cancel.wait(5)
        return FileResult(task=task, status=Status.CANCELLED if cancel.cancelled else Status.OK)


def test_cancel_stops_pending_and_running(make_img, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    tasks = plan([make_img(f"{i}.png") for i in range(20)], Pipeline(), tmp_path / "o")
    started = threading.Event()
    runner = BatchRunner(SlowProcessor(started), tasks, workers=2)
    out: list[object] = []
    th = threading.Thread(target=lambda: out.append(runner.run()))
    th.start()
    assert started.wait(5)
    t0 = time.perf_counter()
    runner.cancel()
    th.join(5)
    assert not th.is_alive() and time.perf_counter() - t0 < 2
    s = out[0]
    assert s.cancelled == 20 and s.ok == 0 and s.was_cancelled  # type: ignore[attr-defined]


def test_default_workers_bounds() -> None:
    assert 1 <= default_workers() <= 8
