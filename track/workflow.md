# Project Workflow (Rust)

## Guiding Principles

1. **仕様が真実の源泉**: すべての作業は `track/items/<id>/spec.md` から始まる
2. **型が嘘をつかない**: 実装前に型設計（ドメイン型・エラー型・トレイト）を確定する
3. **テスト駆動**: 実装前にテストを書く（TDD: Red → Green → Refactor）
4. **Tech Stack 厳守**: `track/tech-stack.md` の `TODO:` を0件にしてから実装を開始する
5. **Context 効率**: サブエージェント（Codex/Gemini）を活用して主コンテキストを汚染しない
6. **CI グリーン**: `cargo make ci`（docker compose内実行）が通らない限りコミットしない
7. **No Panics in Production**: `unwrap()` は本番コードでは使用しない
8. **Rust Edition 2024**: 新規コードは Rust Edition 2024 前提で作成する
9. **Layer 強制**: workspace の層依存ルールを常に維持する
10. **外部長文ガイドの節約参照**: 深い外部指針が必要な時は `docs/external-guides.json` と `docs/EXTERNAL_GUIDES.md` を先に確認し、必要時だけ原文キャッシュを読む

## Task Workflow

### Standard Task Process

1. **タスク選択**: `track/items/<id>/plan.md` の次のタスクを選ぶ
2. **Tech Stack 完了確認**: `track/tech-stack.md` の `TODO:` が残っていないことを確認する
3. **型・インターフェース設計**: 実装前にドメイン型とトレイトを設計する
4. **テスト作成（Red）**: テストを書き、失敗を確認する
5. **実装（Green）**: テストを通す最小限のコードを書く
6. **リファクタリング**: `cargo make fmt` と `cargo make clippy` を適用する
7. **品質ゲート**: `cargo make ci` を通す
8. **コミット**: `cargo make commit`

`plan.md` の状態記法（`[ ]`, `[~]`, `[x]`, `[x] <hash>`）や takt 実行との対応は
`TAKT_TRACK_TRACEABILITY.md` を参照する。

`track/registry.md` の更新タイミングも `TAKT_TRACK_TRACEABILITY.md` に従う。

### Project Bootstrap Process (初回または技術選定変更時)

1. `/track:setup` で初期状態を整え、トラック運用文書を読み込む
2. `/track:plan <feature>` で技術調査・version baseline・tech-stack.md 確定を行う
3. `track/tech-stack.md` の `TODO:` を解消する
4. 反映内容をユーザーに確認し、合意後に実装フェーズへ進む

### Phase Checkpoint (必要に応じて)

- `cargo make ci`（docker compose内実行）で全チェック通過を確認する
- ユーザーに手動検証手順を提示して確認を求める
- チェックポイントコミットを作成: `track(checkpoint): End of Phase X`

## Quality Gates

コミット前に必ず `cargo make ci` を通す。

`cargo make ci` では少なくとも次を検証する：

- [ ] `cargo make fmt-check` passes
- [ ] `cargo make clippy` passes (no warnings)
- [ ] `cargo make test` passes (all tests)
- [ ] `cargo make deny` passes
- [ ] `cargo make check-layers` passes
- [ ] `cargo make verify-arch-docs` passes
- [ ] `cargo make verify-plan-progress` passes
- [ ] `cargo make verify-orchestra` passes
- [ ] `cargo make verify-latest-track` passes

`cargo make commit` は `cargo make ci`（上記すべてを含む）を通したあと `git commit` を実行する。

## Track Commands

```bash
/track:setup                  # プロジェクト初期化（初回のみ）
/track:new <name>             # 新トラック開始 → spec の器を作成
/track:plan <feature>         # 調査・設計・plan 作成
/track:full-cycle <task>      # 自律実装フルサイクル
/track:implement              # 並列実装（対話型）
/track:review                 # 実装レビュー
/track:ci                     # 標準CIチェック
/track:commit <message>       # ガード付きコミット
/track:status                 # 現在の進捗確認
/architecture-customizer      # アーキテクチャ変更専用入口（/track:* とは別系列）
```

## plan.md Task States

| 記号 | 意味 |
|------|------|
| `[ ]` | 未着手 |
| `[~]` | 進行中 |
| `[x]` | 実装完了 |
| `[x] abc1234` | 完了（コミットハッシュ付き） |

詳細な更新タイミングと commit 前チェックは `TAKT_TRACK_TRACEABILITY.md` を参照する。

## Mermaid Diagram Convention

アーキテクチャや依存関係の図示にはMermaidを使う：

```mermaid
graph TD
    A[API Layer] --> B[UseCase Layer]
    B --> C{Domain Layer}
    C --> D[Infra Layer]
```

## Integration with takt

```bash
cargo make takt-full-cycle "task summary"   # 自動フルサイクル
cargo make takt-spec-to-impl "task summary" # 仕様→実装
cargo make takt-impl-review "review scope"  # 実装→レビュー
cargo make takt-tdd-cycle "target scope"    # TDDサイクル（単一機能）

# もしくはキュー運用
cargo make takt-add "task summary"
cargo make takt-run
```

## Git Notes (実装トレーサビリティ)

コミットに構造化メモを付与することで、コミットハッシュを変えずに実装の文脈を記録できる。

### 自動生成フロー（takt 経由）

takt の全ピース（`full-cycle`, `spec-to-impl`, `impl-review`, `tdd-cycle`）は
最終ステップで `note-writer` ペルソナが動作し `.takt/pending-note.md` を生成する。

`/track:commit <message>` 実行時に pending-note.md が存在すれば、その内容を git note として付与し、ファイルを削除する。

### 手動生成

```bash
# pending-note.md から適用（takt 経由の場合は自動）
cargo make note "$(cat .takt/pending-note.md)"

# 直接指定
cargo make note "## Task Summary: <brief description>
**Track:** <id>
**Task:** <task name>
**Date:** $(date +%Y-%m-%d)
### Changes
- <file>: <what changed>
### Why
<rationale from spec/plan>"
```

### note フォーマット

```markdown
## Task Summary: <brief task description>
**Track:** <track-id>
**Task:** <task name from [x] item in plan.md>
**Date:** YYYY-MM-DD
### Changes
- <filename>: <what changed and why — one line per key file, max 10 bullets>
### Why
<1–3 sentences from spec.md or plan.md rationale>
```

### 参照コマンド

```bash
git notes list                 # note 一覧
git notes show <commit>        # 特定 commit の note 表示
git log --show-notes           # log に note を含めて表示
```
