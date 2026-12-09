# Contributing

Thanks for taking the time. The project is small on purpose; these notes keep it that way.

## Setup

```sh
uv sync --all-packages        # creates .venv with the core, the app and the dev tools
make dev                      # runs the app
make verify                   # ruff, ruff format --check, mypy --strict, pytest with coverage ≥ 90 %
```

On Linux without a desktop the GUI tests use `QT_QPA_PLATFORM=offscreen` (the Makefile sets it) or run them
under `xvfb-run`. ffmpeg on `PATH` enables the video tests; without it they are skipped.

## Where things go

- Anything that reads or writes a file belongs in `packages/mediabatch-core` and must not import Qt.
- `apps/mediabatch-gui` collects settings and shows progress. Widgets are touched only on the GUI thread.
- New confirmations use `ConfirmOverlay.ask()`, notices use `Toast.show_message()`; no `QMessageBox`.
- Colours come from `theme.py` tokens; icons from `icons.py`.

## Pull requests

- One topic per PR, with a test. Core changes need a test in `tests/core`.
- Conventional commit messages: `feat(core): …`, `fix(gui): …`, `docs: …`, `test: …`, `ci: …`.
- UI changes: attach a screenshot in both themes (`make screenshots` writes them for you).
- Bump nothing by hand except through a release PR; `tests/test_versions.py` keeps the numbers in step.
