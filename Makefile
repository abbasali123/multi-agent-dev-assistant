.PHONY: install test lint run web build-web demo shots

install:
	uv venv --python 3.12 && uv pip install -e ".[dev]" && cd frontend && npm ci
test:
	.venv/bin/pytest -q && cd frontend && npm test
lint:
	.venv/bin/ruff check . && .venv/bin/ruff format --check . && cd frontend && npm run typecheck
run:
	.venv/bin/devteam serve
web:
	cd frontend && npm run dev
build-web:
	cd frontend && npm run build
demo:
	DEMO_MODE=true .venv/bin/devteam run "Build an inventory management system" --yes --out out/
