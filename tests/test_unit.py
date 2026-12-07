"""Unit tests for tldextract_rs public API, properties, options, and CLI."""

from __future__ import annotations

import io
import json
import sys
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

    ip6_zone = extract("http://[fe80::1%eth0]:8080/path")
    assert ip6_zone.ipv6 == "fe80::1%eth0"
    assert extract("http://[fe80::1%]/path").ipv6 == ""


def test_tldextract_configuration_and_validation() -> None:
    with pytest.raises(ValueError, match="Public Suffix List"):
        TLDExtract(suffix_list_urls=(), cache_dir=None, fallback_to_snapshot=False)

    # Valid configurations
    ext_cache = TLDExtract(cache_dir="/tmp/cache", fallback_to_snapshot=False)
    assert ext_cache("https://example.com").registered_domain == "example.com"

    with pytest.warns(UserWarning, match="offline-by-default"):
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


def test_local_file_suffix_list_urls_and_fallbacks(tmp_path: Path) -> None:
    custom_psl = tmp_path / "custom_psl.dat"
    custom_psl.write_text(
        "// ===BEGIN ICANN DOMAINS===\n"
        "corp\n"
        "*.region.corp\n"
        "!root.region.corp\n"
        "// ===END ICANN DOMAINS===\n"
        "// ===BEGIN PRIVATE DOMAINS===\n"
        "app.corp\n"
        "// ===END PRIVATE DOMAINS===\n",
        encoding="utf-8",
    )

    ext_custom = TLDExtract(
        suffix_list_urls=[custom_psl.as_uri()],
        include_psl_private_domains=True,
        fallback_to_snapshot=False,
    )
    # Matches custom rules
    assert ext_custom("https://api.svc.corp").registered_domain == "svc.corp"
    assert ext_custom("https://sub.west.region.corp").suffix == "west.region.corp"
    assert ext_custom("https://sub.root.region.corp").suffix == "region.corp"
    priv = ext_custom("https://tenant.app.corp")
    assert priv.is_private is True
    assert priv.registered_domain == "tenant.app.corp"
    assert priv.top_domain_under_registry_suffix == "app.corp"
    # Does NOT match .com because only custom_psl.dat was loaded
    assert ext_custom("https://example.com").suffix == ""
    assert "corp" in ext_custom.tlds

    missing_uri = (tmp_path / "missing_psl.dat").as_uri()
    with pytest.raises(ValueError, match="failed to load Public Suffix List"):
        TLDExtract(suffix_list_urls=[missing_uri], fallback_to_snapshot=False)

    with pytest.warns(UserWarning, match="falling back to bundled static snapshot"):
        ext_fb = TLDExtract(suffix_list_urls=[missing_uri], fallback_to_snapshot=True)
    assert ext_fb("https://example.com").suffix == "com"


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


def test_iterables_and_pickle_parity() -> None:
    import pickle

    ext_set = TLDExtract(extra_suffixes={"corp"})
    assert ext_set("https://a.b.corp").suffix == "corp"

    ext_gen = TLDExtract(extra_suffixes=(s for s in ["internal"]))
    assert ext_gen("https://api.svc.internal").registered_domain == "svc.internal"

    ext_wc = TLDExtract(extra_suffixes=["*.example.com", "a.b.example.com"])
    res_wc = ext_wc("https://x.a.b.example.com")
    assert (res_wc.subdomain, res_wc.domain, res_wc.suffix) == ("", "x", "a.b.example.com")
    res_wc_fb = ext_wc("https://x.c.b.example.com")
    assert (res_wc_fb.subdomain, res_wc_fb.domain, res_wc_fb.suffix) == ("x", "c", "b.example.com")

    batch_gen = extract_many(u for u in ["https://example.com", "https://bbc.co.uk"])
    assert [r.registered_domain for r in batch_gen] == ["example.com", "bbc.co.uk"]
    assert extract_domains_many(u for u in ["https://example.com", "https://bbc.co.uk"]) == [
        "example.com",
        "bbc.co.uk",
    ]

    orig = extract("https://forums.news.bbc.co.uk")
    restored = pickle.loads(pickle.dumps(orig))
    assert restored == orig
    assert repr(restored) == repr(orig)


