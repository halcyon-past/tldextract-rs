## Summary

<!-- Describe what this PR changes and why. -->

## Related Issue

<!-- Closes #... -->

## Checklist

- [ ] Upholds all 5 Core Invariants in `AGENTS.md` (zero Python runtime deps, `#![forbid(unsafe_code)]`, zero `.unwrap()`/`.expect()`, GIL-released batching, offline static PSL default).
- [ ] `make check` passes locally (`cargo fmt --check`, `cargo clippy`, `cargo test`, `ruff`, `mypy`, `pytest --cov`).
- [ ] `mkdocs build --strict` passes with zero warnings.
- [ ] Branch name matches `^(feature/(dev|uat|main)/.+|hotfix/.+|dev|uat|main)$`.
