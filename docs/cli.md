---
title: CLI Reference — tldextract-rs
description: Command-line usage for tldextract-rs supporting positional URLs, file input, stdin streaming, JSON output, and --domain-only mode.
---

# CLI Reference

`tldextract-rs` ships with a built-in command-line interface installed as `tldextract-rs` (or runnable via `python -m tldextract_rs`).

---

## Usage

```bash
tldextract-rs [OPTIONS] [URL ...]
```

### Options

| Flag | Description |
| :--- | :--- |
| `--json` | Emit one JSON object per input URL instead of space-separated fields. |
| `--domain-only` | Emit only `registered_domain` (`top_domain_under_public_suffix`). |
| `-f`, `--file` | Read URLs (one per line) from the given file. |
| `-p`, `--include-psl-private-domains` | Include PSL private domains (e.g., `blogspot.com`, `s3.amazonaws.com`). |
| `--no-update-check` | Disable the 24-hour cached PyPI version notice on interactive runs (or set `TLDEXTRACT_RS_NO_UPDATE_CHECK=1`). |
| `--version` | Show version and exit. |
| `-h`, `--help` | Show help message and exit. |

---

## Examples

### Single or Multiple URLs

```bash
tldextract-rs https://forums.news.bbc.co.uk
# Output: forums.news bbc co.uk

tldextract-rs --json https://forums.news.bbc.co.uk
# Output: {"subdomain": "forums.news", "domain": "bbc", "suffix": "co.uk", "registered_domain": "bbc.co.uk", "is_private": false}
```

### Streaming from `stdin`

When no positional URLs are provided, `tldextract-rs` reads URLs line-by-line from `stdin`:

```bash
printf "https://github.com/halcyon-past/tldextract-rs\nhttps://docs.python.org\n" | tldextract-rs --json
```
