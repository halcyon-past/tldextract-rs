"""Blazing-fast, zero-dependency Rust drop-in replacement for Python's ``tldextract``."""

from __future__ import annotations

from tldextract_rs._tldextract_rs import (
    ExtractResult,
    TLDExtract,
    __version__,
    extract,
    extract_domains_many,
    extract_many,
)


def update(fetch_now: bool = False) -> None:
    """No-op update helper for upstream ``tldextract`` compatibility.

    ``tldextract-rs`` uses an offline compile-time Public Suffix List snapshot.
    """
    _ = fetch_now


__all__ = [
    "ExtractResult",
    "TLDExtract",
    "__version__",
    "extract",
    "extract_domains_many",
    "extract_many",
    "update",
]
