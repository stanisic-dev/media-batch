# 2. A thread pool, with results delivered as queued Qt signals

- Status: accepted
- Date: 2026-12-09

## Context

Batches are CPU-bound (resize, AVIF/WebP encoding) or wait on a child process (ffmpeg). A process pool would scale
CPU work but complicates cancel, logging and packaging (frozen executables and `spawn` on Windows). A `QThreadPool`
would tie the core to Qt.

## Decision

Use `concurrent.futures.ThreadPoolExecutor` in the core. Pillow's codecs and resampling release the GIL, and ffmpeg
runs in its own process, so threads use the cores. The GUI passes a callback that emits Qt signals; signals
emitted from a non-GUI thread are delivered through the GUI thread's event loop (queued connection).

## Consequences

- One code path for the CLI and the app; no pickling, no `if __name__ == "__main__"` traps in the frozen exe.
- Pure-Python work would not scale, so the core keeps per-pixel loops out of Python.
- Widgets are only touched on the GUI thread; the controller never holds a widget reference.
