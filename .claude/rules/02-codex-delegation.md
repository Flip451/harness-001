# Codex Provider Guidance

**Codex CLI は、active profile が `planner` / `reviewer` / `debugger` / `implementer` を Codex に割り当てた時の specialist provider として使う。**

## 既定 profile での主担当 capability

### 1. `planner` / `reviewer`

- アーキテクチャ設計、モジュール構成
- 実装計画の策定（ステップ分解、依存関係整理）
- トレードオフ評価、技術選定
- コードレビュー（品質・正確性分析）

### 2. `debugger` / `implementer`

- Rust の所有権・ライフタイム設計
- 複雑なトレイト境界・ジェネリクス
- 非同期コードのデータ競合解析
- 根本原因が不明なコンパイルエラーの診断

補足: どの capability が実際に Codex を使うかは `.claude/agent-profiles.json` を正本とする。

## When Codex Is A Good Fit

| 状況 | 例 |
|------|------|
| **Rust 設計** | 「このトレイト設計は正しい？」「ライフタイムをどう設計する？」 |
| **所有権・借用エラー** | E0382（移動済み値）、E0505（借用衝突） |
| **計画が必要** | 「どう設計？」「計画を立てて」「アーキテクチャ」 |
| **デバッグ** | 「なぜ動かない？」「Rustコンパイラエラーの原因は？」 |
| **比較検討** | 「Arc vs Rc どちらがいい？」「async-trait vs RPITIT?」 |
| **コードレビュー** | 「このRustコードをレビューして」 |

## How to Consult When Assigned

### `planner` / `reviewer` 向け Read-only 例

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto \
  "Review this Rust trait design: {description}" 2>/dev/null
```

### `implementer` 向け With file access 例

```bash
codex exec --model gpt-5.3-codex --sandbox workspace-write --full-auto \
  "Implement this Rust feature: {description}" 2>/dev/null
```

### `debugger` 向け Rust Compiler Error 診断例

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Debug this Rust compiler error:
Error code: E0XXX
Full error: {error message}
Code: {relevant snippet}
Analyze root cause (ownership/lifetime/trait bound) and suggest a fix.
" 2>/dev/null
```

## Language Protocol

1. Ask Codex in **English**
2. Receive response in **English**
3. Execute based on advice
4. Report to user in **Japanese**
