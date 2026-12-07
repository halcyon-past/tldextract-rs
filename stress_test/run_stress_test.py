"""Comprehensive real-world stress test for tldextract-rs using quarantine-py."""

from __future__ import annotations

import json
import pickle
import random
import shutil
import subprocess
import sys
import time
import urllib.parse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import psutil
import quarantine
import tldextract

import tldextract_rs

ROOT = Path(__file__).resolve().parent.parent
PSL_PATH = ROOT / "crates" / "tldextract-rs-core" / "data" / "public_suffix_list.dat"
QUARANTINE_DIR = Path(__file__).resolve().parent / ".quarantine"

_UPSTREAM_PUB = tldextract.TLDExtract(
    suffix_list_urls=(), fallback_to_snapshot=True, include_psl_private_domains=False
)
_UPSTREAM_PRIV = tldextract.TLDExtract(
    suffix_list_urls=(), fallback_to_snapshot=True, include_psl_private_domains=True
)
_RS_PUB = tldextract_rs.TLDExtract(include_psl_private_domains=False)
_RS_PRIV = tldextract_rs.TLDExtract(include_psl_private_domains=True)

_ATTRS = (
    "subdomain",
    "domain",
    "suffix",
    "is_private",
    "registry_suffix",
    "fqdn",
    "ipv4",
    "ipv6",
    "top_domain_under_public_suffix",
    "top_domain_under_registry_suffix",
    "reverse_domain_name",
)


def _process_worker(url: str) -> tuple[str, str, str]:
    res = tldextract_rs.extract(url)
    restored = pickle.loads(pickle.dumps(res))
    assert restored == res
    return (restored.subdomain, restored.domain, restored.suffix)


def _build_edge_and_psl_urls() -> list[str]:
    urls: list[str] = [
        "",
        "   ",
        ".",
        "...",
        "http://",
        "https:///path",
        "///",
        "user:pass@",
        "localhost",
        "http://localhost:8080/health",
        "http://0.0.0.0",
        "http://127.0.0.1:8080/deployed/",
        "http://255.255.255.255/x",
        "http://256.1.1.1",
        "http://01.02.03.04",
        "http://127.0.0.1.1",
        "http://[::1]",
        "http://[2001:db8::1]:8443/path",
        "http://[aBcD:ef01:2345:6789:aBcD:ef01:127.0.0.1]/path",
        "http://[::gggg]",
        "http://[not:an:ipv6]",
        "http://[2001:db8::1",
        "http://[fe80::1%eth0]/",
        "file:///etc/passwd",
        "ftp://ftp.debian.org/debian/",
        "mailto:user@example.com",
        "ws://socket.example.co.uk:9000/ws",
        "wss://sub.socket.example.co.uk/ws",
        "//cdn.example.org/app.js",
        "http://user:pass@forums.news.bbc.co.uk:8443/a/b?x=1#frag",
        "http://example.com.",
        "http://example.com...",
        "http://xn--bcher-kva.de",
        "http://XN--BCHER-KVA.DE",
        "http://bücher.de",
        "http://例え.jp",
        "http://sub\u3002example\uff0ecom\uff61",
        "http://example.com:abc/path",
        "http://example.com:99999999/path",
        "https://xn--invalid_underscore!!.com",
        "https://waiterrant.blogspot.com/2026/post",
        "https://my-bucket.s3.amazonaws.com/key",
        "https://user.github.io/repo",
        "https://app.herokuapp.com/",
        f"https://{'a.' * 200}example.co.uk/deep",
        f"https://{'a.' * 5000}example.co.uk/extreme-10k-dots",
        f"https://{'x' * 4096}.example.com/huge-label",
        f"https://sub.example.com/{'p' * 65536}",
    ]

    # Add every wildcard (*.) and exception (!) rule from the vendored PSL
    for raw in PSL_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        rule = line.split()[0]
        if rule.startswith("*."):
            base = rule[2:]
            urls.append(f"https://sub.node.{base}/path")
            urls.append(f"https://node.{base}")
        elif rule.startswith("!"):
            exc = rule[1:]
            urls.append(f"https://www.{exc}/test")
            urls.append(f"https://{exc}")

    return urls


