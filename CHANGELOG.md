# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-07

### Added
- Pure Rust core crate (`tldextract-rs-core`) with `#![forbid(unsafe_code)]`, zero `.unwrap()`/`.expect()` in library code, and compile-time Public Suffix List (PSL) trie.
- PyO3 `abi3-py310` bindings (`tldextract-rs-py`) supporting Python 3.10–3.13 (including free-threaded `3.13t`).
- Drop-in `tldextract` API parity: `extract`, `TLDExtract`, `ExtractResult` (`subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`), `include_psl_private_domains`, `extra_suffixes`, `cache_dir`, `suffix_list_urls`, and `fallback_to_snapshot`.
- GIL-released multi-core batch extraction via `extract_many()` and zero-object fast path `extract_domains_many()` powered by `rayon`.
- `tldextract-rs` CLI with `--json` and stdin streaming support.
- MkDocs Material documentation, ADRs (`docs/adr/`), `llms.txt`, and `llms-full.txt`.
- Multi-platform CI/CD workflows, OIDC Trusted Publishing for PyPI, and subprocess-isolated benchmark suite.
