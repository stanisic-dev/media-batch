# 4. Atomic writes and a single cancel token

- Status: accepted
- Date: 2026-12-09

## Context

People cancel long batches, and power or the app can die mid-encode. A half-written WebP under its final name looks
like a real file and gets uploaded.

## Decision

Every encoder and every ffmpeg call writes to a hidden `.name.part` file in the target folder and renames it into
place when it is complete (`Path.replace`, atomic on the same volume). One `CancelToken` is checked between steps;
ffmpeg is polled and killed when the token is set.

## Consequences

- A cancelled or crashed batch leaves only complete outputs.
- Cancel reacts within one step (one resize, one encode, or 200 ms of ffmpeg), not at the end of the file.
- Temp files are removed in `finally`, including on errors.
