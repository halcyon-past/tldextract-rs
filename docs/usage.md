---
title: Usage Guide — tldextract-rs
description: Drop-in replacement examples for tldextract, GIL-free extract_many and extract_domains_many batching, private PSL domains, and extra_suffixes.
---

# Usage Guide

## 1-Line Drop-In Replacement

Replace `import tldextract` with:

```python
import tldextract_rs as tldextract

res = tldextract.extract("http://forums.news.bbc.co.uk/")
print(res.subdomain)  # "forums.news"
print(res.domain)  # "bbc"
print(res.suffix)  # "co.uk"
print(res.registered_domain)  # "bbc.co.uk"
print(res.fqdn)  # "forums.news.bbc.co.uk"
```

---

## Configuring `TLDExtract`

Use `TLDExtract` when you need custom options such as private PSL domains (`s3.amazonaws.com`, `blogspot.com`, `github.io`), a local `file://` Public Suffix List file, or custom internal suffixes:

```python
from tldextract_rs import TLDExtract

extractor = TLDExtract(
    include_psl_private_domains=True,
    extra_suffixes=("corp", "internal.local"),
)

res = extractor("https://my-bucket.s3.amazonaws.com/key")
print(res.subdomain)  # ""
print(res.domain)  # "my-bucket"
print(res.suffix)  # "s3.amazonaws.com"
print(res.is_private)  # True

# Load a custom local PSL .dat file offline (remote http/https URLs emit a UserWarning)
# local_ext = TLDExtract(suffix_list_urls=["file:///etc/psl/public_suffix_list.dat"])
```

---

## High-Throughput Batch Extraction

For ETL pipelines, crawlers, threat-intel feeds, and RAG pre-processing, avoid Python `for` loops and use the GIL-released batch methods:

```python
from tldextract_rs import extract_domains_many, extract_many

urls = [
    "https://docs.python.org/3/library/urllib.html",
    "https://api.github.com/repos/halcyon-past/tldextract-rs",
    "http://192.168.1.1:8080/status",
]

# Full ExtractResult objects computed in parallel across all CPU cores
results = extract_many(urls)
for r in results:
    print(r.registered_domain, r.suffix)

# Zero-object fast path: returns list[str] of registered domains directly
domains = extract_domains_many(urls)
print(domains)  # ["python.org", "github.com", ""]
```

You can also call `extractor.extract_many(urls)` and `extractor.extract_domains_many(urls)` on a configured `TLDExtract` instance.

---

## IPv4, IPv6, and Internationalized Domain Names (IDN)

```python
import tldextract_rs as tldextract

# IPv4
ip4 = tldextract.extract("http://127.0.0.1:8080/api")
print(ip4.domain, ip4.ipv4)  # "127.0.0.1" "127.0.0.1"

# IPv6
ip6 = tldextract.extract("http://[::1]:8000/")
print(ip6.domain, ip6.ipv6)  # "[::1]" "::1"

# IDN / Punycode
idn = tldextract.extract("https://münchen.de")
print(idn.registered_domain)  # "münchen.de"
```
