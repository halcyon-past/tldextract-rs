---
title: FAQ — tldextract-rs
description: Frequently asked questions about tldextract-rs, drop-in compatibility with tldextract, offline Public Suffix List support, GIL release, and Python 3.13t.
---

# Frequently Asked Questions

### Is `tldextract-rs` a true drop-in replacement for `tldextract`?

Yes. For standard usage, replace `import tldextract` with `import tldextract_rs as tldextract`. `extract()`, `TLDExtract`, and `ExtractResult` (including `subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`, tuple unpacking, `include_psl_private_domains`, and `extra_suffixes`) match upstream `tldextract`.

### Does `tldextract-rs` make network requests at runtime?

No. By default, `tldextract-rs` uses a compile-time static Public Suffix List trie embedded directly in the Rust binary. It works completely offline with ~1–2 MB static trie footprint and ~0.66 ms cold start. You can also load a custom local PSL `.dat` file via `TLDExtract(suffix_list_urls=["file:///path/to/public_suffix_list.dat"])`; passing remote `http(s)://` URLs emits a `UserWarning` and uses the bundled static snapshot.

### Does `extract_many` block other Python threads?

No. Both `extract_many()` and `extract_domains_many()` release the Python GIL (`py.allow_threads`) before fanning out across CPU cores with `rayon`.

### How is memory safety guaranteed?

Both Rust crates (`tldextract-rs-core` and `tldextract-rs-py`) enforce `#![forbid(unsafe_code)]` at the compiler level and forbid `.unwrap()` / `.expect()` in library code.

### Which Python versions are supported?

Python 3.10, 3.11, 3.12, and 3.13 (including free-threaded `3.13t`), distributed via `abi3-py310` wheels.

### Why switch from `tldextract` to `tldextract-rs`?

`tldextract-rs` is a 1-line drop-in replacement (`import tldextract_rs as tldextract`) that eliminates `requests`/`filelock`/`idna` runtime dependencies, removes first-import network/cache latency (~0.83 ms cold start vs ~88 ms), and adds GIL-free multi-core batching (`extract_many` and `extract_domains_many`) reaching 7M+ URLs/sec.

### How do I extract root domains from 1 million URLs in Python?

Use `extract_domains_many(urls)` for the fastest zero-object path:

```python
from tldextract_rs import extract_domains_many

domains = extract_domains_many(urls)  # releases the GIL and runs across all CPU cores
```

### Does `tldextract-rs` work in Docker, AWS Lambda, or air-gapped environments?

Yes. Because the Mozilla Public Suffix List is compiled into a static Rust trie at build time, `tldextract-rs` requires no network access, no writable cache directory, and no runtime dependencies.

### How is the bundled Public Suffix List kept up to date?

An automated GitHub Actions workflow checks the upstream Mozilla Public Suffix List weekly and opens a pull request against `main` whenever the list changes. Those snapshot updates ship in regular `tldextract-rs` releases rather than cutting a new PyPI release for every upstream PSL commit.

If you need a newly added TLD or private suffix immediately between releases, you do not need to wait for a new wheel:

```python
from tldextract_rs import TLDExtract

# Add specific suffixes immediately
ext = TLDExtract(extra_suffixes=["newtld"])

# Or load a newer local PSL snapshot file
ext = TLDExtract(suffix_list_urls=["file:///path/to/public_suffix_list.dat"])
```
