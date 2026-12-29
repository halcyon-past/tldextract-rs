<p align="center">
  <img src="https://raw.githubusercontent.com/halcyon-past/tldextract-rs/main/docs/assets/banner.jpg" alt="tldextract-rs — Rust-Powered Public Suffix & URL Domain Extraction for Python" width="100%" />
</p>

# tldextract-rs

[![CI](https://github.com/halcyon-past/tldextract-rs/actions/workflows/ci.yml/badge.svg)](https://github.com/halcyon-past/tldextract-rs/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/tldextract-rs)](https://pypi.org/project/tldextract-rs/)
[![conda-forge](https://img.shields.io/conda/vn/conda-forge/tldextract-rs.svg)](https://anaconda.org/conda-forge/tldextract-rs)
[![Python versions](https://img.shields.io/pypi/pyversions/tldextract-rs)](https://pypi.org/project/tldextract-rs/)
[![forbid(unsafe_code)](https://img.shields.io/badge/rust-forbid(unsafe__code)-brightgreen.svg)](https://tldextract-rs.aritro.cloud/adr/0004-zero-unsafe-and-zero-python-deps/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Fast, zero-dependency Rust drop-in replacement for Python's `tldextract`.**

Extract subdomains, domains, and public suffixes with a 1-line swap, zero Python runtime dependencies, a compile-time Public Suffix List (PSL) trie, and GIL-released multi-core batch processing. See [Benchmarks](#benchmarks) below for reproducible comparisons against `tldextract` `5.4.0`.

---

## Why `tldextract-rs`?

- **1-line drop-in swap**: `import tldextract_rs as tldextract` — 100% API and PSL parity with upstream `tldextract` (`extract`, `TLDExtract`, `ExtractResult`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`, `include_psl_private_domains`, `extra_suffixes`, `cache_dir`, `suffix_list_urls`).
- **Zero Python runtime dependencies**: Pure `abi3` Rust extension wheel (`dependencies = []`). No `requests`, no `filelock`, no `idna` Python overhead.
- **Instant cold start & tiny footprint**: Compile-time static PSL trie baked into the binary (~1–2 MB static PSL trie footprint, ~0.83 ms cold start, offline by default).
- **GIL-free multi-core batching**: `extract_many()` and the zero-object `extract_domains_many()` fast path release the Python GIL and parallelize across all CPU cores via `rayon`.
- **Memory-safe & panic-free**: `#![forbid(unsafe_code)]` across the entire Rust workspace; zero `.unwrap()` / `.expect()` in library code.

---

## Installation

### Python (PyPI)

```bash
pip install tldextract-rs
```

Requires Python 3.10–3.13 (including free-threaded `3.13t`). Pre-built `abi3` wheels are published for Linux (`manylinux` & `musllinux`, `x86_64` & `aarch64`), macOS (`x86_64` & `arm64`), and Windows (`x86_64`).

### Python (`conda-forge`)

```bash
conda install -c conda-forge tldextract-rs
# or with mamba / pixi:
mamba install -c conda-forge tldextract-rs
pixi add tldextract-rs
```

Maintained on [`conda-forge/tldextract-rs-feedstock`](https://github.com/conda-forge/tldextract-rs-feedstock).

### Rust (`crates.io`)

```bash
cargo add tldextract-rs-core
```

See [`crates/tldextract-rs-core/README.md`](crates/tldextract-rs-core/README.md) and [docs.rs/tldextract-rs-core](https://docs.rs/tldextract-rs-core) for Rust API usage.

---

## Quick Start

<p align="center">
  <img src="https://raw.githubusercontent.com/halcyon-past/tldextract-rs/main/docs/assets/demo.gif" alt="tldextract-rs 1-line drop-in swap and 1M URL benchmark demo" width="100%" />
</p>

### 1-Line Drop-In Swap

```python
import tldextract_rs as tldextract

res = tldextract.extract("https://forums.news.bbc.co.uk/article/123")
print(res.subdomain)  # 'forums.news'
print(res.domain)  # 'bbc'
print(res.suffix)  # 'co.uk'
print(res.registered_domain)  # 'bbc.co.uk'
print(res.fqdn)  # 'forums.news.bbc.co.uk'
```

### Reusable Extractor (`TLDExtract`)

```python
from tldextract_rs import TLDExtract

extractor = TLDExtract(
    include_psl_private_domains=True,
    extra_suffixes=("internal", "corp"),
)
res = extractor("https://app.s3.amazonaws.com")
print(res.domain, res.suffix, res.is_private)
```

### High-Throughput Batch Extraction (GIL-Released)

```python
from tldextract_rs import extract_domains_many, extract_many

urls = [
    "https://docs.python.org/3/",
    "https://sub.example.co.uk/path?q=1",
    "http://192.168.1.1:8080/admin",
]

# Returns list[ExtractResult] in parallel across all CPU cores
results = extract_many(urls)

# Zero-object fast path: returns list[str] of registered domains directly
domains = extract_domains_many(urls)
print(domains)  # ['python.org', 'example.co.uk', '']
```

### CLI Usage

```bash
# Extract a single URL (human-readable or JSON)
tldextract-rs https://forums.news.bbc.co.uk
tldextract-rs --json https://forums.news.bbc.co.uk

# Stream URLs from stdin
cat urls.txt | tldextract-rs --json
```

---

## Benchmarks

Reproducible comparison of **`tldextract-rs` `0.1.0`** vs. **`tldextract` `5.4.0`** on **Apple M3 (8 cores, 8 GB RAM, macOS, Python 3.12)** using [`benchmarks/bench_tldextract.py`](benchmarks/bench_tldextract.py) and [`stress_test/run_stress_test.py`](stress_test/run_stress_test.py):

```bash
uv run python benchmarks/bench_tldextract.py
uv run python stress_test/run_stress_test.py
```

| Benchmark | Dataset | `tldextract 5.4.0` (Python) | `tldextract-rs 0.1.0` (Rust) | Speedup / Delta |
| :--- | :--- | :--- | :--- | :--- |
| **Cold start + 1st extract** | 1 URL (fresh subprocess) | 88.34 ms | **0.83 ms** | **106.35x faster** |
| **Peak process RSS** | 1 URL (fresh subprocess) | 43.05 MB | **18.94 MB** | **2.27x smaller RSS** |
| **Single-URL loop** | 100k URLs | 0.205 s (488k URLs/s) | **0.032 s (3.09M URLs/s)** | **6.33x faster** |
| **Single-URL loop** | 1M URLs | 2.061 s (485k URLs/s) | **0.330 s (3.03M URLs/s)** | **6.25x faster** |
| **Batch (`extract_many`)** | 1M URLs | — | **0.173 s (5.78M URLs/s)** | Multi-core `rayon` |
| **Domain fast path (`extract_domains_many`)** | 1M URLs | — | **0.140 s (7.15M URLs/s)** | Zero-object `rayon` |
| **Real-world diverse URLs (`extract_domains_many` vs loop)** | 5M URLs | 10.761 s (465k URLs/s) | **0.719 s (6.95M URLs/s)** | **14.96x faster** |
| **8-thread crawler** | 200k diverse URLs | 0.412 s | **0.017 s** | **23.64x faster** (GIL-free) |

See [Benchmarks](docs/benchmarks.md) and [`benchmarks/bench_tldextract.py`](benchmarks/bench_tldextract.py) for full methodology and reproducible commands.

---

## Architecture & Design Choices

```mermaid
flowchart LR
    Py["Python Caller"] --> PyO3["PyO3 Binding (GIL released for batch)"]
    PyO3 --> Rayon["Rayon Thread Pool"]
    Rayon --> Trie["Static Compile-Time PSL Trie"]
    Trie --> Out["Zero-Copy / Minimal-Alloc Result"]
```

- **Why `abi3` wheels (`abi3-py310`):** Compiling once against the Python Stable ABI produces a single wheel per OS/architecture across Python 3.10–3.13+ (including free-threaded `3.13t`) instead of a large per-version CI build matrix. The trade-off is avoiding version-specific CPython internal APIs, which fits a self-contained string/URL parser cleanly.
- **Why a compile-time static PSL trie:** Embedding the Public Suffix List directly into the compiled binary yields `~0.83 ms` cold starts and zero runtime network or filesystem I/O (ideal for Docker, AWS Lambda, and air-gapped environments). The trade-off is that upstream ICANN/PSL updates require either a newer wheel release—mitigated by our weekly [automated PSL update workflow](.github/workflows/update-psl.yml)—or passing `extra_suffixes` / `suffix_list_urls=["file://..."]` between releases.

See [`docs/adr/`](docs/adr/README.md) for the full Architecture Decision Records.

---

## Use Cases

- **Web Crawlers & Scrapers**: Deduplicate hostnames and group crawl queues by `registered_domain` at 7M+ URLs/sec without blocking Python threads.
- **Cybersecurity & Threat Intelligence**: Normalize IOCs, phishing URLs, IPv4/IPv6 literals, IDNA/Punycode domains, and private suffixes (`s3.amazonaws.com`, `blogspot.com`, `github.io`) in offline/air-gapped pipelines.
- **RAG & LLM Data Pipelines**: Clean, filter, and attribute millions of scraped web documents per second with zero Python runtime dependencies (`dependencies = []`).
- **High-Throughput ETL & Serverless (AWS Lambda / Docker)**: ~0.83 ms cold start and no runtime network calls or file locks on first import.

---

## Documentation

- [Installation](docs/installation.md)
- [Usage Guide](docs/usage.md)
- [API Reference](docs/api.md)
- [CLI Reference](docs/cli.md)
- [Benchmarks](docs/benchmarks.md)
- [FAQ](docs/faq.md)
- [Architecture Decision Records (ADRs)](docs/adr/README.md)

---

## Contributing & Security

- Read [CONTRIBUTING.md](CONTRIBUTING.md) for local setup (`.venv`, `maturin develop`, `make check`, `pre-commit`).
- See [SECURITY.md](SECURITY.md) for vulnerability reporting.
- Licensed under the [MIT License](LICENSE).

---

## Credits

**Created by [Aritro Saha](https://aritro.cloud)** · [Documentation](https://tldextract-rs.aritro.cloud/) · [PyPI](https://pypi.org/project/tldextract-rs/) · [conda-forge](https://anaconda.org/conda-forge/tldextract-rs) · [crates.io](https://crates.io/crates/tldextract-rs-core) · [GitHub](https://github.com/halcyon-past/tldextract-rs)

Inspired by and API-compatible with [`john-kurkowski/tldextract`](https://github.com/john-kurkowski/tldextract) and the [Mozilla Public Suffix List](https://publicsuffix.org/).