def test_cli_update_notice_when_tty_and_cached(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("TLDEXTRACT_RS_NO_UPDATE_CHECK", raising=False)
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)

    fake_body = json.dumps({"info": {"version": "99.0.0"}}).encode("utf-8")

    class _FakeResp:
        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self, _n: int = -1) -> bytes:
            return fake_body

    with patch("urllib.request.urlopen", return_value=_FakeResp()):
        rc = cli_main(["--domain-only", "https://example.com"])
        assert rc == 0

    captured = capsys.readouterr()
    assert captured.out.strip() == "example.com"
    assert "99.0.0" in captured.err
    assert "pip install --upgrade tldextract-rs" in captured.err

    # Second run uses 24h cache without hitting network; --no-update-check suppresses notice
    with patch("urllib.request.urlopen", side_effect=AssertionError("should use cache")):
        rc = cli_main(["--domain-only", "https://example.com"])
        assert rc == 0
        assert "99.0.0" in capsys.readouterr().err

        rc = cli_main(["--no-update-check", "--domain-only", "https://example.com"])
        assert rc == 0
        assert capsys.readouterr().err == ""

    # Pre-release versions (e.g. 99.0.0a1) and HTTPException must not trigger notice or crash
    import http.client

    (tmp_path / "tldextract-rs" / "update_check.json").write_text(
        json.dumps({"checked_at": 1e18, "latest": "99.0.0a1"}),
        encoding="utf-8",
    )
    with patch("urllib.request.urlopen", side_effect=http.client.RemoteDisconnected("closed")):
        rc = cli_main(["--domain-only", "https://example.com"])
        assert rc == 0
        assert capsys.readouterr().err == ""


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


def test_negative_validation_and_type_errors() -> None:
    # All PSL sources disabled (including whitespace-only URLs and empty cache_dir)
    with pytest.raises(ValueError, match="Public Suffix List"):
        TLDExtract(suffix_list_urls=("   ", ""), cache_dir="", fallback_to_snapshot=False)

    # Non-string inputs must raise TypeError
    with pytest.raises(TypeError):
        extract(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        extract(123)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        extract_many(["https://example.com", 42])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        extract_many("https://example.com")
    with pytest.raises(TypeError):
        extract_domains_many([None])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        extract_domains_many(b"https://example.com")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        TLDExtract(extra_suffixes="uk")

    # extract_urllib with object lacking .netloc
    ext = TLDExtract()
    with pytest.raises(AttributeError):
        ext.extract_urllib("https://example.com")  # type: ignore[arg-type]

    # ExtractResult comparisons against unrelated types
    res = extract("https://example.com")
    assert (res == "example.com") is False
    with pytest.raises(TypeError):
        _ = res < "example.com"  # type: ignore[operator]


def test_negative_malformed_urls_invalid_ips_and_unknown_suffixes() -> None:
    # Empty, whitespace, and dot-only inputs
    for empty_input in ("", "   ", ".", "...", "http://", "https:///path"):
        res = extract(empty_input)
        assert res.suffix == ""
        assert res.registered_domain == ""
        assert res.fqdn == ""
        assert res.ipv4 == ""
        assert res.ipv6 == ""

    # Invalid IPv4 addresses (out of range, leading zeros, 5 octets)
    for bad_ip4 in ("http://256.1.1.1", "http://01.02.03.04", "http://127.0.0.1.1"):
        res = extract(bad_ip4)
        assert res.ipv4 == ""
        assert res.registered_domain == ""
        assert res.fqdn == ""

    # Invalid or unclosed IPv6 literals
    for bad_ip6 in ("http://[::gggg]", "http://[not:an:ipv6]", "http://[2001:db8::1"):
        res = extract(bad_ip6)
        assert res.ipv6 == ""
        assert res.registered_domain == ""
        assert res.fqdn == ""

    # Unknown TLD / localhost / malformed punycode
    local = extract("http://localhost:8080/health")
    assert local.domain == "localhost"
    assert local.suffix == ""
    assert local.registered_domain == ""
    assert local.fqdn == ""

    bad_puny = extract("https://xn--invalid_underscore!!.com")
    assert bad_puny.suffix == "com"
    assert bad_puny.domain == "xn--invalid_underscore!!"

    # Empty batch inputs
    assert extract_many([]) == []
    assert extract_domains_many([]) == []


def test_cli_negative_cases(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.txt"
    with pytest.raises(FileNotFoundError):
        cli_main(["-f", str(missing)])

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--unknown-flag"])
    assert exc_info.value.code != 0
