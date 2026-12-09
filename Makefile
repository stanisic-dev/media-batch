# One entry point for every local task. Needs uv (https://docs.astral.sh/uv/).
UV ?= uv
RUN = $(UV) run
QT_ENV = QT_QPA_PLATFORM=$${QT_QPA_PLATFORM:-offscreen}

.PHONY: dev sync lint format typecheck test coverage verify build-exe screenshots clean

sync:
	$(UV) sync --all-packages

dev: sync
	$(RUN) media-batch

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .

format:
	$(RUN) ruff format .
	$(RUN) ruff check --fix .

typecheck:
	$(RUN) mypy

test:
	$(QT_ENV) $(RUN) pytest -q

coverage:
	$(QT_ENV) $(RUN) pytest -q --cov --cov-report=term --cov-report=xml --cov-fail-under=90

verify: lint typecheck coverage

build-exe:
	$(RUN) --with pyinstaller pyinstaller --noconfirm packaging/media-batch.spec

screenshots:
	xvfb-run -a -s "-screen 0 1600x1000x24" $(RUN) python tools/screenshots.py docs/media

clean:
	$(RUN) python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('.pytest_cache','.ruff_cache','.mypy_cache','build','dist','htmlcov')]"
