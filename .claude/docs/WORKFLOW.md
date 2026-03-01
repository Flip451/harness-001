# Development Workflow

このプロジェクトの開発ワークフローの詳細説明。

- `track`: `spec.md` / `plan.md` / 進捗を管理する文脈管理レイヤー
- `takt`: 実装やレビューを進める実行ワークフロー

## 仕様駆動開発サイクル

```
1. 仕様作成 (track workflow)
   └── /track:setup                         # 初回のみ（初期状態を整え、主要ドキュメントを読み込む）
   └── /track:new <feature-name>            # track/items/<id>/spec.md を作成・記述

2. 計画フェーズ (Claude Code Orchestra)
   └── /track:plan <feature>                # 正規コマンド
       ├── Phase 1: Gemini でバージョン基準調査（Rust/toolchain/主要crate）
       ├── Phase 1.5: Gemini でコードベース分析 + spec.md 読み込み
       ├── Phase 2: track/tech-stack.md の `TODO:` をユーザー対話で解消
       ├── Phase 2.5: Agent Teams（Researcher ↔ Architect）
       └── Phase 3: 計画作成 → ユーザー承認 → plan.md 更新

アーキテクチャ変更が主題の場合:
   └── /architecture-customizer             # crate map・依存方向・検証ルールをまとめて更新

`/track:new` は spec の器を作る段階、
`/track:plan` はその spec を前提に調査・設計・plan 作成を行う段階。

Version Baseline（Phase 1）で必ず行うこと:
- `.claude/docs/research/version-baseline-YYYY-MM-DD.md` を作成
- `Cargo.toml` の `rust-version` を見直す
- `Dockerfile` の `RUST_VERSION` / ツールバージョンを見直す
- `track/tech-stack.md` のMSRVと変更履歴に反映

3. 実装フェーズ（選択肢）
   ├── /track:full-cycle <task>              # 自動フルサイクル（Claude Code 経由）
   ├── cargo make takt-full-cycle "<task>"   # 自動フルサイクル（Terminal 直接）
   ├── cargo make takt-spec-to-impl "<task>" # 仕様→実装のみ
   ├── /track:implement       # Agent Teams による並列実装
   └── 手動実装（TDDサイクル）

補足:
- DB / セキュリティ / インフラ規約のような長文外部ガイドが必要な場合は
  `docs/external-guides.json` と `docs/EXTERNAL_GUIDES.md` を先に確認し、
  必要なときだけ `.cache/external-guides/` の本文を読む

4. レビューフェーズ（選択肢）
   ├── cargo make takt-impl-review "<task>"  # 自動レビューワークフロー
   └── /track:review          # Agent Teams による並列レビュー

5. 完了
   └── /track:status で進捗確認
   └── /track:commit <message>
```

## takt ワークフロー詳細

### ピース（Workflow）一覧

| ピース | 説明 |
|--------|------|
| `full-cycle` | 仕様→計画→実装→レビュー（フルサイクル） |
| `spec-to-impl` | 仕様読み込み→計画→実装 |
| `impl-review` | 品質チェック（cargo）→コードレビュー |
| `tdd-cycle` | Red（失敗テスト）→Green（実装）→Refactor |

### Movement フロー（spec-to-impl）

```
spec-reader
  → requirements clear → rust-planner
  → requirements unclear → ABORT

rust-planner
  → plan ready → rust-implementer

rust-implementer
  → tests pass → quality-checker
  → compilation errors → ABORT
  → tests failing (after 3 tries) → ABORT

quality-checker
  → all checks pass → COMPLETE
  → issues found → rust-implementer
```

## TDD サイクル（手動）

tools-daemon 起動中（`cargo make tools-up`）は exec 経由で高速実行できる。

```
1. Red Phase:
   - テストを書く（tests/ または #[cfg(test)]）
   - 単一テスト確認（高速）:
     cargo make test-one-exec {test_name}
   - Red であることを必ず確認

2. Green Phase:
   - テストを通す最小限のコードを書く
   - 単一テスト確認: cargo make test-one-exec {test_name}
   - 全スイート確認: cargo make test-exec

3. Refactor Phase:
   - テストが通ったままリファクタリング
   - cargo make clippy-exec でイディオム改善
   - cargo make fmt-exec でフォーマット
   - cargo make test-exec で全テスト確認

4. Commit:
   - cargo make commit（ci チェック込み）
```

## Rust 品質ゲート

`cargo make ci`（= `cargo make commit` の前提）が実行するゲート：

```bash
cargo make fmt-check           # フォーマット確認
cargo make clippy              # 警告ゼロ
cargo make test                # 全テスト通過
cargo make deny                # 依存関係チェック
cargo make check-layers        # レイヤー依存違反チェック
cargo make verify-arch-docs    # ドキュメント整合チェック
cargo make verify-plan-progress  # plan.md 状態検証
cargo make verify-orchestra      # settings.json hooks・権限・agent定義チェック
cargo make verify-latest-track   # 最新トラックの spec.md + plan.md 非空確認
```

以下はオプション（`cargo make ci` には含まれない）：

```bash
cargo make clippy-tests        # テスト対象のみ個別確認
cargo make test-doc            # doctest（docコメントの例示コード確認）
```

## Track コマンド

```bash
/track:setup                  # プロジェクト初期化（初期状態を整え、主要ドキュメントを読み込む）
/track:new <name>             # 新トラック開始 → spec の器を作成
/track:plan <feature>         # 調査・設計・plan 作成
/track:full-cycle <task>      # 自律実装フルサイクル
/track:implement              # 並列実装（対話型）
/track:review                 # 実装レビュー
/track:ci                     # 標準CIチェック
/track:commit <message>       # ガード付きコミット
/track:status                 # 現在の進捗確認
/architecture-customizer      # アーキテクチャ変更専用入口
/guide:add                    # 外部長文ガイド索引を対話的に追加
```

## Context Management

| コンテキスト量 | 推奨方法 |
|--------------|----------|
| 短い質問 | 直接呼び出し |
| 設計レビュー | Codex サブエージェント |
| クレート調査 | Gemini サブエージェント |
| コードベース全体分析 | Gemini 直接（1M context） |
| 並列実装/レビュー | Agent Teams |

## plan.md タスク状態

| 記号 | 意味 |
|------|------|
| `[ ]` | 未着手 |
| `[~]` | 進行中 |
| `[x]` | 実装完了 |
| `[x] abc1234` | 完了（コミットハッシュ付き） |
