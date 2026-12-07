---
title: Benchmarks — tldextract-rs vs tldextract
description: Cold-start latency, peak RSS memory, single-URL loop, and multi-core rayon batching benchmarks comparing tldextract-rs against Python tldextract.
---

# Benchmarks

`tldextract-rs` includes a subprocess-isolated benchmark suite at [`benchmarks/bench_tldextract.py`](https://github.com/halcyon-past/tldextract-rs/blob/main/benchmarks/bench_tldextract.py) that compares `tldextract_rs` against upstream `tldextract`.

---

## Running the Benchmarks

```bash
make bench
# or manually:
.venv/bin/maturin develop --release
.venv/bin/python benchmarks/bench_tldextract.py
```

---

## What Is Measured

1. **Cold-start PSL load time & peak RSS memory**: Each implementation is imported and invoked once inside a fresh subprocess so module import, PSL loading, and RSS memory (`psutil`) are measured without cross-contamination.
2. **Single-URL loop (`extract(url)`)**: Measures 100,000 and 1,000,000 sequential calls.
3. **Batch extraction (`extract_many(urls)`)**: Measures 1,000,000 URLs processed in parallel across all CPU cores with the Python GIL released (`rayon`).
4. **Zero-object fast path (`extract_domains_many(urls)`)**: Measures 1,000,000 URLs returning `list[str]` of registered domains directly without allocating Python `ExtractResult` objects.

---

## Measured Results

Measured on **Apple M3 (8 cores, macOS, Python 3.12)** using `python benchmarks/bench_tldextract.py`:

| Benchmark | `tldextract` (Python) | `tldextract-rs` (Rust) | Speedup / Delta |
| :--- | :--- | :--- | :--- |
| **Cold start + 1st extract** | 88.34 ms | **0.83 ms** | **106.35x faster** |
| **Peak process RSS (subprocess)** | 43.05 MB | **18.94 MB** | **2.27x smaller RSS** |
| **Single-URL loop (100k)** | 0.205 s (488,449 URLs/s) | **0.032 s (3,090,784 URLs/s)** | **6.33x faster** |
| **Single-URL loop (1M)** | 2.061 s (485,164 URLs/s) | **0.330 s (3,032,873 URLs/s)** | **6.25x faster** |
| **`extract_many` (1M)** | — | **0.173 s (5,776,392 URLs/s)** | Multi-core `rayon` |
| **`extract_domains_many` (1M)** | — | **0.140 s (7,153,724 URLs/s)** | Zero-object `rayon` |
