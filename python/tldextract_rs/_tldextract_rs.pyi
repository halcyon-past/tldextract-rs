from __future__ import annotations

import urllib.parse
from collections.abc import Iterable, Iterator
from os import PathLike
from typing import Any

__version__: str

class ExtractResult:
    subdomain: str
    domain: str
    suffix: str
    is_private: bool
    registry_suffix: str
    __match_args__: tuple[str, str, str, str, str]

    def __init__(
        self,
        subdomain: str,
        domain: str,
        suffix: str,
        is_private: bool = False,
        registry_suffix: str | None = None,
    ) -> None: ...
    @property
    def fqdn(self) -> str: ...
    @property
    def ipv4(self) -> str: ...
    @property
    def ipv6(self) -> str: ...
    @property
    def registered_domain(self) -> str: ...
    @property
    def top_domain_under_public_suffix(self) -> str: ...
    @property
    def top_domain_under_registry_suffix(self) -> str: ...
    @property
    def reverse_domain_name(self) -> str: ...
    def __repr__(self) -> str: ...
    def __eq__(self, other: object) -> bool: ...
    def __ne__(self, other: object) -> bool: ...
    def __lt__(self, other: ExtractResult) -> bool: ...
    def __le__(self, other: ExtractResult) -> bool: ...
    def __gt__(self, other: ExtractResult) -> bool: ...
    def __ge__(self, other: ExtractResult) -> bool: ...
    def __hash__(self) -> int: ...
    def __iter__(self) -> Iterator[str]: ...

class TLDExtract:
    include_psl_private_domains: bool
    fallback_to_snapshot: bool
    extra_suffixes: list[str]

    def __init__(
        self,
        cache_dir: str | PathLike[str] | None = None,
        suffix_list_urls: Iterable[str] | None = None,
        fallback_to_snapshot: bool = True,
        include_psl_private_domains: bool = False,
        extra_suffixes: Iterable[str] | None = None,
        cache_fetch_timeout: str | float | None = None,
    ) -> None: ...
    def __call__(
        self,
        url: str,
        include_psl_private_domains: bool | None = None,
        session: Any = None,
    ) -> ExtractResult: ...
    def extract_str(
        self,
        url: str,
        include_psl_private_domains: bool | None = None,
    ) -> ExtractResult: ...
    def extract_urllib(
        self,
        url: urllib.parse.ParseResult | urllib.parse.SplitResult,
        include_psl_private_domains: bool | None = None,
        session: Any = None,
    ) -> ExtractResult: ...
    def extract_many(
        self,
        urls: Iterable[str],
        include_psl_private_domains: bool | None = None,
    ) -> list[ExtractResult]: ...
    def extract_domains_many(
        self,
        urls: Iterable[str],
        include_psl_private_domains: bool | None = None,
    ) -> list[str]: ...
    def update(self, fetch_now: bool = False, session: Any = None) -> None: ...
    @property
    def tlds(self) -> list[str]: ...

def extract(
    url: str,
    include_psl_private_domains: bool | None = None,
) -> ExtractResult: ...
def extract_many(
    urls: Iterable[str],
    include_psl_private_domains: bool | None = None,
) -> list[ExtractResult]: ...
def extract_domains_many(
    urls: Iterable[str],
    include_psl_private_domains: bool | None = None,
) -> list[str]: ...
