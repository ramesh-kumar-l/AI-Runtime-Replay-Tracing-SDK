# Replay SDK — development convenience targets
.PHONY: install lint format typecheck test test-all integration clean

install:
	uv sync --all-extras

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy packages/ apps/

test:
	uv run pytest packages/ apps/ -v

test-all:
	uv run pytest packages/ apps/ tests/ -v --cov --cov-report=term-missing

integration:
	uv run pytest tests/integration/ -v

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.db" -delete 2>/dev/null || true

memory-init:
	uv run replay memory init

memory-doctor:
	uv run replay memory doctor
