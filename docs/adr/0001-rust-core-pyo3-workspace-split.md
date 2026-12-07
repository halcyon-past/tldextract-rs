# ADR 0001: Rust Core & PyO3 Workspace Split

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

`tldextract-rs` needs to deliver a pure-Python-compatible extension via PyO3 while keeping the Public Suffix List (PSL) parser, URL/host normalizer, and matching engine clean, testable, and free of Python FFI coupling.

## Decision

Split the Rust codebase into a Cargo workspace with two crates:

1. `crates/tldextract-rs-core`: Pure Rust library with zero PyO3 dependency (`idna`, `rayon`, `thiserror`), housing `build.rs`, the static PSL trie, IDNA/punycode handling, IPv4/IPv6 detection, and extraction logic.
2. `crates/tldextract-rs-py`: Thin PyO3 (`abi3-py310`) binding crate exposing `ExtractResult`, `TLDExtract`, `extract`, `extract_many`, and `extract_domains_many` to `python/tldextract_rs`.

## Consequences

- **Positive**: Core logic is tested directly with `cargo test` without linking Python; Rust-only consumers can depend on `tldextract-rs-core` directly.
- **Positive**: Clear separation between FFI/GIL management and domain-parsing semantics.
- **Negative**: Slightly more boilerplate in `Cargo.toml` workspace configuration.
