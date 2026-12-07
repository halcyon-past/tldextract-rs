---
title: API Reference — tldextract-rs
description: Full API reference for extract, extract_many, extract_domains_many, TLDExtract, ExtractResult, and extract_urllib.
---

# API Reference

## Module-Level Functions

### `extract(url: str, include_psl_private_domains: bool = False) -> ExtractResult`

Extracts subdomain, domain, and suffix from `url` using the default global `TLDExtract` instance.

### `extract_urllib(url: urllib.parse.ParseResult | urllib.parse.SplitResult, include_psl_private_domains: bool | None = None) -> ExtractResult`

Extracts subdomain, domain, and suffix from a pre-parsed `urllib.parse.ParseResult` or `urllib.parse.SplitResult` without re-parsing the scheme/path in Python.

### `extract_many(urls: Sequence[str], include_psl_private_domains: bool = False) -> list[ExtractResult]`

Batch-extracts a sequence of URLs in parallel across all CPU cores with the Python GIL released (`rayon`).

### `extract_domains_many(urls: Sequence[str], include_psl_private_domains: bool = False) -> list[str]`

Zero-object fast path that returns `registered_domain` strings directly for each URL in `urls` with the GIL released.

---

## `ExtractResult`

Immutable result object matching upstream `tldextract.ExtractResult`:

| Attribute / Property | Type | Description |
| :--- | :--- | :--- |
| `subdomain` | `str` | Subdomain portion (e.g., `"forums.news"`). |
| `domain` | `str` | Registered domain label, or IP literal if host is an IP. |
| `suffix` | `str` | Public suffix (e.g., `"co.uk"`), or `""` if none. |
| `is_private` | `bool` | `True` if the matched suffix is in the PSL private section. |
| `registered_domain` | `str` | `"{domain}.{suffix}"` when both exist, else `""`. |
| `top_domain_under_public_suffix` | `str` | Alias for `registered_domain` (upstream parity). |
| `fqdn` | `str` | Fully qualified domain name when `domain` and `suffix` exist, else `""`. |
| `ipv4` | `str` | IPv4 address string if the host is an IPv4 address, else `""`. |
| `ipv6` | `str` | IPv6 address string (without brackets) if host is IPv6, else `""`. |

Supports tuple unpacking (`subdomain, domain, suffix = result`), equality, hashing, and `repr()`.

---

## `TLDExtract`

```python
from tldextract_rs import TLDExtract

extractor = TLDExtract(
    cache_dir=None,
    suffix_list_urls=(),
    fallback_to_snapshot=True,
    include_psl_private_domains=False,
    extra_suffixes=(),
)
```

### Parameters

- `cache_dir` (`str | os.PathLike[str] | None`): Accepted for upstream API compatibility.
- `suffix_list_urls` (`Iterable[str]`): Supports local `file://` URLs and local file paths to load a custom PSL `.dat` file in pure Rust; remote `http(s)://` URLs emit a `UserWarning` and use the bundled static snapshot.
- `fallback_to_snapshot` (`bool`): Defaults to `True` (falls back to the compile-time static PSL snapshot if a local `file://` path cannot be loaded).
- `include_psl_private_domains` (`bool`): Whether to treat PSL private domains (e.g., `s3.amazonaws.com`, `github.io`) as public suffixes.
- `extra_suffixes` (`Iterable[str]`): Additional custom suffixes to recognize.

### Methods

- `__call__(url: str, include_psl_private_domains: bool | None = None) -> ExtractResult`
- `extract_str(url: str, include_psl_private_domains: bool | None = None) -> ExtractResult`
- `extract_many(urls: Sequence[str], include_psl_private_domains: bool | None = None) -> list[ExtractResult]`
- `extract_domains_many(urls: Sequence[str], include_psl_private_domains: bool | None = None) -> list[str]`
- `update(fetch_now: bool = False) -> None`
