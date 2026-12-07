# Contributing to `tldextract-rs`

Thank you for your interest in contributing to `tldextract-rs`! We welcome bug reports, documentation improvements, parity test cases, and performance/feature PRs.

---

## Development Setup

### Prerequisites
- **Rust** (1.80+ via [rustup](https://rustup.rs/))
- **Python** (3.10–3.13)

### 1. Clone & Create Virtual Environment

```bash
git clone https://github.com/halcyon-past/tldextract-rs.git
cd tldextract-rs

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Build the Rust Extension Locally

```bash
maturin develop
# Or with release optimizations for benchmarking:
maturin develop --release
```

### 3. Install Pre-Commit Hooks

```bash
pre-commit install
```

---

## Running Checks

Before opening a pull request, run the full validation gate:

```bash
make check
```

This runs:
1. `cargo fmt --check`
2. `cargo clippy --workspace --all-targets -- -D warnings`
3. `cargo test --workspace`
4. `ruff check .`
5. `ruff format --check .`
6. `mypy`
7. `pytest --cov` (enforcing >=90% coverage on `python/tldextract_rs`)

### Regression Suite

To run end-to-end user-journey tests via the public API and installed CLI:

```bash
make regression
# or directly:
pytest -m regression
```

### Documentation

To preview or strictly validate the MkDocs site:

```bash
make docs
# or:
mkdocs serve
```

---

## Engineering Standards

Please read [AGENTS.md](AGENTS.md) for our 5 Core Invariants, including:
- `#![forbid(unsafe_code)]` and zero `.unwrap()`/`.expect()` in Rust library crates.
- Zero Python runtime dependencies (`dependencies = []`).
- Strict upstream `tldextract` parity.
- Branch naming convention: `^(feature/(dev|uat|main)/.+|hotfix/.+|dev|uat|main)$`.
