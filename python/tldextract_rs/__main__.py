"""Command-line interface for ``tldextract-rs``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from tldextract_rs import TLDExtract, __version__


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
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _iter_inputs(args: argparse.Namespace) -> list[str]:
    inputs: list[str] = []
    if args.file is not None:
        text = args.file.read_text(encoding="utf-8")
        inputs.extend(line.strip() for line in text.splitlines() if line.strip())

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

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
