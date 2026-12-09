# 1. A processing core that does not import Qt

- Status: accepted
- Date: 2026-12-09

## Context

The first version of this tool was a single script with a window. Every bug fix needed the window open to test it,
and nothing could run on a server or in CI without a display.

## Decision

Split the code into `mediabatch-core` (Pillow, subprocess, threads — no Qt) and `mediabatch-gui` (PySide6). The
core exposes plain dataclasses (`Pipeline`, `Task`, `FileResult`, `Summary`) and a callback for progress. A small
CLI ships with the core.

## Consequences

- The core is tested on Linux, Windows and macOS with plain pytest; 99 % of its lines are covered.
- The GUI tests can focus on wiring and behaviour, not on image maths.
- The same pipeline JSON drives the app and the CLI, so a batch prepared in the app can run unattended.
- The GUI must translate callbacks from worker threads into Qt signals (see ADR 2).
