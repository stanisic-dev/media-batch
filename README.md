<!-- media-batch · README styled per stanisic-dev README-STYLE.md -->
<p align="center">
  <a href="https://github.com/stanisic-dev/media-batch">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/media/banner-dark.png">
      <source media="(prefers-color-scheme: light)" srcset="docs/media/banner-light.png">
      <img alt="media-batch — Batch media processing desktop app" src="docs/media/banner-dark.png" width="100%">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://github.com/stanisic-dev/media-batch/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/stanisic-dev/media-batch/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square"></a>
  <a href="https://github.com/stanisic-dev/media-batch/releases"><img alt="Release" src="https://img.shields.io/github/v/release/stanisic-dev/media-batch?style=flat-square&color=ff8a3d"></a>
  <a href="https://github.com/stanisic-dev/media-batch"><img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white"></a>
  <a href="https://github.com/stanisic-dev/media-batch"><img alt="Python 3.11–3.13" src="https://img.shields.io/badge/python-3.11%E2%80%933.13-3776ab?style=flat-square"></a>
  <a href="https://github.com/stanisic-dev/media-batch"><img alt="PySide6" src="https://img.shields.io/badge/Qt-PySide6-41cd52?style=flat-square"></a>
  <a href="https://github.com/stanisic-dev/media-batch"><img alt="Windows · macOS · Linux" src="https://img.shields.io/badge/desktop-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-0e2138?style=flat-square"></a>
</p>

# media-batch

**Batch media processing desktop app**

A desktop app that takes a folder of photos and clips and turns it into files that are ready to post: resized to
the social formats, converted to WebP, AVIF or JPEG, watermarked with your logo, stripped of GPS and camera data,
renamed by a pattern, with a poster frame and a GIF preview for every video. Drag the folder in, pick the steps,
press **Run batch**, and watch every file go through on its own row.

It runs as a single `media-batch.exe` on Windows, and from source on macOS and Linux.

<p align="center">
  <a href="https://github.com/stanisic-dev/media-batch/releases/latest"><img alt="Download the latest release" src="https://img.shields.io/badge/%E2%AC%87%20%20Download-latest%20release-ff5a1f?style=for-the-badge"></a>
</p>

![media-batch — a 22-file batch from drop to done, then the same in the light theme](docs/media/hero.gif)

[Full 31-second clip (MP4)](docs/media/hero.mp4)

## Background

