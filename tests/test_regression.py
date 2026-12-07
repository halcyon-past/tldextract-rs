"""End-to-end regression tests using public API and installed CLI subprocesses."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import tldextract_rs

VENV_BIN = Path(sys.executable).parent
CLI_BIN = VENV_BIN / "tldextract-rs"


@pytest.mark.regression
def test_public_api_end_to_end_journey() -> None:
    res = tldextract_rs.extract("https://forums.news.bbc.co.uk/article/123")
    assert res.registered_domain == "bbc.co.uk"
    assert res.fqdn == "forums.news.bbc.co.uk"

    extractor = tldextract_rs.TLDExtract(
        include_psl_private_domains=True,
        extra_suffixes=("corp.internal",),
    )
    batch = extractor.extract_many(
        [
            "https://myblog.blogspot.com/post",
            "https://auth.service.corp.internal/login",
            "http://10.0.0.1:8080/health",
        ]
    )
    assert [r.registered_domain for r in batch] == [
        "myblog.blogspot.com",
        "service.corp.internal",
        "",
    ]
    assert batch[0].is_private is True
    assert batch[0].top_domain_under_registry_suffix == "blogspot.com"
    assert batch[2].ipv4 == "10.0.0.1"


@pytest.mark.regression
def test_module_cli_subprocess_json_and_stdin() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "tldextract_rs", "--json", "https://docs.python.org/3/"],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(proc.stdout.strip())
    assert payload == {
        "subdomain": "docs",
        "domain": "python",
        "suffix": "org",
        "registered_domain": "python.org",
        "is_private": False,
    }

    stdin_proc = subprocess.run(
        [sys.executable, "-m", "tldextract_rs", "--domain-only"],
        input="https://sub.example.co.uk/a\nhttps://github.com/user\n",
        check=True,
        capture_output=True,
        text=True,
    )
    assert stdin_proc.stdout.splitlines() == ["example.co.uk", "github.com"]


@pytest.mark.regression
def test_installed_cli_script_subprocess(tmp_path: Path) -> None:
    assert CLI_BIN.is_file(), f"Expected installed CLI binary at {CLI_BIN}"
    url_file = tmp_path / "urls.txt"
    url_file.write_text(
        "https://waiterrant.blogspot.com\nhttps://forums.bbc.co.uk\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [str(CLI_BIN), "-p", "--domain-only", "-f", str(url_file)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert proc.stdout.splitlines() == ["waiterrant.blogspot.com", "bbc.co.uk"]
