# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Core: `.heic` and `.heif` are read as image input through the optional `heif` extra (pillow-heif). Without the
  extra the extensions stay out of discovery, so a batch never collects a file it cannot open.

## [1.0.0] - 2026-12-09

### Added

- Release workflow: a `v*` tag builds the Windows exe (+ zip), a Linux binary and a macOS app with PyInstaller,
  starts the Windows exe once as a smoke test, and publishes a GitHub Release with `SHA256SUMS.txt`.
  "Run workflow" builds the same artefacts on any branch without publishing.
- README with screenshots of the running app in both themes, a hero clip, architecture and limits.
- Docs: architecture overview, six ADRs, roadmap, contributing, security policy, milestones.

## [0.5.0] - 2026-12-09

### Added

- CI: ruff, mypy --strict, core tests on Linux / Windows / macOS × Python 3.11–3.13, GUI tests under xvfb with
  coverage, screenshots uploaded as an artifact, PyInstaller smoke build on Windows.
- pytest-qt suite for the window, the pipeline panel, the confirmation sheet, theming and settings persistence.

## [0.4.0] - 2026-12-09

### Added

- Desktop app (PySide6): drop zone, file table with live status, pipeline cards with switches, live rename
  preview, per-file log, progress and run bar.
- In-window confirmation sheet (stop batch, clear list, quit while running) and toasts; no native message boxes.
- Dark and light theme from one token set; own SVG icon set; settings, theme and last pipeline saved.

## [0.3.0] - 2026-12-09

### Added

- `BatchRunner`: thread pool, `STARTED` / `FINISHED` events, cancel that stops pending and running work.
- `media-batch-cli` with `--dry-run` and `--pipeline` (the same JSON the app saves).
- Optional background removal through the `rembg` extra, loaded once on first use.

## [0.2.0] - 2026-12-09

### Added

- ffmpeg thumbnails (fraction of the duration or seconds) and palette-based GIF previews.
- Cancellable ffmpeg runs with a timeout; `MEDIABATCH_FFMPEG` and an ffmpeg next to the exe are found first.

## [0.1.0] - 2026-12-09

### Added

- Core: media discovery, social presets, rename patterns with Windows-safe, collision-free names.
- Image steps: EXIF orientation, cover / contain / pad resize without accidental upscaling, logo watermark.
- Encoders for WebP, AVIF, JPEG and PNG with metadata stripped or kept; atomic writes.

[Unreleased]: https://github.com/stanisic-dev/media-batch/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/stanisic-dev/media-batch/compare/v0.5.0...v1.0.0
[0.5.0]: https://github.com/stanisic-dev/media-batch/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/stanisic-dev/media-batch/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/stanisic-dev/media-batch/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/stanisic-dev/media-batch/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/stanisic-dev/media-batch/releases/tag/v0.1.0
