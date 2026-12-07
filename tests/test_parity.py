"""Parity tests comparing tldextract_rs against upstream tldextract."""

from __future__ import annotations

import urllib.parse

import pytest
import tldextract

import tldextract_rs

_UPSTREAM_PUBLIC = tldextract.TLDExtract(
    suffix_list_urls=(),
    fallback_to_snapshot=True,
    include_psl_private_domains=False,
)
_UPSTREAM_PRIVATE = tldextract.TLDExtract(
    suffix_list_urls=(),
    fallback_to_snapshot=True,
    include_psl_private_domains=True,
)
_RS_PUBLIC = tldextract_rs.TLDExtract(include_psl_private_domains=False)
_RS_PRIVATE = tldextract_rs.TLDExtract(include_psl_private_domains=True)

PARITY_URLS = [
    # Standard TLDs
    "http://www.google.com",
    "https://forums.news.bbc.co.uk/article/123",
    "http://www.worldbank.org.kg/",
    "http://sub.domain.com:8080/path?a=1&b=2#frag",
    # Wildcards and exceptions
    "http://waiterrant.blogspot.com",
    "http://my.ec2.compute.amazonaws.com",
    "http://www.ck",
    "http://foo.bar.ck",
    # Private domains
    "https://user.github.io/repo",
    "https://bucket.s3.amazonaws.com/key",
    # IDNA / Punycode / IDN dots
    "http://xn--bcher-kva.example.com",
    "http://www.bücher.ch",
    "http://example\u3002com",
    "http://example\uff0eco\uff61uk",
    # IPv4 and IPv6
    "http://127.0.0.1/path",
    "http://0127.0.0.1/path",
    "http://192.168.0.1:8080",
    "http://[2001:db8::1]/path",
    "http://[aBcD:ef01:2345:6789:aBcD:ef01:127.0.0.1]/path",
    "http://[::1]:8000/",
    # Userinfo, scheme-less, trailing dots, case preservation
    "http://user:pass@www.Example.COM:8080/Path",
    "//cdn.example.org/assets/app.js",
    "www.example.com.",
    "localhost:8080",
    "intranet",
    "",
    "http://256.1.1.1",
    "http://127.0.0.1.1",
]


def _assert_result_parity(
    url: str,
    rs_res: tldextract_rs.ExtractResult,
    up_res: tldextract.ExtractResult,
) -> None:
    assert rs_res.subdomain == up_res.subdomain, f"subdomain mismatch for {url!r}"
    assert rs_res.domain == up_res.domain, f"domain mismatch for {url!r}"
    assert rs_res.suffix == up_res.suffix, f"suffix mismatch for {url!r}"
    assert rs_res.is_private == up_res.is_private, f"is_private mismatch for {url!r}"
    assert rs_res.registry_suffix == up_res.registry_suffix, f"registry_suffix mismatch for {url!r}"
    assert rs_res.fqdn == up_res.fqdn, f"fqdn mismatch for {url!r}"
    assert rs_res.ipv4 == up_res.ipv4, f"ipv4 mismatch for {url!r}"
    assert rs_res.ipv6 == up_res.ipv6, f"ipv6 mismatch for {url!r}"
    assert rs_res.top_domain_under_public_suffix == up_res.top_domain_under_public_suffix, (
        f"top_domain_under_public_suffix mismatch for {url!r}"
    )
    assert rs_res.top_domain_under_registry_suffix == up_res.top_domain_under_registry_suffix, (
        f"top_domain_under_registry_suffix mismatch for {url!r}"
    )
    assert rs_res.reverse_domain_name == up_res.reverse_domain_name, (
        f"reverse_domain_name mismatch for {url!r}"
    )
    assert repr(rs_res) == repr(up_res), f"repr mismatch for {url!r}"


@pytest.mark.parametrize("url", PARITY_URLS)
def test_parity_public_suffixes(url: str) -> None:
    _assert_result_parity(url, _RS_PUBLIC(url), _UPSTREAM_PUBLIC(url))


@pytest.mark.parametrize("url", PARITY_URLS)
def test_parity_private_domains(url: str) -> None:
    _assert_result_parity(url, _RS_PRIVATE(url), _UPSTREAM_PRIVATE(url))


@pytest.mark.parametrize(
    "url",
    [
        "https://forums.news.bbc.co.uk/article/123",
        "http://user:pass@www.Example.COM:8080/Path",
        "//cdn.example.org/assets/app.js",
        "http://[2001:db8::1]:8080/path",
        "http://waiterrant.blogspot.com/2020/01",
    ],
)
def test_parity_extract_urllib(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    split = urllib.parse.urlsplit(url)
    _assert_result_parity(
        url, _RS_PUBLIC.extract_urllib(parsed), _UPSTREAM_PUBLIC.extract_urllib(parsed)
    )
    _assert_result_parity(
        url, _RS_PRIVATE.extract_urllib(split), _UPSTREAM_PRIVATE.extract_urllib(split)
    )
