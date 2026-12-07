# tldextract-rs

**Blazing-fast, zero-dependency Rust drop-in replacement for Python's `tldextract`.**

`tldextract-rs` accurately separates a URL's subdomain, domain, and public suffix using the Mozilla Public Suffix List (PSL) — powered by a `#![forbid(unsafe_code)]` Rust core, a compile-time static PSL trie, and GIL-released multi-core batching.

---

## Key Highlights

- **1-line drop-in swap**: `import tldextract_rs as tldextract`
- **Zero Python runtime dependencies**: `dependencies = []` — pure `abi3` Rust extension wheel.
- **Instant cold start**: ~1–3 ms startup and ~1–2 MB RAM using a static compile-time PSL trie.
- **100% upstream `tldextract` parity**: Supports `subdomain`, `domain`, `suffix`, `registered_domain`, `fqdn`, `ipv4`, `ipv6`, `is_private`, `include_psl_private_domains`, `extra_suffixes`, IDNA/Punycode, and IPv4/IPv6 literals.
- **GIL-free multi-core batching**: `extract_many()` and `extract_domains_many()` release the Python GIL and parallelize across all CPU cores with `rayon`.

---

## Quick Example

```python
import tldextract_rs as tldextract

result = tldextract.extract("https://forums.news.bbc.co.uk/article/123")
assert result.subdomain == "forums.news"
assert result.domain == "bbc"
assert result.suffix == "co.uk"
assert result.registered_domain == "bbc.co.uk"
assert result.fqdn == "forums.news.bbc.co.uk"
```

---

## Next Steps

- [Install `tldextract-rs`](installation.md)
- [Explore the Usage Guide](usage.md)
- [Browse the API Reference](api.md)
- [Review Architecture Decision Records](adr/README.md)

---

**Created by [Aritro Saha](https://aritro.cloud)** · [GitHub](https://github.com/halcyon-past/tldextract-rs) · [PyPI](https://pypi.org/project/tldextract-rs/)
