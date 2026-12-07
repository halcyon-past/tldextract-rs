"""Unit tests for tldextract_rs public API, properties, options, and CLI."""

from __future__ import annotations

import io
import json
import urllib.parse
from pathlib import Path
from unittest.mock import patch

import pytest

import tldextract_rs
from tldextract_rs import (
    ExtractResult,
    TLDExtract,
    __version__,
    extract,
    extract_domains_many,
    extract_many,
    update,
)
from tldextract_rs.__main__ import main as cli_main


def test_version_and_exports() -> None:
    assert isinstance(__version__, str)
    assert len(__version__) > 0
    assert tldextract_rs.ExtractResult is ExtractResult
    assert tldextract_rs.TLDExtract is TLDExtract
    update(fetch_now=False)
    update(fetch_now=True)


def test_extract_basic_and_properties() -> None:
    res = extract("https://forums.news.bbc.co.uk/article/123?x=1#top")
    assert res.subdomain == "forums.news"
    assert res.domain == "bbc"
    assert res.suffix == "co.uk"
    assert res.is_private is False
    assert res.registry_suffix == "co.uk"
    assert res.registered_domain == "bbc.co.uk"
    assert res.top_domain_under_public_suffix == "bbc.co.uk"
    assert res.top_domain_under_registry_suffix == "bbc.co.uk"
    assert res.fqdn == "forums.news.bbc.co.uk"
    assert res.reverse_domain_name == "co.uk.bbc.news.forums"
    assert res.ipv4 == ""
    assert res.ipv6 == ""


def test_extract_result_repr_ordering_hashing_unpacking() -> None:
    r1 = ExtractResult("www", "example", "com", False)
    r2 = ExtractResult("www", "example", "com", False, "com")
    r3 = ExtractResult("www", "example", "org", False)

    assert r1 == r2
    assert hash(r1) == hash(r2)
    assert r1 < r3
    assert r1 <= r2
    assert r3 > r1
    assert r3 >= r2
    assert (
        repr(r1)
        == "ExtractResult(subdomain='www', domain='example', suffix='com', is_private=False)"
    )

    sub, dom, suf = r1
    assert (sub, dom, suf) == ("www", "example", "com")

    # Pattern matching support
    match r1:
        case ExtractResult("www", "example", "com", False, "com"):
            matched = True
        case _:
            matched = False
    assert matched


def test_extract_result_private_constructor_and_ipv4_ipv6() -> None:
    priv = ExtractResult("myblog", "user", "blogspot.com", True, "com")
    assert priv.is_private is True
    assert priv.top_domain_under_public_suffix == "user.blogspot.com"
    assert priv.top_domain_under_registry_suffix == "blogspot.com"

    priv_default = ExtractResult("a", "b", "github.io", True)
    assert priv_default.registry_suffix == ""

    ip4 = extract("http://192.168.1.1:8080/admin")
    assert ip4.ipv4 == "192.168.1.1"
    assert ip4.ipv6 == ""
    assert ip4.registered_domain == ""
    assert ip4.fqdn == ""

    ip6 = extract("http://[2001:db8::1]:8443/path")
    assert ip6.ipv6 == "2001:db8::1"
    assert ip6.ipv4 == ""
    assert ip6.registered_domain == ""
    assert ip6.fqdn == ""


def test_tldextract_configuration_and_validation() -> None:
    with pytest.raises(ValueError, match="Public Suffix List"):
        TLDExtract(suffix_list_urls=(), cache_dir=None, fallback_to_snapshot=False)

    # Valid configurations
    ext_cache = TLDExtract(cache_dir="/tmp/cache", fallback_to_snapshot=False)
    assert ext_cache("https://example.com").registered_domain == "example.com"

    ext_urls = TLDExtract(
        suffix_list_urls=["https://publicsuffix.org/list/public_suffix_list.dat"],
        fallback_to_snapshot=False,
    )
    assert ext_urls.extract_str("https://example.com").domain == "example"
    ext_urls.update(fetch_now=False)

    ext_extra = TLDExtract(extra_suffixes=("internal", "corp.local"))
    res_extra = ext_extra("https://api.service.corp.local")
    assert res_extra.subdomain == "api"
    assert res_extra.domain == "service"
    assert res_extra.suffix == "corp.local"
    assert res_extra.registered_domain == "service.corp.local"
    assert "corp.local" in ext_extra.tlds
    assert len(ext_extra.tlds) > 1000


