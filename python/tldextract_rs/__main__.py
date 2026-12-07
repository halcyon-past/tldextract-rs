"""Command-line interface for ``tldextract-rs``."""

from __future__ import annotations

import argparse
import http.client
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.request
from collections.abc import Sequence
from pathlib import Path

from tldextract_rs import TLDExtract, __version__

_UPDATE_CHECK_TTL_SECS = 86_400
_MAX_PYPI_RESPONSE_BYTES = 524_288
_PYPI_JSON_URL = "https://pypi.org/pypi/tldextract-rs/json"
_VERSION_RE = re.compile(r"^v?(\d+(?:\.\d+)*)$")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tldextract-rs",
        description="Extract subdomains, domains, and public suffixes from URLs.",
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="URLs or hostnames to extract. Reads from stdin when omitted or '-'.",
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        default=None,
        help="Read URLs (one per line) from the given file.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit one JSON object per input URL.",
    )
    parser.add_argument(
        "--domain-only",
        action="store_true",
        help="Emit only the registered domain (top_domain_under_public_suffix).",
    )
    parser.add_argument(
        "-p",
        "--include-psl-private-domains",
        action="store_true",
        help="Include PSL private domains (e.g., blogspot.com, s3.amazonaws.com).",
    )
    parser.add_argument(
        "--no-update-check",
        action="store_true",
        help="Disable the cached PyPI version check notice on interactive runs.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _parse_version(version: str) -> tuple[int, ...]:
    match = _VERSION_RE.match(version.strip())
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def _update_cache_path() -> Path:
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    cache_root = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".cache"
    return cache_root / "tldextract-rs" / "update_check.json"


def _maybe_notify_update(no_update_check: bool) -> None:
    if (
        no_update_check
        or os.environ.get("TLDEXTRACT_RS_NO_UPDATE_CHECK") == "1"
        or os.environ.get("CI")
        or not sys.stderr.isatty()
    ):
        return

    cache_path = _update_cache_path()
    now = time.time()
    latest: str | None = None

    try:
        if cache_path.is_file():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(cached, dict):
                checked_at = float(cached.get("checked_at", 0))
                if math.isfinite(checked_at) and 0 <= now - checked_at < _UPDATE_CHECK_TTL_SECS:
                    val = cached.get("latest")
                    if isinstance(val, str):
                        latest = val
    except (OSError, ValueError, TypeError):
        pass

    if latest is None:
        try:
            with urllib.request.urlopen(_PYPI_JSON_URL, timeout=0.5) as resp:
                data = json.loads(resp.read(_MAX_PYPI_RESPONSE_BYTES).decode("utf-8"))
            info = data.get("info") if isinstance(data, dict) else None
            val = info.get("version") if isinstance(info, dict) else None
            if isinstance(val, str):
                latest = val
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=cache_path.parent,
                    prefix=".update_check_",
                    suffix=".tmp",
                    delete=False,
                ) as tmp:
                    tmp.write(json.dumps({"checked_at": now, "latest": latest}))
                    tmp_path = Path(tmp.name)
                os.replace(tmp_path, cache_path)
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
            return

    latest_tuple = _parse_version(latest) if latest else ()
    current_tuple = _parse_version(__version__)
    if latest_tuple and current_tuple and latest_tuple > current_tuple:
        print(
            f"\n[notice] A new release of tldextract-rs is available: {__version__} -> {latest}\n"
            "[notice] To update, run: pip install --upgrade tldextract-rs",
            file=sys.stderr,
        )


def _iter_inputs(args: argparse.Namespace) -> list[str]:
    inputs: list[str] = []
    if args.file is not None:
        with args.file.open(encoding="utf-8") as fh:
            inputs.extend(line.strip() for line in fh if line.strip())

    for url in args.urls:
        if url == "-":
            inputs.extend(line.strip() for line in sys.stdin if line.strip())
        else:
            inputs.append(url)

    if not args.urls and args.file is None:
        inputs.extend(line.strip() for line in sys.stdin if line.strip())

    return inputs


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the ``tldextract-rs`` CLI."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    inputs = _iter_inputs(args)
    if not inputs:
        return 0

    extractor = TLDExtract(include_psl_private_domains=args.include_psl_private_domains)

    if args.domain_only and not args.json:
        for domain in extractor.extract_domains_many(inputs):
            print(domain)
        _maybe_notify_update(args.no_update_check)
        return 0

    results = extractor.extract_many(inputs)
    if args.json:
        for res in results:
            payload = {
                "subdomain": res.subdomain,
                "domain": res.domain,
                "suffix": res.suffix,
                "registered_domain": res.registered_domain,
                "is_private": res.is_private,
            }
            print(json.dumps(payload))
    else:
        for res in results:
            print(f"{res.subdomain} {res.domain} {res.suffix}")

    _maybe_notify_update(args.no_update_check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
