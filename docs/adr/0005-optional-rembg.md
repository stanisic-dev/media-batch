# 5. Background removal is an optional extra, loaded on first use

- Status: accepted
- Date: 2026-12-09

## Context

rembg brings onnxruntime and downloads a 170 MB model on first use. Most batches do not need it, and it would make
the Windows exe several times larger and slower to start.

## Decision

Ship it as the `rembg` extra of `mediabatch-core`. `background.available()` checks for the package without importing
it; the model session is created once, under a lock, the first time a file needs it, and shared by all workers.
The packaged exe excludes it; the step is shown as disabled with the install hint.

## Consequences

- The default install and the exe stay small and start fast.
- From source, `uv sync --extra rembg` (or `pip install 'mediabatch-core[rembg]'`) enables the step.
- A pipeline that asks for it without the extra fails at `Processor` construction with a clear message, not
  halfway through a batch.
