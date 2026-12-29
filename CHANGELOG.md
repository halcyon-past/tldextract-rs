# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Support for loading custom local Public Suffix List `.dat` files via `TLDExtract(suffix_list_urls=["file:///..."])` (with `UserWarning` fallback for remote `http(s)://` URLs).
- Real-world 5M-URL and 8-thread crawler stress test suite in `stress_test/run_stress_test.py` and updated benchmark documentation.
- Terminal demo GIF (`docs/assets/demo.gif`) in `README.md` and benchmark docs.
- FAQ documentation for Public Suffix List update cadence and between-release `extra_suffixes` / `file://` usage.
- `crates.io` publishing readiness for `tldextract-rs-core` (`crates/tldextract-rs-core/README.md`, crate metadata, runnable doc-tests, and `.github/workflows/publish-crate.yml`).
- `conda-forge` distribution (`conda install -c conda-forge tldextract-rs` via `conda-forge/tldextract-rs-feedstock`).

### Changed
- Scheduled automated Public Suffix List snapshot update workflow (`.github/workflows/update-psl.yml`) to run weekly.

## [0.1.0] - 2026-12-07

### Added
- Pure Rust core crate (`tldextract-rs-core`) with `#![forbid(unsafe_code)]`, zero `.unwrap()`/`.expect()` in library code, and compile-time Public Suffix List (PSL) trie.
- PyO3 `abi3-py310` bindings (`tldextract-rs-py`) supporting Python 3.10–3.13 (including free-threaded `3.13t`).
- Drop-in `tldextract` API parity: `extract`, `TLDExtract`, `ExtractResult` (`subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`), `include_psl_private_domains`, `extra_suffixes`, `cache_dir`, `suffix_list_urls`, and `fallback_to_snapshot`.
- GIL-released multi-core batch extraction via `extract_many()` and zero-object fast path `extract_domains_many()` powered by `rayon`.
- `tldextract-rs` CLI with `--json` and stdin streaming support.
- MkDocs Material documentation, ADRs (`docs/adr/`), `llms.txt`, and `llms-full.txt`.
- Multi-platform CI/CD workflows, OIDC Trusted Publishing for PyPI, and subprocess-isolated benchmark suite.
