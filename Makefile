.PHONY: dev build lint test regression docs bench check clean

PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
MATURIN ?= $(if $(wildcard .venv/bin/maturin),.venv/bin/maturin,maturin)
RUFF ?= $(if $(wildcard .venv/bin/ruff),.venv/bin/ruff,ruff)
MYPY ?= $(if $(wildcard .venv/bin/mypy),.venv/bin/mypy,mypy)
PYTEST ?= $(if $(wildcard .venv/bin/pytest),.venv/bin/pytest,pytest)
MKDOCS ?= $(if $(wildcard .venv/bin/mkdocs),.venv/bin/mkdocs,mkdocs)

dev:
	$(MATURIN) develop

build:
	$(MATURIN) build --release

lint:
	cargo fmt --check
	cargo clippy --workspace --all-targets -- -D warnings
	$(RUFF) check .
	$(RUFF) format --check .
	$(MYPY)

test:
	cargo test --workspace --exclude tldextract-rs-py
	$(PYTEST) --cov

regression:
	$(PYTEST) -m regression

docs:
	$(MKDOCS) build --strict

bench:
	$(MATURIN) develop --release
	$(PYTHON) benchmarks/bench_tldextract.py

check:
	cargo fmt --check
	cargo clippy --workspace --all-targets -- -D warnings
	cargo test --workspace --exclude tldextract-rs-py
	$(RUFF) check .
	$(RUFF) format --check .
	$(MYPY)
	$(PYTEST) --cov

clean:
	cargo clean
	rm -rf dist build site .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