At [Vendreel](https://vendreel.com) we make product videos, sites and social content for shops and brands. Every
delivery ends the same way: one shoot, five channels, each with its own size, format and naming rules, and the
client's logo in the corner. For a long time that was a script. This is the version I wanted to hand to people
who do not open a terminal, with the processing core kept separate so the same pipeline still runs from a script
or a server.

None of Vendreel's code, media or customers is in this repository; the demo pictures, clips and the "SAMPLE" logo
are drawn by `tools/make_demo_media.py`.

## What it does

| step | details |
| --- | --- |
| **Resize** | Instagram 1:1 and 4:5, Story/Reel 9:16, X 16:9, LinkedIn, Open Graph, YouTube thumbnail, Web HD, or a custom size. *Fill & crop* (from the centre), *Fit inside* or *Pad*. A small picture is never blown up unless you allow it. |
| **Format & quality** | WebP, AVIF, JPEG, PNG or keep the source format. JPEG gets transparent areas flattened onto white. |
| **Watermark** | Your logo in a corner or the centre, sized relative to the picture, with opacity. |
| **Strip metadata** | EXIF, GPS, camera serials and ICC are dropped. The photo's orientation is applied to the pixels first, so nothing ends up sideways. Turn it off to keep EXIF (the orientation tag is then removed so viewers do not rotate twice). |
| **Rename** | `{stem}` `{n:03}` `{preset}` `{w}` `{h}` `{date}` `{parent}` `{ext}`, with a live preview. Names are made safe for Windows and never overwrite anything — a clash becomes `name-2.webp`. |
| **Video** | A poster frame at a % of the duration (or a second) and a looping GIF preview with its own palette, through ffmpeg. |
| **Remove background** | Optional: cuts the subject out with [rembg](https://github.com/danielgatis/rembg). Installed as an extra, loaded only when a batch needs it. |

While it runs:

- several files at once on a thread pool (you pick the thread count);
- every row shows *waiting → working → result*, with output size and time;
- select a row to read that file's log: what was opened, each step, what was written — or the exact error;
- **Cancel** asks inside the window, stops within one step and never leaves a half-written file;
- a failed file does not stop the batch.

Settings, theme and the last pipeline are remembered. Keys: `Ctrl+O` add a folder, `Ctrl+Enter` run, `Ctrl+T` theme.

## Screenshots

| | |
| --- | --- |
| ![Batch running, dark theme](docs/media/03-running-dark.png) | ![Batch done, per-file log open](docs/media/05-done-dark.png) |
| Running: three threads, live status per file | Done: the log of the selected file |
| ![Confirm before stopping](docs/media/04-confirm-dark.png) | ![Light theme](docs/media/07-done-light.png) |
| Stopping asks inside the window | Light theme |

What came out of that batch — 4:5 crops with the logo, and a frame from a GIF preview:

![Real outputs of the demo batch](docs/media/08-outputs.png)

All screenshots are grabs of the running app under Xvfb, made by `make screenshots`; CI makes them again on every
push and uploads them as an artifact.

## Quick start

**Windows:** download `media-batch-<version>-windows-x64.exe` from
[Releases](https://github.com/stanisic-dev/media-batch/releases) and run it. For video steps install ffmpeg
(`winget install Gyan.FFmpeg`) or put `ffmpeg.exe` next to `media-batch.exe`.

**From source** (any OS, needs [uv](https://docs.astral.sh/uv/) and, for videos, ffmpeg on `PATH`):

```sh
git clone https://github.com/stanisic-dev/media-batch && cd media-batch
uv sync --all-packages
uv run media-batch
```

Background removal: `uv sync --all-packages --extra rembg` (downloads onnxruntime; the model is fetched on first use).

### Without the window

The core ships a CLI that runs the same pipeline:

```sh
uv run media-batch-cli ~/shoot -o ~/out --preset ig-portrait --format avif --watermark logo.png \
    --rename "{parent}_{n:03}" --gif
uv run media-batch-cli ~/shoot -o ~/out --pipeline my-pipeline.json --dry-run   # print the plan, write nothing
```

### "Windows protected your PC"

The exe is not code-signed, so SmartScreen shows **unknown publisher** the first time. Click *More info → Run anyway*.
Before you do, check that the file is the one the release workflow built: every release lists SHA-256 checksums in
its notes and in `SHA256SUMS.txt`.

```powershell
Get-FileHash .\media-batch-1.0.0-windows-x64.exe -Algorithm SHA256
```

## How it is built

```mermaid
flowchart LR
  subgraph GUI["mediabatch-gui (PySide6)"]
    W[MainWindow] -->|Pipeline| C[BatchController]
    C -- "queued Qt signals" --> W
  end
  subgraph CORE["mediabatch-core (no Qt)"]
    D[discover] --> P[plan: names, outputs] --> R[BatchRunner · threads]
    R --> X[Processor: orient · cut-out · resize · watermark · encode · ffmpeg]
  end
  W --> D
  C --> R
  CLI[media-batch-cli] --> D
```

- **Two packages, one uv workspace.** `mediabatch-core` does every file operation and has no Qt import; the app
  and the CLI are thin layers over it. ([ADR 1](docs/adr/0001-core-without-qt.md))
- **Plan first, then run.** Every output path is decided before the first file is touched, so names are
  deterministic and nothing is overwritten. ([ADR 3](docs/adr/0003-plan-before-run.md))
- **Threads, not processes.** Pillow's codecs and ffmpeg do the heavy work outside the GIL; results reach the
  window as queued Qt signals. ([ADR 2](docs/adr/0002-threads-and-queued-signals.md))
- **Atomic writes, one cancel token.** ([ADR 4](docs/adr/0004-atomic-writes-and-cancel.md))
- **No native message boxes** — an in-window confirmation sheet and toasts. ([ADR 6](docs/adr/0006-no-native-dialogs.md))

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```text
packages/mediabatch-core/   discover · presets · naming · imageops · encode · video · background · pipeline · runner · cli
apps/mediabatch-gui/        theme · icons · widgets · overlay · model · controller · pipeline_panel · main_window · app
packaging/                  PyInstaller spec, Windows version resource, icon
tests/core  tests/gui       pytest and pytest-qt
tools/                      demo media, scripted screenshots, icon renderer, gh-bootstrap.json
```

## Quality gates

`make verify` runs ruff (lint + format check), mypy `--strict` over both packages, and pytest with coverage
(≥ 90 % required, currently ~95 %; the core alone is 99 %). 120 tests: 95 for the core, 24 pytest-qt tests that drive the real window (run a batch, cancel through the
confirmation sheet, fail a file, switch themes, restore settings) and one version-consistency check.

CI runs the core tests on Windows, macOS and Linux with Python 3.11, 3.12 and 3.13, the GUI tests under xvfb, and a
PyInstaller build of the Windows exe that is started once as a smoke test.

### Releases

The [release workflow](.github/workflows/release.yml) builds `media-batch.exe` (plus a zip) on `windows-latest`,
a Linux binary and a macOS app, and attaches them with `SHA256SUMS.txt` to a GitHub Release.

- **Tag** `vX.Y.Z` → build + publish.
- **Without a tag:** *Actions → Release → Run workflow*, pick the branch. The exe, zip and other builds appear as
  run artifacts; tick *Create a draft GitHub Release* to get a draft release with checksums instead.
  From the command line: `gh workflow run release.yml --ref <branch> -f publish=false`, then
  `gh run watch` and `gh run download <run-id>`.

## Tech

Python 3.11+, PySide6 (Qt 6), Pillow (WebP, AVIF), ffmpeg, optional rembg/onnxruntime · uv workspace · pytest,
pytest-qt, coverage · ruff, mypy strict · PyInstaller · GitHub Actions.

## Project structure

```text
apps/mediabatch-gui/
packages/mediabatch-core/
packaging/entry.py
packaging/media-batch.ico
packaging/media-batch.png
packaging/media-batch.spec
packaging/version.txt
pyproject.toml
tests/conftest.py
tests/core/
tests/gui/
tests/test_versions.py
tools/make_demo_media.py
tools/make_icon.py
tools/screenshots.py
```

## Limits

- Not code-signed yet (see above); no installer, the exe is portable.
- ffmpeg is not bundled. Without it, videos are listed as failed with a clear reason; images work normally.
- No HEIC input yet, and no video trimming — both are on the [roadmap](ROADMAP.md).
- The exe leaves out background removal to stay small; it is available when running from source with the extra.
- Colour management is simple: ICC profiles are kept or dropped, not converted.

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md), the [milestones](docs/milestones.md) and the [changelog](CHANGELOG.md).
Security reports: [SECURITY.md](SECURITY.md).

MIT © Stanišić ([stanisic-dev](https://github.com/stanisic-dev))

---

<p align="center">
  <a href="https://github.com/stanisic-dev"><img alt="stanisic-dev" src="docs/media/banner-mark.svg" width="28" height="28"></a><br>
  <sub>Part of the <a href="https://github.com/stanisic-dev"><b>stanisic-dev</b></a> portfolio · built by Stanišić in Belgrade · <a href="mailto:stanisic.dev@gmail.com">stanisic.dev@gmail.com</a></sub>
</p>
