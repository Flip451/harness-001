# Development Environment (Rust)

## Toolchain

```bash
# 必須: Docker + docker compose
docker --version
docker compose version

# 任意（補助実行用）
rustup show
rustup component add rustfmt clippy
```

## Task Runner: cargo-make

`Makefile.toml` でタスクを管理する：

```bash
cargo make build-tools  # ツールコンテナのビルド
cargo make fmt          # rustfmt でフォーマット（compose内）
cargo make clippy       # clippy で静的解析（-D warnings）
cargo make test         # cargo nextest でテスト
cargo make ci           # compose内で fmt --check + clippy + test + deny
cargo make check-layers     # レイヤー依存関係チェック（標準CIに含む）
cargo make verify-arch-docs # ドキュメント乖離チェック（標準CIに含む）
cargo make add <files>  # ファイルをステージング（git add の代替）
cargo make commit       # ci チェック付きコミット
```

### `-local` タスクについて

`Makefile.toml` には `fmt-local`, `clippy-local`, `ci-local` などの `-local` サフィックス付きタスクがある。
これらは **コンテナ内部から呼ばれる実装詳細** であり、ホストから直接呼び出してはならない。

```
# NG: ホストから直接呼ぶ
cargo make fmt-local
cargo make ci-local

# OK: compose ラッパー経由で呼ぶ（内部で -local を呼ぶ）
cargo make fmt
cargo make ci
```

**理由**: `-local` タスクはホストの Rust ツールチェーンで実行されるため、
コンテナ内の toolchain バージョンと一致しない可能性がある。
再現性を保つため、常に compose ラッパー（非 `-local` タスク）を使うこと。

## Project Bootstrap (Version Research)

プロジェクト開始時に Gemini CLI で最新版を調査する：

```bash
gemini -p "Research latest stable versions as of today:
- Rust stable toolchain (version + release date)
- cargo-make, cargo-nextest, cargo-deny, cargo-machete
- crates used in Cargo.toml (name, current constraint, latest stable)
Return markdown table with: item | current | latest | recommendation.
Include source links." 2>/dev/null
```

調査結果を `.claude/docs/research/version-baseline-YYYY-MM-DD.md` に保存し、
`Cargo.toml` / `Dockerfile` / `conductor/tech-stack.md` に反映してから実装を開始する。

## Lint & Format

```bash
rustfmt --edition 2024 src/main.rs
cargo fmt -- --check         # CI用（修正なし確認のみ）
cargo clippy -- -D warnings
cargo clippy --tests -- -D warnings
```

### rustfmt.toml

```toml
edition = "2024"
max_width = 100
use_small_heuristics = "Max"
```

## Testing

```bash
cargo test                      # 標準テスト
cargo nextest run               # nextest（高速、並列）
cargo nextest run test_name     # 特定テスト
cargo llvm-cov --html           # カバレッジ
cargo test -- --nocapture       # 出力表示
```

## Dependency Auditing

```bash
cargo audit          # セキュリティ脆弱性
cargo deny check     # ライセンス・禁止クレート
cargo machete        # 未使用依存の検出
```

## Pre-commit Checklist

- [ ] `cargo fmt --check` passes
- [ ] `cargo clippy -- -D warnings` passes
- [ ] `cargo nextest run` passes
- [ ] `cargo deny check` passes

## Package Management

```bash
cargo add <crate>           # 依存関係追加
cargo add --dev <crate>     # dev-dependency
cargo update                # 依存関係の更新
```
