# Frequently Asked Questions

### Is `tldextract-rs` a true drop-in replacement for `tldextract`?

Yes. For standard usage, replace `import tldextract` with `import tldextract_rs as tldextract`. `extract()`, `TLDExtract`, and `ExtractResult` (including `subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`, tuple unpacking, `include_psl_private_domains`, and `extra_suffixes`) match upstream `tldextract`.

### Does `tldextract-rs` make network requests at runtime?

No. By default, `tldextract-rs` uses a compile-time static Public Suffix List trie embedded directly in the Rust binary. It works completely offline with ~1–2 MB RAM and ~1–3 ms cold start.

### Does `extract_many` block other Python threads?

No. Both `extract_many()` and `extract_domains_many()` release the Python GIL (`py.allow_threads`) before fanning out across CPU cores with `rayon`.

### How is memory safety guaranteed?

Both Rust crates (`tldextract-rs-core` and `tldextract-rs-py`) enforce `#![forbid(unsafe_code)]` at the compiler level and forbid `.unwrap()` / `.expect()` in library code.

### Which Python versions are supported?

Python 3.10, 3.11, 3.12, and 3.13 (including free-threaded `3.13t`), distributed via `abi3-py310` wheels.
