# ADR 0002: Static Compile-Time PSL Trie

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

Upstream `tldextract` parses the Public Suffix List (PSL) text file at runtime and/or maintains an on-disk cache via `filelock` and `requests`. This causes slow cold starts (tens to hundreds of milliseconds), higher memory usage (~10–20+ MB), and filesystem/network hazards in serverless, containerized, and multi-process environments.

## Decision

Embed the vendored Mozilla PSL snapshot (`crates/tldextract-rs-core/data/public_suffix_list.dat`) at compile time via `build.rs`, compiling it into a static, read-only lookup structure directly inside the Rust binary.

## Consequences

- **Positive**: Cold start drops to ~1–3 ms and memory footprint stays ~1–2 MB RAM.
- **Positive**: Zero disk I/O or lock contention on startup; safe for read-only containers and AWS Lambda / Cloud Run.
- **Negative**: Updating the default PSL snapshot requires a package release (mitigated by `extra_suffixes` for custom runtime additions).
