# Architecture

media-batch is two packages in one uv workspace. The split is the main design decision: everything that touches a
file lives in a GUI-free core that a script, a test or a server can drive; the desktop app is a thin layer that
collects settings, starts a batch and draws what the core reports.

```mermaid
flowchart LR
  subgraph GUI["mediabatch-gui (PySide6)"]
    DZ[DropZone] --> MW[MainWindow]
    PP[PipelinePanel] -->|Pipeline| MW
    MW -->|start / cancel| BC[BatchController]
    BC -- "Qt signals (queued)" --> MW
    MW --> FM[FileModel / table]
    MW --> OV[ConfirmOverlay · Toast]
  end
  subgraph CORE["mediabatch-core (no Qt)"]
    D[discover] --> PL[plan]
    PL -->|Task + output paths| R[BatchRunner<br/>ThreadPoolExecutor]
    R --> P[Processor.process]
    P --> IO[imageops: upright · resize · watermark]
    P --> BG[background: rembg, lazy]
    P --> EN[encode: WebP · AVIF · JPEG · PNG]
    P --> V[video: ffmpeg thumbnail · GIF]
    R -- "Event(started / finished)" --> CB((on_event))
  end
  CLI[media-batch-cli] --> D
  MW --> D
  BC --> PL
  CB --> BC
```

## Flow of one batch

1. **Discover.** Dropped files and folders are expanded into a sorted, de-duplicated list of media files.
   Hidden files and folders are skipped.
2. **Plan.** `plan()` validates the pipeline and gives every file its final output path(s) *before* anything runs:
   the rename pattern is rendered, names are sanitised for Windows, and `NameReserver` makes sure no two outputs
   collide with each other or with files already on disk. A video with no video step on becomes a *skipped* task
   with a reason, not a silent no-op.
3. **Run.** `BatchRunner` submits one job per task to a thread pool. Pillow and ffmpeg do their heavy work outside
   the GIL, so threads scale on real cores without the cost of processes. Each job emits `STARTED`, then
   `FINISHED` with a `FileResult` (status, message, timings, bytes, per-step log).
4. **Process.** For an image: open → apply EXIF orientation → optional background cut-out → resize → watermark →
   encode. For a video: ffmpeg thumbnail and/or palette GIF. Every output is written to a hidden temp name and
   renamed into place, so a crash or a cancel never leaves half a file under the real name.
5. **Report.** The GUI's `BatchController` re-emits runner callbacks as Qt signals. Because they are emitted from
   worker threads, Qt queues them onto the GUI thread; the window never touches widgets from a worker.

## Cancel

One `CancelToken` (a `threading.Event`) is shared by the runner and every step. Jobs that have not started finish
immediately as *cancelled*; a running image checks the token between steps; a running ffmpeg is polled every
200 ms and killed. The batch therefore stops within one step, and the summary counts done / cancelled exactly.

## Errors

`Processor.process` never raises. A bad file becomes `FAILED` with the exception text in its log, and the rest of
the batch carries on. The CLI exits 1 when anything failed; the GUI colours the row red and shows the reason when
you select it.

## What the GUI owns

- The pipeline form and its validation messages (e.g. "Watermark is on, but no logo is chosen").
- Persistence through `QSettings`: theme, output folder and the last pipeline (as the same JSON the CLI reads).
- Themes: one token set per theme (`theme.py`); the stylesheet and every SVG icon are coloured from it.
- No native message boxes: confirmations use an in-window sheet with a focus trap, notices use toasts.

## Packaging

PyInstaller builds a single windowed executable from `packaging/media-batch.spec` on each OS in the release
workflow. Unused Qt modules are excluded. ffmpeg is not bundled; the app looks for `MEDIABATCH_FFMPEG`, then an
`ffmpeg(.exe)` next to the executable, then `PATH`.
