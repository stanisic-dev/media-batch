# Roadmap

## Done (1.0)

- GUI-free core: discovery, social presets, rename patterns, resize / watermark / EXIF strip, WebP · AVIF · JPEG · PNG
- ffmpeg thumbnails and palette GIF previews, cancellable
- Thread-pool runner with progress events and cancel; headless CLI that reads the same pipeline JSON
- PySide6 app: drag and drop, pipeline cards, per-file log, in-window confirmations, dark and light theme
- Optional background removal (rembg), loaded on first use
- CI on Linux, Windows and macOS (Python 3.11–3.13), GUI tests under xvfb, PyInstaller builds in the release workflow

## Next (1.1)

- Save and load named pipelines from the app ("Shop listing", "Instagram carousel")
- Output preview: before / after of the first file in the pipeline panel
- Text watermark (font, size, opacity) next to the logo watermark
- HEIC input through pillow-heif as an optional extra

## Later

- Short MP4/WebM clips (trim + scale) next to GIF previews
- Contact sheets: one image with all thumbnails of a folder
- Watch-folder mode in the CLI
- Code-signed Windows build and a winget manifest
