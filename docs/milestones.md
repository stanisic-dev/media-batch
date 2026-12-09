# Milestones

| milestone | scope | state |
| --- | --- | --- |
| **v0.1 — Core images** | Discovery, presets, rename patterns, resize / watermark / EXIF, encoders, atomic writes | done |
| **v0.2 — Video** | ffmpeg thumbnails and GIF previews, cancellable subprocesses | done |
| **v0.3 — Runner + CLI** | Thread pool, events, cancel, CLI with dry-run and pipeline JSON, rembg extra | done |
| **v0.4 — Desktop app** | PySide6 window, pipeline cards, per-file log, overlays, themes, settings | done |
| **v0.5 — Quality gates** | CI matrix, xvfb GUI tests, coverage, Windows smoke build | done |
| **v1.0 — Release** | Release workflow with checksums, docs, ADRs, media | done |
| **v1.1 — Pipelines you keep** | Named pipelines, before/after preview, text watermark, HEIC input | planned |
| **v1.2 — Video clips** | Trim + scale to MP4/WebM, contact sheets | planned |
| **v1.3 — Distribution** | Code signing, winget manifest, watch-folder CLI | planned |

Issues for the planned milestones are in [`tools/gh-bootstrap.json`](../tools/gh-bootstrap.json); running it against a
fresh repository creates the labels, milestones and issues.
