# ADR 0003: GIL-Released Batch & Domain Fast Path

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

Calling `extract(url)` in a Python loop incurs Python function-call overhead, FFI boundary crossing, and `ExtractResult` object allocation per URL, while holding the Python Global Interpreter Lock (GIL). High-throughput pipelines (crawlers, ETL, threat intel, RAG pre-processing) often process millions of URLs.

## Decision

Provide two batch APIs at both module and `TLDExtract` instance levels:

1. `extract_many(urls)`: Copies/borrows the input sequence, releases the GIL via `py.allow_threads(...)`, processes all URLs in parallel across CPU cores using `rayon`, and constructs `ExtractResult` objects back under the GIL.
2. `extract_domains_many(urls)`: Zero-object fast path that computes only `registered_domain` strings in parallel with `rayon` while the GIL is released, returning `list[str]` directly without allocating `ExtractResult` instances.

## Consequences

- **Positive**: Multi-core linear scaling for batch workloads and zero-object overhead when only registered domains are needed.
- **Positive**: Other Python threads run unblocked during batch extraction.
- **Negative**: Input sequence must be materialized before entering `py.allow_threads`.
