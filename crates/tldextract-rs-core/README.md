# tldextract-rs-core

[![Crates.io](https://img.shields.io/crates/v/tldextract-rs-core)](https://crates.io/crates/tldextract-rs-core)
[![docs.rs](https://docs.rs/tldextract-rs-core/badge.svg)](https://docs.rs/tldextract-rs-core)
[![forbid(unsafe_code)](https://img.shields.io/badge/rust-forbid(unsafe__code)-brightgreen.svg)](https://tldextract-rs.aritro.cloud/adr/0004-zero-unsafe-and-zero-python-deps/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/halcyon-past/tldextract-rs/blob/main/LICENSE)

Pure-Rust, `#![forbid(unsafe_code)]`, panic-free URL and domain extraction library backed by a compile-time Public Suffix List (PSL) trie, with parallel batch extraction via `rayon`.

Powers the Python [`tldextract-rs`](https://pypi.org/project/tldextract-rs/) drop-in replacement for `tldextract`.

## Features

- **Compile-time static PSL trie**: Works completely offline out of the box with zero runtime network requests.
- **Custom PSL & extra suffixes**: Supports `extra_suffixes`, `include_private`, and loading custom local PSL `.dat` files (`with_custom_psl_file` / `with_custom_psl_str`).
- **Parallel batching**: `extract_many` and zero-allocation-result `extract_domains_many` fan out across all CPU cores using `rayon`.
- **Memory-safe & panic-free**: `#![forbid(unsafe_code)]` with zero `.unwrap()` or `.expect()` in library code.

## Installation

```bash
cargo add tldextract-rs-core
```

## Quick Start

```rust
use tldextract_rs_core::TldExtractor;

let extractor = TldExtractor::new();
let res = extractor.extract("https://forums.news.bbc.co.uk/article/123", None);

assert_eq!(res.subdomain, "forums.news");
assert_eq!(res.domain, "bbc");
assert_eq!(res.suffix, "co.uk");
assert_eq!(res.registered_domain(), "bbc.co.uk");
assert_eq!(res.fqdn(), "forums.news.bbc.co.uk");
```

### Custom Configuration & Parallel Batch Extraction

```rust
use tldextract_rs_core::TldExtractor;

let extractor = TldExtractor::builder()
    .include_private(true)
    .extra_suffixes(["internal"])
    .build()
    .expect("valid suffix configuration");

let domains = extractor.extract_domains_many(
    &[
        "https://docs.rs/tldextract-rs-core",
        "https://app.s3.amazonaws.com/bucket",
        "http://192.168.1.1:8080/admin",
    ],
    None,
);
assert_eq!(domains, vec!["docs.rs", "app.s3.amazonaws.com", ""]);
```

## Links

- **Documentation**: [tldextract-rs.aritro.cloud](https://tldextract-rs.aritro.cloud/)
- **API Docs**: [docs.rs/tldextract-rs-core](https://docs.rs/tldextract-rs-core)
- **Repository**: [github.com/halcyon-past/tldextract-rs](https://github.com/halcyon-past/tldextract-rs)
