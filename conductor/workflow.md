# Project Workflow (Rust)

## Guiding Principles

1. **仕様が真実の源泉**: すべての作業は `conductor/tracks/<id>/spec.md` から始まる
2. **型が嘘をつかない**: 実装前に型設計（ドメイン型・エラー型・トレイト）を確定する
3. **テスト駆動**: 実装前にテストを書く（TDD: Red → Green → Refactor）
4. **Tech Stack 厳守**: `conductor/tech-stack.md` の `TODO:` を0件にしてから実装を開始する
5. **Context 効率**: サブエージェント（Codex/Gemini）を活用して主コンテキストを汚染しない
6. **CI グリーン**: `cargo make ci`（docker compose内実行）が通らない限りコミットしない
7. **No Panics in Production**: `unwrap()` は本番コードでは使用しない
8. **Rust Edition 2024**: 新規コードは Rust Edition 2024 前提で作成する
9. **Layer 強制**: workspace の層依存ルールを常に維持する

## Task Workflow

### Standard Task Process

1. **タスク選択**: `conductor/tracks/<id>/plan.md` の次のタスク（`[ ]`）を選ぶ
2. **進行中マーク**: `[ ]` → `[~]`
3. **Tech Stack 完了確認** (必須): `conductor/tech-stack.md` の `TODO:` が残っていないことを確認する
4. **型・インターフェース設計** (必須): 実装前にドメイン型とトレイトを設計する
5. **テスト作成（Red フェーズ）**: テストを書き、`cargo make test` で失敗を確認する
6. **実装（Green フェーズ）**: テストを通す最小限のコードを書く
7. **リファクタリング**: `cargo clippy` の提案を反映し、`cargo fmt` を適用する
8. **Tech Stack 逸脱チェック**: `conductor/tech-stack.md` と差異がある場合は先に更新する
9. **Layer 逸脱チェック**: `cargo make check-layers` を実行して依存違反がないことを確認する
10. **コミット**: `cargo make commit`
11. **タスク完了**: `[~]` → `[x]` + コミットハッシュ7桁

### Project Bootstrap Process (プロジェクト開始時のみ)

1. Gemini CLI で Rust/toolchain/主要クレートの最新版を調査する
2. 調査結果を `.claude/docs/research/version-baseline-YYYY-MM-DD.md` に保存する
3. `Cargo.toml` の `rust-version` と `Dockerfile` のバージョンARGを更新する
4. `conductor/tech-stack.md` の MSRV と変更履歴へ反映する
5. 反映内容をユーザーに確認し、合意後に実装フェーズへ進む

### Phase Checkpoint (フェーズ最終タスク完了時のみ)

- `cargo make ci`（docker compose内実行）で全チェック通過を確認する
- ユーザーに手動検証手順を提示して確認を求める
- チェックポイントコミットを作成: `conductor(checkpoint): End of Phase X`

## Quality Gates

コミット前に必ずすべてを確認：

- [ ] `cargo make fmt-check` passes
- [ ] `cargo make clippy` passes (no warnings)
- [ ] `cargo make test` passes (all tests)
- [ ] `cargo make deny` passes
- [ ] `cargo make check-layers` passes
- [ ] `cargo make verify-arch-docs` passes
- [ ] `cargo make verify-conductor` passes

## conductor Commands

```bash
/conductor:setup              # プロジェクト初期化（初回のみ）
/conductor:newTrack <name>    # 新トラック開始 → spec.md 作成
/conductor:implement          # 現在のトラックを実装
/conductor:status             # 現在の進捗確認
/conductor:revert             # 変更を元に戻す（git ベース）
/conductor:review             # 現在の実装をレビュー
```

## plan.md Task States

| 記号 | 意味 |
|------|------|
| `[ ]` | 未着手 |
| `[~]` | 進行中 |
| `[x] abc1234` | 完了（コミットハッシュ付き） |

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
