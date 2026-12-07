# ADR 0004: Zero Unsafe Code & Zero Python Dependencies

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

URL and domain parsing frequently handles untrusted, malformed, or adversarial inputs from the open web. At the same time, Python users installing a foundational utility expect minimal dependency trees and zero supply-chain bloat.

## Decision

1. Enforce `#![forbid(unsafe_code)]` in both `tldextract-rs-core` and `tldextract-rs-py`, and forbid `.unwrap()` / `.expect()` in library code so malformed inputs can never trigger undefined behavior or Rust panics.
2. Keep `dependencies = []` in `pyproject.toml` so `tldextract-rs` has zero Python runtime dependencies.

## Consequences

- **Positive**: Memory safety is compiler-enforced; no `requests`, `filelock`, `urllib3`, or `idna` transitive Python dependencies.
- **Positive**: Clean, minimal wheel installation in air-gapped or security-sensitive environments.
- **Negative**: All error paths in Rust must be explicitly handled with `Result` / `Option` combinators.
