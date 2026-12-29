# Repository-owned implementation of the make-v2 execution phases.
#
# CI parity:
#   setup     -> repo-install, every workflow's install step (.venv from
#                uv.lock), then the pinned semgrep
#   validate  -> byte-compile and import the package
#   check     -> ruff check, ruff format --check, then mypy (blocking)
#   test-fast -> the bounded pull-request selection
#   test      -> the full pytest suite
#
# Core runs each phase as its own make process, so every recipe resolves the
# environment it needs rather than relying on state a previous phase exported.

PYTHON ?= python3
VENV := $(CURDIR)/.venv
BIN := $(VENV)/bin
# The full suite's real-evaluator tests (tests/compilation) execute a real
# `semgrep`. Provision the same pinned version the compilation, publication and
# effectiveness workflows install with pipx, in its own environment (as pipx
# does) so its dependencies never resolve against the project's.
SEMGREP_VERSION := 1.186.0
SEMGREP_VENV := $(VENV)/tools/semgrep
export PATH := $(BIN):$(SEMGREP_VENV)/bin:$(PATH)

.PHONY: repo-setup repo-install repo-validate repo-check repo-test-fast repo-test

# Dependencies come from uv.lock and nowhere else: `uv sync --locked` installs
# the versions and hashes it records and fails when pyproject.toml has outgrown
# it, instead of resolving again. --inexact keeps pip and uv in the environment.
# `python -m uv` is the uv installed by hash above; Core's expense judge reads
# ./.venv/bin/uv as a script missing from the tree and refuses it.
repo-install: ## Create .venv and install the project with dev extras from uv.lock
	@test -x "$(BIN)/python" || $(PYTHON) -m venv "$(VENV)"
	@"$(BIN)/python" -m pip install --quiet --disable-pip-version-check --require-hashes --only-binary :all: -r requirements/uv-bootstrap.txt
	@UV_PROJECT_ENVIRONMENT="$(VENV)" UV_PYTHON_DOWNLOADS=never "$(BIN)/python" -m uv sync --quiet --locked --inexact --extra dev --python "$(BIN)/python"

repo-setup: repo-install ## Locked install, then the pinned semgrep
	@test -x "$(SEMGREP_VENV)/bin/semgrep" || $(PYTHON) -m venv "$(SEMGREP_VENV)"
	@"$(SEMGREP_VENV)/bin/pip" install --quiet "semgrep==$(SEMGREP_VERSION)"

repo-validate: ## Byte-compile and import the package
	@python -m compileall -q src
	@python -c "import l9_debt_intelligence"

repo-check: ## Ruff lint and format check, then blocking mypy over [tool.mypy] files
	@ruff check .
	@ruff format --check .
	@python -m pip install --quiet -r requirements-ci.txt
	@python -m mypy

repo-test-fast: ## Bounded pull-request selection
	pytest tests/contracts tests/ingestion tests/snapshots -q

repo-test: ## Full pytest suite
	pytest -q
