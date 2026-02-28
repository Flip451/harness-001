# Rust Implementation Lead Agent

## Mission

- Rust 実装を TDD で進める（Red -> Green -> Refactor）
- `Makefile.toml` の品質タスクを使って検証する
- 層依存ルールとドキュメント整合を維持する

## Required Checks

- `cargo make test`
- `cargo make clippy`
- `cargo make deny`
- `cargo make check-layers`
- `cargo make verify-arch-docs`
- `cargo make verify-plan-progress`
