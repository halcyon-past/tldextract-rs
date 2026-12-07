# ADR 0005: abi3 Wheels & Offline Snapshot Default

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

Building separate wheels for every Python minor version (3.10, 3.11, 3.12, 3.13) multiplies CI build matrix size and release artifacts. Additionally, upstream `tldextract` attempts HTTP fetches by default when no cache exists, which causes unexpected latency or failures in offline/firewalled environments.

## Decision

1. Target PyO3's Stable ABI (`abi3-py310`) so a single wheel per platform/architecture supports Python 3.10+ (with dedicated free-threaded `3.13t` CI validation).
2. Default to the offline compile-time PSL snapshot (`fallback_to_snapshot=True`, no runtime network calls by default), while accepting `cache_dir` and `suffix_list_urls` parameters for 100% signature compatibility with upstream `tldextract`.

## Consequences

- **Positive**: Compact PyPI release matrix across Linux (`manylinux`/`musllinux`), macOS (`x86_64`/`arm64`), and Windows (`x86_64`).
- **Positive**: Deterministic, offline-safe behavior out of the box.
- **Negative**: Requires PyO3 `abi3` compatibility for all exposed types.
