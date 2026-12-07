# CLAUDE.md

See [AGENTS.md](AGENTS.md) for full architecture, codebase map, and engineering rules.

## 5 Core Invariants
1. **Zero Python runtime dependencies** (`dependencies = []` in `pyproject.toml`).
2. **`#![forbid(unsafe_code)]` & zero panics** (no `.unwrap()`/`.expect()` in library code).
3. **100% upstream `tldextract` API & PSL parity**.
4. **Never hold the GIL during batch work** (`py.allow_threads` + `rayon`).
5. **Static snapshot works offline by default** (compile-time PSL trie, ~1–2 MB static PSL trie footprint, ~1–3 ms cold start; full Python process RSS is measured in `benchmarks/bench_tldextract.py`).

## Quick Commands
- Full validation gate: `make check`
- Build & check docs strictly: `.venv/bin/mkdocs build --strict`
- Run regression suite: `.venv/bin/pytest -m regression`
- Build local extension: `.venv/bin/maturin develop --release`

## Git & PR Conventions
- Branch names must match: `^(feature/(dev|uat|main)/.+|hotfix/.+|dev|uat|main)$`
- Target `main` via PR; `all-tests-pass` and `check-branch-name` are required status checks.