def _build_random_corpus(n: int = 100_000) -> list[str]:
    rng = random.Random(42)
    prefixes = ["https://", "http://", "//", "", "ftp://", "ws://", "https://user:pw@"]
    subs = [
        "",
        "www.",
        "api.v2.",
        "forums.news.",
        "a.b.c.d.",
        f"edge-{rng.randint(1, 999)}.",
    ]
    tlds = [
        "com",
        "org",
        "net",
        "io",
        "ai",
        "dev",
        "co.uk",
        "org.uk",
        "ac.uk",
        "org.kg",
        "com.au",
        "co.jp",
        "com.br",
        "de",
        "fr",
        "in",
        "co.in",
        "blogspot.com",
        "s3.amazonaws.com",
        "github.io",
        "herokuapp.com",
        "compute.amazonaws.com",
    ]
    hosts = [f"site{i}.{rng.choice(tlds)}" for i in range(5000)] + [
        "xn--bcher-kva.de",
        "bücher.de",
        "192.168.1.1",
        "10.0.0.42",
        "[2001:db8::1]",
        "[fe80::1%eth0]",
        "localhost",
    ]
    tails = ["", "/", "/a/b/c?x=1&y=2", ":8080/health", "#top", ".", "/v1/items/12345"]
    return [
        f"{rng.choice(prefixes)}{rng.choice(subs)}{rng.choice(hosts)}{rng.choice(tails)}"
        for _ in range(n)
    ]


