---
name: startproject
description: |
  Start a new Rust feature with multi-agent collaboration.
  Phase 1: Codebase understanding (Gemini 1M context).
  Phase 2: Parallel research & design (Agent Teams: Researcher + Architect).
  Phase 3: Plan synthesis & user approval + conductor track update.
metadata:
  short-description: Rust feature kickoff with Agent Teams (Plan phase)
---

# /startproject — Rust Feature Planning Skill

**Gemini の 1M コンテキストと Agent Teams を活用したRust機能計画スキル。**

## Overview

```
/track:plan <feature>      ← このスキル（計画フェーズ）
    ↓ ユーザー承認後
/track:full-cycle <task>   ← 自動実装・レビュー
    または
/track:implement           ← 並列実装
    ↓
/track:review              ← 並列レビュー
```

conductor との連携：

```
conductor/tracks/<id>/spec.md が存在する場合：
  → spec.md を Phase 1 の入力として読み込む
  → 計画承認後、conductor/tracks/<id>/plan.md を更新する
```

---

## Phase 1: UNDERSTAND（Gemini + Claude Lead）

### Step 1: Version Baseline Research with Gemini (必須)

プロジェクト開始時に最新版を調査し、基準を確定する：

```bash
gemini -p "Research latest stable versions as of today:
- Rust stable toolchain (version + release date)
- cargo-make, cargo-nextest, cargo-deny, cargo-machete
- crates used in Cargo.toml (name, current constraint, latest stable)
Return markdown table with: item | current | latest | recommendation.
Include source links." 2>/dev/null
```

結果は `.claude/docs/research/version-baseline-YYYY-MM-DD.md` に保存し、以下へ反映する：
- `Cargo.toml` (`rust-version`)
- `Dockerfile` (`RUST_VERSION`, ツールバージョンARG)
- `conductor/tech-stack.md` の MSRV 例と変更履歴

### Step 2: Analyze Rust Codebase with Gemini

```
Task tool:
  subagent_type: "general-purpose"
  prompt: |
    Run the following Gemini CLI command and return the output:

    gemini -p "Analyze this Rust codebase:
    - Cargo workspace structure and crate organization
    - Key traits (domain ports) and their implementations (adapters)
    - Architecture patterns (Hexagonal, CQRS, DDD if present)
    - Async patterns: Tokio usage, async-trait patterns
    - Error handling strategy (thiserror, anyhow, custom types)
    - Test structure: unit tests, integration tests, mocks
    - Existing conventions for naming, module layout
    - Key dependencies in Cargo.toml
    - conductor/tech-stack.md content if present" 2>/dev/null

    Also check if conductor/tracks/ has a spec.md for this feature.
    Save analysis to .claude/docs/research/{feature}-codebase.md
    Return concise summary (7-10 key findings).
```

### Step 3: Read Feature Spec (if exists)

conductor トラックの仕様書を確認する：

```bash
ls conductor/tracks/
# spec.md が存在する場合に読み込む
```

### Step 4: Requirements Gathering

ユーザーに確認（日本語）：
1. この機能の目的と成功基準は？
2. どのクレートを使う予定か？（または調査が必要か？）
3. ドメイン層の変更が必要か、インフラ層のみか？
4. テスト戦略（ユニット・統合・E2E）は？
5. パフォーマンス要件は？

### Step 5: Interactive Tech Stack Setup (必須)

`conductor/tech-stack.md` を開き、以下をユーザーと対話して更新する：
1. Rust Edition（2024固定）と MSRV
2. Web フレームワーク
3. DB ライブラリ / DB / マイグレーション
4. メトリクス基盤
5. 認証方式
6. 設定管理方式

`TODO:` が 1つでも残っている場合、Phase 2 に進まない。

---

## Phase 2: RESEARCH & DESIGN（Agent Teams — Parallel）

Claude Code Agent Teams を使って並列実行する：

```
Spawn two teammates:

Teammate 1 — Researcher (Gemini CLI でクレートと設計パターンを調査):
  - Research required crates (latest version, idiomatic usage, async support)
  - Find Rust-specific patterns for the feature
  - Check for similar implementations in the Rust ecosystem
  - Command: gemini -p "Research Rust crates needed for: {feature}" 2>/dev/null
  - Save to .claude/docs/research/{feature}-crates.md

Teammate 2 — Architect (Codex CLI で Rust アーキテクチャを設計):
  - Design trait definitions (ports) and their implementations (adapters)
  - Plan ownership/lifetime structure
  - Design error types hierarchy
  - Create step-by-step implementation plan considering Rust's type system
  - Command: codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
      Design Rust architecture for: {feature}
      Current codebase patterns: {summary from Phase 1}
      Requirements: {requirements from Phase 1}
      Provide: trait definitions, module structure, TDD implementation plan
    " 2>/dev/null
```

---

## Phase 3: PLAN & APPROVE（Claude Lead）

### Step 1: Synthesize Results

Researcher と Architect の結果を統合する。
`conductor/tech-stack.md` に `TODO:` が残っている場合はここで停止し、ユーザーに確認する。

### Step 2: Create TDD Implementation Plan

Rust TDD を前提としたタスク順序：

1. ドメイン型・エラー型の定義
2. トレイト（Port）の定義
3. ユニットテストの作成（Red）
4. ドメインロジックの実装（Green）
5. リファクタリング（Refactor）
6. インフラ実装（Adapter）
7. 統合テスト
8. `cargo make ci` 全チェック

### Step 3: Update conductor track（計画承認後）

```bash
# conductor/tracks/<id>/plan.md を更新
# タスクリスト・アーキテクチャ・クレート情報を記録
```

### Step 4: Present to User（日本語）

```markdown
## プロジェクト計画: {feature}

### コードベース分析（Gemini 1M context）
{Key findings}

### クレート調査（Researcher）
{Crate recommendations, versions, notes}

### Rust アーキテクチャ設計（Architect / Codex）
{Trait definitions, module structure}

### タスクリスト（TDDサイクル）
1. [ ] ドメイン型定義: `{TypeName}`
2. [ ] トレイト定義: `{TraitName}`
3. [ ] テスト作成（Red）: `{test names}`
4. [ ] 実装（Green）: `{impl details}`
5. [ ] リファクタリング + clippy
6. [ ] インフラ実装: `{AdapterName}`
7. [ ] 統合テスト
8. [ ] `cargo make ci` 全チェック

### 次のステップ
- この計画で進めてよろしいですか？
- 承認後: `/track:full-cycle <task>` または `/track:implement` で実装を開始
```
