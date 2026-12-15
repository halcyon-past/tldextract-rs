---
title: Benchmarks — tldextract-rs vs tldextract
description: Cold-start latency, peak RSS memory, single-URL loop, and multi-core rayon batching benchmarks comparing tldextract-rs against Python tldextract.
---

# Benchmarks

![tldextract-rs 1-line drop-in swap and 1M URL benchmark demo](assets/demo.gif)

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

Measured on **Apple M3 (8 cores, macOS, Python 3.12)** comparing **`tldextract-rs 0.1.0`** vs. **`tldextract 5.4.0`** using `uv run python benchmarks/bench_tldextract.py`:

| Benchmark | `tldextract 5.4.0` (Python) | `tldextract-rs 0.1.0` (Rust) | Speedup / Delta |
| :--- | :--- | :--- | :--- |
| **Cold start + 1st extract** | 88.34 ms | **0.83 ms** | **106.35x faster** |
| **Peak process RSS (subprocess)** | 43.05 MB | **18.94 MB** | **2.27x smaller RSS** |
| **Single-URL loop (100k)** | 0.205 s (488,449 URLs/s) | **0.032 s (3,090,784 URLs/s)** | **6.33x faster** |
| **Single-URL loop (1M)** | 2.061 s (485,164 URLs/s) | **0.330 s (3,032,873 URLs/s)** | **6.25x faster** |
| **`extract_many` (1M)** | — | **0.173 s (5,776,392 URLs/s)** | Multi-core `rayon` |
| **`extract_domains_many` (1M)** | — | **0.140 s (7,153,724 URLs/s)** | Zero-object `rayon` |

---

## Real-World Stress Comparison (Diverse 5M URLs & 8-Thread Crawler)

Measured on **Apple M3 (8 cores, macOS, Python 3.12)** comparing **`tldextract-rs 0.1.0`** vs. **`tldextract 5.4.0`** using [`stress_test/run_stress_test.py`](https://github.com/halcyon-past/tldextract-rs/blob/main/stress_test/run_stress_test.py) across 5,000+ distinct hosts, 22 TLDs/private suffixes, Punycode/IDNA, IPv4/IPv6, ports, and paths (with exact output equality verified):

| Workload | `tldextract 5.4.0` (Python) | `tldextract-rs 0.1.0` (Rust) | Speedup |
| :--- | :--- | :--- | :--- |
| **1M diverse URLs (`extract_domains_many` vs loop)** | 2.100 s (476,181 URLs/s) | **0.141 s (7,083,023 URLs/s)** | **14.87x faster** |
| **5M diverse URLs (`extract_many` vs loop)** | 10.761 s (464,634 URLs/s) | **1.488 s (3,359,315 URLs/s)** | **7.23x faster** |
| **5M diverse URLs (`extract_domains_many` vs loop)** | 10.761 s (464,634 URLs/s) | **0.719 s (6,950,948 URLs/s)** | **14.96x faster** |
| **8-thread crawler (200k URLs)** | 0.412 s | **0.017 s** | **23.64x faster** (GIL-free) |

---

## Comparison vs `tld` & `publicsuffix2` (1M URLs)

Measured on **Apple M3 (8 cores, macOS, Python 3.12)**:

| Library | Mode | 1M URLs | Throughput | `tldextract_rs` (`extract_domains_many`) Speedup |
| :--- | :--- | :--- | :--- | :--- |
| **`tldextract`** (`5.4.0`) | Loop | 2.058 s | 485,974 URLs/s | **17.90x faster** |
| **`tld`** (`0.13.2`) | Loop | 1.649 s | 606,400 URLs/s | **14.34x faster** |
| **`publicsuffix2`** (`2.20191221`) | Loop | 1.586 s | 630,548 URLs/s | **13.79x faster** |
| **`tldextract-rs`** | Single-URL loop | **0.376 s** | **2,662,179 URLs/s** | — |
| **`tldextract-rs`** | `extract_many` | **0.213 s** | **4,702,439 URLs/s** | — |
| **`tldextract-rs`** | `extract_domains_many` | **0.115 s** | **8,694,669 URLs/s** | Baseline |
