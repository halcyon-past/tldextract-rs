# AGENTS.md — AI Agent Engineering Guide for `tldextract-rs`

This document defines the architectural invariants, codebase layout, and engineering rules for AI coding agents and contributors working on `tldextract-rs`.

---

## 5 Core Invariants

Every change in this repository **MUST** uphold these five non-negotiable invariants:

1. **Zero Python runtime dependencies**: `dependencies = []` in `pyproject.toml`. No runtime Python packages may be added.
2. **`#![forbid(unsafe_code)]` & zero panics**: Both `crates/tldextract-rs-core` and `crates/tldextract-rs-py` MUST compile with `#![forbid(unsafe_code)]`. `.unwrap()` and `.expect()` are forbidden in library code; propagate errors via `Result` / `thiserror` / `PyResult`.
3. **100% upstream `tldextract` API & PSL parity**: Drop-in compatibility with `tldextract` (`extract`, `TLDExtract`, `ExtractResult`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`, `include_psl_private_domains`, `extra_suffixes`, `cache_dir`, `suffix_list_urls`, `fallback_to_snapshot`).
4. **Never hold the GIL during batch work**: `extract_many` and `extract_domains_many` MUST release the Python GIL (`py.allow_threads(...)`) and parallelize across cores using `rayon`.
5. **Static snapshot works offline by default**: The compile-time Public Suffix List (PSL) trie in `crates/tldextract-rs-core` works offline out-of-the-box with a ~1–2 MB static PSL trie footprint and ~1–3 ms cold start (full Python process RSS is measured in `benchmarks/bench_tldextract.py`), without requiring network calls or filesystem locks.

---

## Architecture & Codebase Map

```text
tldextract-rs/
├── crates/
│   ├── tldextract-rs-core/      # Pure Rust PSL parser, compile-time trie, URL/host extractor
│   │   ├── build.rs             # Parses data/public_suffix_list.dat into static trie/PHF
│   │   ├── data/                # Vendored Mozilla Public Suffix List snapshot
│   │   └── src/                 # Core extraction, IDNA/punycode, IPv4/IPv6, private domains
│   └── tldextract-rs-py/        # PyO3 abi3-py310 bindings
│       └── src/                 # ExtractResult, TLDExtract, extract, extract_many, extract_domains_many
├── python/
│   └── tldextract_rs/           # Python wrapper package, type stubs (.pyi), __main__.py CLI, py.typed
├── tests/                       # Pytest unit, parity, Hypothesis property, docs, and regression tests
├── benchmarks/                  # Subprocess-isolated cold-start, RSS, and throughput benchmarks
├── docs/                        # MkDocs Material documentation, llms.txt, and ADRs (docs/adr/)
├── scripts/                     # DevOps scripts (e.g., setup_branch_protection.sh)
├── .github/                     # CI/CD workflows, templates, CODEOWNERS
├── Cargo.toml                   # Rust workspace manifest
├── pyproject.toml               # Maturin build, Ruff, Mypy, Pytest, Coverage config
├── Makefile                     # Unified dev/lint/test/docs/bench/check targets
└── mkdocs.yml                   # MkDocs Material site configuration
```

---

## Coding, Testing & Security Rules

### Rust (`crates/`)
- `#![forbid(unsafe_code)]` at crate roots.
- Zero `.unwrap()` or `.expect()` in non-test code.
- Format with `cargo fmt --check` and lint with `cargo clippy --workspace --all-targets -- -D warnings`.
- Unit and doc tests must pass under `cargo test --workspace --exclude tldextract-rs-py`.

### Python (`python/`, `tests/`, `benchmarks/`)
- Strictly typed (`mypy` strict mode on `python/tldextract_rs`).
- Formatted and linted with `ruff check .` and `ruff format --check .`.
- Test coverage on `python/tldextract_rs` must stay at or above 90% (`pytest --cov`).
- End-to-end user journeys belong in `tests/` marked with `@pytest.mark.regression`.

### Documentation & CI
- Every `docs/*.md` and `README.md` Python snippet is syntax-checked by `tests/test_docs.py`.
- `mkdocs build --strict` must pass with zero warnings.
- GitHub Actions workflows MUST pin third-party actions to full commit SHAs and declare least-privilege `permissions`.
- Never commit secrets, tokens, or network-dependent tests in default CI runs.