def main() -> int:
    if QUARANTINE_DIR.exists():
        shutil.rmtree(QUARANTINE_DIR)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)

    passed = 0

    @quarantine.quarantine(dir=QUARANTINE_DIR, halt_after=None, max_items=10_000, report=False)
    def check_parity(url: str, private: bool) -> None:
        up = _UPSTREAM_PRIV(url) if private else _UPSTREAM_PUB(url)
        rs = _RS_PRIV(url) if private else _RS_PUB(url)
        for attr in _ATTRS:
            up_val = getattr(up, attr)
            rs_val = getattr(rs, attr)
            if up_val != rs_val:
                raise AssertionError(
                    f"Parity mismatch for {url!r} (private={private}) .{attr}: "
                    f"upstream={up_val!r} != rs={rs_val!r}"
                )

    @quarantine.quarantine(dir=QUARANTINE_DIR, halt_after=None, max_items=10_000, report=False)
    def check_scenario(name: str, fn: object) -> None:
        assert callable(fn)
        fn()

    t0 = time.perf_counter()

    # 1. Edge cases + all 358 PSL wildcard/exception rules (public & private)
    edge_urls = _build_edge_and_psl_urls()
    for url in edge_urls:
        for priv in (False, True):
            res = check_parity(url, priv)
            if not quarantine.is_quarantined(res):
                passed += 1

    # 2. 100,000 diverse URLs differential parity
    corpus = _build_random_corpus(100_000)
    for url in corpus:
        res = check_parity(url, False)
        if not quarantine.is_quarantined(res):
            passed += 1

    # 3. Negative & API scenarios
    def scenario_negative_validation() -> None:
        for kwargs in (
            {"suffix_list_urls": (), "cache_dir": None, "fallback_to_snapshot": False},
            {"suffix_list_urls": ("  ", ""), "cache_dir": "", "fallback_to_snapshot": False},
        ):
            try:
                tldextract_rs.TLDExtract(**kwargs)  # type: ignore[arg-type]
            except ValueError:
                pass
            else:
                raise AssertionError(f"Expected ValueError for {kwargs}")

        for bad_call in (
            lambda: tldextract_rs.extract(None),  # type: ignore[arg-type]
            lambda: tldextract_rs.extract(123),  # type: ignore[arg-type]
            lambda: tldextract_rs.extract_many("https://example.com"),
            lambda: tldextract_rs.extract_domains_many(b"https://example.com"),  # type: ignore[arg-type]
            lambda: tldextract_rs.TLDExtract(extra_suffixes="uk"),
        ):
            try:
                bad_call()
            except TypeError:
                pass
            else:
                raise AssertionError("Expected TypeError")

        try:
            _RS_PUB.extract_urllib("https://example.com")  # type: ignore[arg-type]
        except AttributeError:
            pass
        else:
            raise AssertionError("Expected AttributeError")

    def scenario_extra_and_urllib_and_pickle() -> None:
        ext = tldextract_rs.TLDExtract(extra_suffixes={"*.example.com", "a.b.example.com"})
        r1 = ext("https://x.a.b.example.com")
        assert (r1.subdomain, r1.domain, r1.suffix) == ("", "x", "a.b.example.com")
        r2 = ext("https://x.c.b.example.com")
        assert (r2.subdomain, r2.domain, r2.suffix) == ("x", "c", "b.example.com")

        parsed = urllib.parse.urlparse("https://user:pw@forums.news.bbc.co.uk:8443/x")
        ru = _RS_PUB.extract_urllib(parsed)
        assert ru.registered_domain == "bbc.co.uk"

        restored = pickle.loads(pickle.dumps(ru))
        assert restored == ru

        # IPv6 zone ID parity
        ip6_z = tldextract_rs.extract("http://[fe80::1%eth0]:8080/p")
        assert ip6_z.ipv6 == "fe80::1%eth0"

    def scenario_multithread_gil_free() -> None:
        batch = corpus[:25_000]

        def work(_: int) -> int:
            res_many = tldextract_rs.extract_many(batch)
            dom_many = tldextract_rs.extract_domains_many(batch)
            assert len(res_many) == len(batch) == len(dom_many)
            assert res_many[0].registered_domain == dom_many[0]
            return len(res_many)

        with ThreadPoolExecutor(max_workers=8) as pool:
            counts = list(pool.map(work, range(8)))
        assert sum(counts) == 200_000

    def scenario_multiprocess_pickle() -> None:
        sample = edge_urls[:40]
        with ProcessPoolExecutor(max_workers=2) as pool:
            out = list(pool.map(_process_worker, sample))
        assert len(out) == len(sample)

    def scenario_1m_and_5m_comparison() -> None:
        million = (corpus * 10)[:1_000_000]

        # 1M comparison
        t0 = time.perf_counter()
        up_1m = [_UPSTREAM_PUB(u).top_domain_under_public_suffix for u in million]
        dt_up_1m = time.perf_counter() - t0

        t0 = time.perf_counter()
        rs_loop_1m = [_RS_PUB(u).top_domain_under_public_suffix for u in million]
        dt_rs_loop_1m = time.perf_counter() - t0
        assert up_1m == rs_loop_1m

        t0 = time.perf_counter()
        rs_many_1m = tldextract_rs.extract_many(million)
        dt_rs_many_1m = time.perf_counter() - t0

        t0 = time.perf_counter()
        rs_dom_1m = tldextract_rs.extract_domains_many(million)
        dt_rs_dom_1m = time.perf_counter() - t0
        assert len(rs_many_1m) == 1_000_000 == len(rs_dom_1m)
        assert rs_dom_1m == up_1m

        # 5M comparison (both packages!)
        five_million = million * 5

        t0 = time.perf_counter()
        up_5m = [_UPSTREAM_PUB(u).top_domain_under_public_suffix for u in five_million]
        dt_up_5m = time.perf_counter() - t0

        t0 = time.perf_counter()
        rs_loop_5m = [_RS_PUB(u).top_domain_under_public_suffix for u in five_million]
        dt_rs_loop_5m = time.perf_counter() - t0

        t0 = time.perf_counter()
        rs_many_5m = tldextract_rs.extract_many(five_million)
        dt_rs_many_5m = time.perf_counter() - t0

        t0 = time.perf_counter()
        rs_dom_5m = tldextract_rs.extract_domains_many(five_million)
        dt_rs_dom_5m = time.perf_counter() - t0
        assert len(rs_many_5m) == 5_000_000 == len(rs_dom_5m) == len(rs_loop_5m)
        assert rs_dom_5m == up_5m

        rss_mb = psutil.Process().memory_info().rss / (1024 * 1024)
        print("\n=== Apples-to-Apples Comparison: 1,000,000 URLs ===")
        print(
            f"  tldextract     loop (1M) : {dt_up_1m:6.3f}s ({1_000_000 / dt_up_1m:10,.0f} URLs/s)"
        )
        print(
            f"  tldextract_rs  loop (1M) : {dt_rs_loop_1m:6.3f}s "
            f"({1_000_000 / dt_rs_loop_1m:10,.0f} URLs/s) [{dt_up_1m / dt_rs_loop_1m:5.2f}x]"
        )
        print(
            f"  tldextract_rs  many (1M) : {dt_rs_many_1m:6.3f}s "
            f"({1_000_000 / dt_rs_many_1m:10,.0f} URLs/s) [{dt_up_1m / dt_rs_many_1m:5.2f}x]"
        )
        print(
            f"  tldextract_rs  dom  (1M) : {dt_rs_dom_1m:6.3f}s "
            f"({1_000_000 / dt_rs_dom_1m:10,.0f} URLs/s) [{dt_up_1m / dt_rs_dom_1m:5.2f}x]"
        )

        print("\n=== Apples-to-Apples Comparison: 5,000,000 URLs ===")
        print(
            f"  tldextract     loop (5M) : {dt_up_5m:6.3f}s ({5_000_000 / dt_up_5m:10,.0f} URLs/s)"
        )
        print(
            f"  tldextract_rs  loop (5M) : {dt_rs_loop_5m:6.3f}s "
            f"({5_000_000 / dt_rs_loop_5m:10,.0f} URLs/s) [{dt_up_5m / dt_rs_loop_5m:5.2f}x]"
        )
        print(
            f"  tldextract_rs  many (5M) : {dt_rs_many_5m:6.3f}s "
            f"({5_000_000 / dt_rs_many_5m:10,.0f} URLs/s) [{dt_up_5m / dt_rs_many_5m:5.2f}x]"
        )
        print(
            f"  tldextract_rs  dom  (5M) : {dt_rs_dom_5m:6.3f}s "
            f"({5_000_000 / dt_rs_dom_5m:10,.0f} URLs/s) [{dt_up_5m / dt_rs_dom_5m:5.2f}x] "
            f"| Peak RSS={rss_mb:.1f} MB"
        )

    def scenario_8thread_crawler_comparison() -> None:
        chunk = corpus[:25_000]

        def run_up(_: int) -> int:
            return len([_UPSTREAM_PUB(u).top_domain_under_public_suffix for u in chunk])

        def run_rs(_: int) -> int:
            return len(tldextract_rs.extract_domains_many(chunk))

        t_up = time.perf_counter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sum(pool.map(run_up, range(8))) == 200_000
        dt_up_mt = time.perf_counter() - t_up

        t_rs = time.perf_counter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sum(pool.map(run_rs, range(8))) == 200_000
        dt_rs_mt = time.perf_counter() - t_rs

        print(
            f"  8-Thread Crawler (200k): tldextract={dt_up_mt:.3f}s vs "
            f"tldextract_rs={dt_rs_mt:.3f}s ({dt_up_mt / dt_rs_mt:.2f}x faster)"
        )

    def scenario_cli_stress() -> None:
        cli_input = "\n".join(corpus[:10_000]) + "\n"
        proc_json = subprocess.run(
            [sys.executable, "-m", "tldextract_rs", "--json", "--no-update-check"],
            input=cli_input,
            check=True,
            capture_output=True,
            text=True,
        )
        lines = proc_json.stdout.splitlines()
        assert len(lines) == 10_000
        first = json.loads(lines[0])
        assert "registered_domain" in first

        bad_proc = subprocess.run(
            [sys.executable, "-m", "tldextract_rs", "-f", str(QUARANTINE_DIR / "missing.txt")],
            check=False,
            capture_output=True,
            text=True,
        )
        assert bad_proc.returncode != 0

    for name, fn in (
        ("negative_validation", scenario_negative_validation),
        ("extra_urllib_pickle", scenario_extra_and_urllib_and_pickle),
        ("multithread_8x25k", scenario_multithread_gil_free),
        ("multiprocess_pickle", scenario_multiprocess_pickle),
        ("1m_and_5m_comparison", scenario_1m_and_5m_comparison),
        ("8thread_crawler_cmp", scenario_8thread_crawler_comparison),
        ("cli_10k_stress", scenario_cli_stress),
    ):
        res = check_scenario(name, fn)
        if not quarantine.is_quarantined(res):
            passed += 1

    elapsed = time.perf_counter() - t0
    failed_records = quarantine.records(dir=QUARANTINE_DIR)
    print("=" * 72)
    print(f"Stress Test Summary (elapsed={elapsed:.2f}s)")
    print(f"  Passed checks : {passed}")
    print(f"  Quarantined   : {len(failed_records)}")
    if failed_records:
        print(quarantine.summary(dir=QUARANTINE_DIR))
        return 1
    print("  Result        : ALL STRESS TESTS PASSED (0 quarantined)")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