def test_include_psl_private_domains() -> None:
    ext_pub = TLDExtract(include_psl_private_domains=False)
    r_pub = ext_pub("https://foo.blogspot.com")
    assert r_pub.subdomain == "foo"
    assert r_pub.domain == "blogspot"
    assert r_pub.suffix == "com"
    assert r_pub.is_private is False

    r_priv = ext_pub("https://foo.blogspot.com", include_psl_private_domains=True)
    assert r_priv.subdomain == ""
    assert r_priv.domain == "foo"
    assert r_priv.suffix == "blogspot.com"
    assert r_priv.is_private is True
    assert r_priv.registry_suffix == "com"
    assert r_priv.top_domain_under_public_suffix == "foo.blogspot.com"
    assert r_priv.top_domain_under_registry_suffix == "blogspot.com"


def test_batch_extract_many_and_extract_domains_many() -> None:
    urls = [
        "https://docs.python.org/3/",
        "https://sub.example.co.uk/path?q=1",
        "http://192.168.1.1:8080/admin",
        "https://app.blogspot.com",
    ]
    results = extract_many(urls)
    assert len(results) == 4
    assert results[0].registered_domain == "python.org"
    assert results[1].registered_domain == "example.co.uk"
    assert results[2].ipv4 == "192.168.1.1"
    assert results[3].registered_domain == "blogspot.com"

    domains = extract_domains_many(urls)
    assert domains == ["python.org", "example.co.uk", "", "blogspot.com"]

    priv_domains = extract_domains_many(urls, include_psl_private_domains=True)
    assert priv_domains == ["python.org", "example.co.uk", "", "app.blogspot.com"]

    ext = TLDExtract(include_psl_private_domains=True)
    assert ext.extract_many(urls)[3].is_private is True
    assert ext.extract_domains_many(urls)[3] == "app.blogspot.com"


def test_cli_positional_json_domain_only_file_and_stdin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = cli_main(["https://forums.news.bbc.co.uk"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "forums.news bbc co.uk"

    rc = cli_main(["--json", "https://forums.news.bbc.co.uk"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out.strip())
    assert data == {
        "subdomain": "forums.news",
        "domain": "bbc",
        "suffix": "co.uk",
        "registered_domain": "bbc.co.uk",
        "is_private": False,
    }

    rc = cli_main(["--domain-only", "-p", "https://myblog.blogspot.com"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "myblog.blogspot.com"

    url_file = tmp_path / "urls.txt"
    url_file.write_text("https://docs.python.org\n\nhttps://example.co.uk\n", encoding="utf-8")
    rc = cli_main(["-f", str(url_file), "--domain-only"])
    assert rc == 0
    assert capsys.readouterr().out.splitlines() == ["python.org", "example.co.uk"]

    with patch("sys.stdin", io.StringIO("https://github.com\n")):
        rc = cli_main(["-"])
        assert rc == 0
        assert capsys.readouterr().out.rstrip("\n") == " github com"

    with patch("sys.stdin", io.StringIO("")):
        rc = cli_main([])
        assert rc == 0
        assert capsys.readouterr().out == ""


def test_extract_urllib_parse_and_split_result() -> None:
    ext = TLDExtract()
    parsed = urllib.parse.urlparse("https://user:pass@forums.news.bbc.co.uk:8443/article?x=1")
    res_parsed = ext.extract_urllib(parsed)
    assert res_parsed.subdomain == "forums.news"
    assert res_parsed.domain == "bbc"
    assert res_parsed.suffix == "co.uk"
    assert res_parsed.registered_domain == "bbc.co.uk"

    split = urllib.parse.urlsplit("https://myblog.blogspot.com/post")
    res_split = ext.extract_urllib(split, include_psl_private_domains=True)
    assert res_split.subdomain == ""
    assert res_split.domain == "myblog"
    assert res_split.suffix == "blogspot.com"
    assert res_split.is_private is True

    ip6_split = urllib.parse.urlsplit("http://[2001:db8::1]:8080/path")
    assert ext.extract_urllib(ip6_split).ipv6 == "2001:db8::1"
