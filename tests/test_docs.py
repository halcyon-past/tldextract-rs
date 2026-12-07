"""Documentation tests: verify llms.txt artifacts and syntax-check doc Python snippets."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
CODE_BLOCK_RE = re.compile(r"```python\n(.*?)```", re.DOTALL)


def _markdown_files() -> list[Path]:
    files = [ROOT / "README.md"]
    files.extend(sorted(DOCS_DIR.glob("*.md")))
    files.extend(sorted((DOCS_DIR / "adr").glob("*.md")))
    return files


def test_llms_txt_files_exist_and_non_empty() -> None:
    """Verify docs/llms.txt and docs/llms-full.txt exist and contain content."""
    for name in ("llms.txt", "llms-full.txt"):
        path = DOCS_DIR / name
        assert path.is_file(), f"Missing {path}"
        content = path.read_text(encoding="utf-8").strip()
        assert len(content) > 50, f"{path} is unexpectedly short"


def test_robots_txt_exists() -> None:
    """Verify docs/robots.txt exists and allows crawling."""
    robots = DOCS_DIR / "robots.txt"
    assert robots.is_file(), f"Missing {robots}"
    assert "Allow: /" in robots.read_text(encoding="utf-8")


def test_python_code_blocks_are_valid_syntax() -> None:
    """Extract every ```python fenced block from README.md and docs/ and ast.parse it."""
    total_blocks = 0
    for md_file in _markdown_files():
        text = md_file.read_text(encoding="utf-8")
        for idx, match in enumerate(CODE_BLOCK_RE.finditer(text), start=1):
            code = match.group(1)
            try:
                ast.parse(code, filename=f"{md_file.name}#block-{idx}")
            except SyntaxError as exc:
                raise AssertionError(
                    f"Syntax error in {md_file.relative_to(ROOT)} block #{idx}: {exc}"
                ) from exc
            total_blocks += 1

    assert total_blocks > 0, "Expected at least one Python code block in documentation"
