"""Subprocess-isolated benchmarks comparing ``tldextract_rs`` against ``tldextract``."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from typing import Any

SAMPLE_URLS: list[str] = [
    "https://forums.news.bbc.co.uk/article/12345",
    "https://docs.python.org/3/library/urllib.parse.html",
    "https://sub.domain.example.com/path/to/resource?foo=bar",
    "https://api.github.com/repos/halcyon-past/tldextract-rs",
    "http://192.168.1.1:8080/admin/login",
    "https://my-bucket.s3.amazonaws.com/archive.tar.gz",
    "https://www.amazon.co.jp/dp/B000000000",
    "https://münchen.de/rathaus",
    "https://localhost:3000/health",
    "https://blog.example.org/2026/12/hello-world",
]


def _make_urls(count: int) -> list[str]:
    repeats = (count // len(SAMPLE_URLS)) + 1
    return (SAMPLE_URLS * repeats)[:count]


def measure_cold_start(module_name: str, runs: int = 5) -> dict[str, float]:
    """Measure cold-start import + first extract time and peak RSS in fresh subprocesses."""
    script = (
        "import json, resource, time\n"
        "t0 = time.perf_counter()\n"
        f"import {module_name} as mod\n"
        "res = mod.extract('https://forums.news.bbc.co.uk/article/123')\n"
        "elapsed_ms = (time.perf_counter() - t0) * 1000.0\n"
        "try:\n"
        "    import psutil\n"
        "    rss_mb = psutil.Process().memory_info().rss / (1024 * 1024)\n"
        "except ImportError:\n"
        "    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss\n"
        "    import sys\n"
        "    rss_mb = raw / (1024 * 1024) if sys.platform == 'darwin' else raw / 1024.0\n"
        "print(json.dumps({'elapsed_ms': elapsed_ms, 'rss_mb': rss_mb, 'domain': res.domain}))\n"
    )
    times: list[float] = []
    rss_values: list[float] = []
    for _ in range(runs):
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout.strip())
        times.append(float(payload["elapsed_ms"]))
        rss_values.append(float(payload["rss_mb"]))

    times.sort()
    rss_values.sort()
    mid = len(times) // 2
    return {
        "median_ms": times[mid],
        "median_rss_mb": rss_values[mid],
    }


def _bench_loop(extract_fn: Any, urls: list[str]) -> float:
    t0 = time.perf_counter()
    for url in urls:
        extract_fn(url)
    return time.perf_counter() - t0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the benchmark suite."""
    parser = argparse.ArgumentParser(
        description="Subprocess-isolated benchmark comparing tldextract_rs against tldextract."
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Number of subprocess runs for cold-start & RSS measurement (default: 5).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1_000_000,
        help="Number of URLs for large loop & batch benchmarks (default: 1000000).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run all benchmark suites and print a formatted comparison report."""
    args = parse_args(argv)

    import tldextract

    import tldextract_rs

    print("=" * 72)
    print("tldextract-rs vs tldextract Benchmark Suite")
    print("=" * 72)

    # 1. Cold-start & Peak RSS (subprocess-isolated)
    py_cold = measure_cold_start("tldextract", runs=args.runs)
    rs_cold = measure_cold_start("tldextract_rs", runs=args.runs)
    cold_speedup = py_cold["median_ms"] / max(rs_cold["median_ms"], 1e-9)
    rss_ratio = py_cold["median_rss_mb"] / max(rs_cold["median_rss_mb"], 1e-9)

    print(f"\n[1] Cold-Start & Peak RSS (subprocess-isolated median of {args.runs} runs)")
    print(
        f"  tldextract     : {py_cold['median_ms']:8.2f} ms | {py_cold['median_rss_mb']:6.2f} MB RSS"
    )
    print(
        f"  tldextract_rs  : {rs_cold['median_ms']:8.2f} ms | {rs_cold['median_rss_mb']:6.2f} MB RSS"
    )
    print(f"  Speedup / Mem  : {cold_speedup:8.2f}x faster | {rss_ratio:5.2f}x smaller RSS")

    # 2. Single-URL loop: 100k & args.count URLs
    small_count = min(100_000, args.count)
    loop_targets = [(small_count, f"{small_count:,}")]
    if args.count > small_count:
        loop_targets.append((args.count, f"{args.count:,}"))

    for count, label in loop_targets:
        urls = _make_urls(count)
        py_extractor = tldextract.TLDExtract(suffix_list_urls=())
        rs_extractor = tldextract_rs.TLDExtract()

        # Warmup
        py_extractor(urls[0])
        rs_extractor(urls[0])

        py_sec = _bench_loop(py_extractor, urls)
        rs_sec = _bench_loop(rs_extractor, urls)
        speedup = py_sec / max(rs_sec, 1e-9)

        print(f"\n[2] Single-URL Loop ({label} URLs)")
        print(f"  tldextract     : {py_sec:8.3f} s ({count / py_sec:,.0f} URLs/s)")
        print(f"  tldextract_rs  : {rs_sec:8.3f} s ({count / rs_sec:,.0f} URLs/s)")
        print(f"  Speedup        : {speedup:8.2f}x faster")

    # 3 & 4. Batch extract_many & extract_domains_many on args.count URLs
    urls_batch = _make_urls(args.count)

    t0 = time.perf_counter()
    results = tldextract_rs.extract_many(urls_batch)
    many_sec = time.perf_counter() - t0
    assert len(results) == args.count

    t0 = time.perf_counter()
    domains = tldextract_rs.extract_domains_many(urls_batch)
    domains_sec = time.perf_counter() - t0
    assert len(domains) == args.count

    print(f"\n[3] Batch extract_many ({args.count:,} URLs, GIL-released + rayon)")
    print(f"  tldextract_rs  : {many_sec:8.3f} s ({args.count / many_sec:,.0f} URLs/s)")

    print(
        f"\n[4] Zero-Object Fast Path extract_domains_many ({args.count:,} URLs, GIL-released + rayon)"
    )
    print(f"  tldextract_rs  : {domains_sec:8.3f} s ({args.count / domains_sec:,.0f} URLs/s)")

    # 5. Optional comparison against tld & publicsuffix2 if installed
    try:
        import urllib.parse

        import publicsuffix2
        import tld

        psl = publicsuffix2.PublicSuffixList()
        tld.get_tld(urls_batch[0], as_object=True, fail_silently=True)
        psl.get_sld(urllib.parse.urlsplit(urls_batch[0]).hostname or "")

        t_tld = _bench_loop(
            lambda u: tld.get_tld(u, as_object=True, fail_silently=True),
            urls_batch,
        )
        t_ps2 = _bench_loop(
            lambda u: psl.get_sld(urllib.parse.urlsplit(u).hostname or ""),
            urls_batch,
        )
        print(f"\n[5] Other Python Libraries ({args.count:,} URLs)")
        print(
            f"  tld (loop)          : {t_tld:8.3f} s ({args.count / t_tld:,.0f} URLs/s) "
            f"[extract_domains_many is {t_tld / domains_sec:.2f}x faster]"
        )
        print(
            f"  publicsuffix2 (loop): {t_ps2:8.3f} s ({args.count / t_ps2:,.0f} URLs/s) "
            f"[extract_domains_many is {t_ps2 / domains_sec:.2f}x faster]"
        )
    except ImportError:
        pass
    print("=" * 72)


if __name__ == "__main__":
    main()
