# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-29

### Added
- Support for loading custom local Public Suffix List `.dat` files via `TLDExtract(suffix_list_urls=["file:///..."])` in Python and `TldExtractor::with_custom_psl_file()` / `with_custom_psl_str()` in Rust (with `UserWarning` fallback for remote `http(s)://` URLs).
- 24-hour cached PyPI update notice on interactive CLI runs (`tldextract-rs`).
- `ExtractResult` pickle support and `Iterable[str]` support for `extra_suffixes`, `extract_many()`, and `extract_domains_many()`.
- `crates.io` publishing readiness for `tldextract-rs-core` (`crates/tldextract-rs-core/README.md`, crate metadata, runnable doc-tests, and `.github/workflows/publish-crate.yml`).
- `conda-forge` distribution (`conda install -c conda-forge tldextract-rs` via `conda-forge/tldextract-rs-feedstock`).
- Real-world 5M-URL and 8-thread crawler stress test suite in `stress_test/run_stress_test.py` and updated benchmark documentation.
- Terminal demo GIF (`docs/assets/demo.gif`), `Architecture & Design Choices` section in `README.md`, Schema.org JSON-LD metadata, `ai.txt`, and FAQ documentation for PSL update cadence.

### Changed
- Added and scheduled the automated Public Suffix List snapshot update workflow (`.github/workflows/update-psl.yml`) weekly, and updated the bundled Mozilla PSL snapshot (`2026-12-23_14-22-00_UTC`).

### Performance
- Packed static PSL trie labels and enabled fat LTO, reducing compiled wheel/binary size by ~19%.

### Fixed
- Continue static/dynamic PSL trie descent past wildcard rules when deeper matching labels exist.
- Support IPv6 zone IDs, strict `Iterable` type stubs, iterable input validation, and atomic CLI update-cache writes.

## [0.1.0] - 2026-12-07

### Added
- Pure Rust core crate (`tldextract-rs-core`) with `#![forbid(unsafe_code)]`, zero `.unwrap()`/`.expect()` in library code, and compile-time Public Suffix List (PSL) trie.
- PyO3 `abi3-py310` bindings (`tldextract-rs-py`) supporting Python 3.10–3.13 (including free-threaded `3.13t`).
- Drop-in `tldextract` API parity: `extract`, `TLDExtract`, `ExtractResult` (`subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`), `include_psl_private_domains`, `extra_suffixes`, `cache_dir`, `suffix_list_urls`, and `fallback_to_snapshot`.
- GIL-released multi-core batch extraction via `extract_many()` and zero-object fast path `extract_domains_many()` powered by `rayon`.
- `tldextract-rs` CLI with `--json` and stdin streaming support.
- MkDocs Material documentation, ADRs (`docs/adr/`), `llms.txt`, and `llms-full.txt`.
- Multi-platform CI/CD workflows, OIDC Trusted Publishing for PyPI, and subprocess-isolated benchmark suite.
