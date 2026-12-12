---
title: Installation — tldextract-rs
description: Install tldextract-rs via pip on Linux, macOS, and Windows (Python 3.10–3.13 & 3.13t) with zero runtime dependencies.
---

# Installation

## From PyPI

Install [`tldextract-rs` from PyPI](https://pypi.org/project/tldextract-rs/):

```bash
pip install tldextract-rs
```

`tldextract-rs` distributes pre-built `abi3` wheels for Python **3.10, 3.11, 3.12, and 3.13** (including free-threaded `3.13t`) across:

- **Linux**: `manylinux` & `musllinux` (`x86_64`, `aarch64`)
- **macOS**: Intel (`x86_64`) & Apple Silicon (`arm64`)
- **Windows**: `x86_64`

Because `dependencies = []`, installing `tldextract-rs` pulls **zero** third-party Python packages.

---

## From crates.io (Rust)

To use the pure-Rust core directly in a Rust project, add [`tldextract-rs-core`](https://crates.io/crates/tldextract-rs-core):

```bash
cargo add tldextract-rs-core
```

API documentation is available on [docs.rs/tldextract-rs-core](https://docs.rs/tldextract-rs-core).

---

## Building from Source

If no wheel is available for your platform, `pip` will build from the source distribution using Rust (`1.80+`) and `maturin`:

```bash
# Ensure Rust toolchain is installed (https://rustup.rs/)
pip install tldextract-rs --no-binary tldextract-rs
```

For local development:

```bash
git clone https://github.com/halcyon-past/tldextract-rs.git
cd tldextract-rs
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
maturin develop --release
```
