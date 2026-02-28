# Claude Code Orchestra — Rust 仕様駆動開発テンプレート

**マルチエージェント協調 × takt ワークフロー × Track 文脈管理**

---

## エージェント役割分担

| Agent | Role | 使いどころ |
|-------|------|-----------|
| **Claude Code（メイン）** | 全体統括 | ユーザー対話、タスク管理、簡潔な編集 |
| **Codex CLI** | 計画・難実装・デバッグ | アーキテクチャ設計、所有権/ライフタイム設計、コンパイルエラー診断 |
| **Gemini CLI** | 1M context 調査・分析 | クレート調査、コードベース全体分析、マルチモーダルファイル読取 |
| **Agent Teams（サブ）** | 並列実装・レビュー | `/track:implement`, `/track:review` |

### 判断フロー

```
タスク受信
  ├── マルチモーダルファイル（PDF/動画/音声/画像）がある？
  │     → Gemini にファイルを渡して内容抽出（最優先）
  │
  ├── コードベース全体の理解・大規模分析が必要？
  │     → Gemini に委譲（1M context 活用）
  │
  ├── 外部情報・クレート調査・リサーチが必要？
  │     → Gemini に委譲（Google Search grounding 活用）
  │
  ├── 計画・設計・Rust 固有の難しいコードが必要？
  │     → Codex に相談 or 実装させる
  │
  └── 通常のコード実装・ファイル編集？
        → メインが直接 or サブエージェントに委託
```

→ 詳細: `.claude/rules/02-codex-delegation.md`, `.claude/rules/03-gemini-delegation.md`

---

## 仕様駆動開発ワークフロー

```
[仕様作成フェーズ]
  /track:setup              → プロジェクト基盤を初期化（初回のみ）
  /track:new                → conductor/tracks/<id>/spec.md を作成
        ↓
[計画フェーズ]
  /track:plan <feature>     → Phase 1-3: バージョン基準調査 → 分析/設計 → 計画作成
        ※ Phase 1でGeminiに Rust/toolchain/主要crate の最新版を調査させる
        ※ 調査結果を .claude/docs/research/version-baseline-YYYY-MM-DD.md に保存
        ※ 実装前に conductor/tech-stack.md の `TODO:` を0件にする
        ↓ ユーザー承認
[実装フェーズ（選択）]
  ※ takt        → ユーザー介入なしの自律ループ（承認後に「やっておいて」の場合）
  ※ Agent Teams → ユーザーが途中で判断を挟む並列実装（対話しながら進める場合）
  /track:full-cycle <task> → 自動フルサイクル（Claude Code 経由）
  cargo make takt-full-cycle "<task>"   → 自動フルサイクル（仕様→実装→レビュー）
  cargo make takt-spec-to-impl "<task>" → 仕様→実装のみ
  /track:implement          → Agent Teams で並列実装
        ↓
[レビューフェーズ（選択）]
  cargo make takt-impl-review "<task>"  → 自動レビューワークフロー
  /track:review             → Agent Teams で並列レビュー
        ↓
[完了]
  /track:status             → 進捗確認
  cargo make add <files>    → ファイルをステージング（git add の代替）
  cargo make commit         → CI チェック付きコミット
```

---

## takt 統合

takt はワークフローを YAML で定義し、AI エージェントが実行する。

```bash
# ワークフロー実行（直接実行）
cargo make takt-full-cycle "<task>"      # フルサイクル（仕様→実装→レビュー）
cargo make takt-spec-to-impl "<task>"    # 仕様 → 実装
cargo make takt-impl-review "<task>"     # 実装 → レビュー
cargo make takt-tdd-cycle "<task>"       # TDD サイクル（Red → Green → Refactor）

# キュー実行（対話的にpiece選択）
cargo make takt-add "<task>"
cargo make takt-run

# タスク管理
takt list                    # タスク一覧
takt switch <task-id>        # タスク切り替え
```

ワークフロー定義は `.takt/pieces/` にある。

→ 詳細: `.takt/config.yaml`, `.takt/pieces/`

---

## Track Workflow 統合

このテンプレートでは、`conductor/` ディレクトリを使った Track Workflow を採用する。
操作名は `/track:*` を正規とする。

```bash
/track:setup                 # プロジェクト初期化（初回のみ）
/track:new <name>            # 新機能トラックを開始（spec.md / plan.md を作成）
/track:plan <feature>        # 計画作成
/track:full-cycle <task>     # 自律実装フルサイクル
/track:implement             # 並列実装（対話型）
/track:review                # 実装レビュー
/track:ci                    # 標準CIチェック
/track:commit <message>      # ガード付きコミット
/track:status                # 現在の進捗確認
```

ファイル構成:

```
Cargo.toml                  # workspace定義
apps/
├── api/                    # エントリ層（ユースケース呼び出し）
└── server/                 # Composition Root
libs/
├── domain/                 # ドメイン層
├── usecase/                # ユースケース層
└── infrastructure/         # インフラ層
conductor/
├── product.md              # プロダクトビジョン・目標
├── product-guidelines.md   # プロダクトガイドライン
├── tech-stack.md           # 技術スタック定義（Rust 向け）
├── workflow.md             # 開発ワークフロー定義（Rust TDD）
├── code_styleguides/       # Rust スタイルガイド
├── tracks.md               # 全トラック一覧
└── tracks/<id>/
    ├── spec.md             # 機能仕様（What to build）
    └── plan.md             # 実装計画（How to build）
```

→ 詳細: `conductor/workflow.md`, `conductor/tech-stack.md`

---

## Codex を使う時

- **計画・設計**（「どう設計？」「アーキテクチャ」「計画を立てて」）
- **Rust 固有の難しいコード**（所有権・ライフタイム設計、複雑なトレイト境界）
- **コンパイルエラー診断**（E0382, E0505 等の borrow checker エラー）
- **コードレビュー**（「このコードをレビューして」）
- **比較検討**（「Arc vs Rc どちらがいい？」）

```bash
# 読み取り専用（設計・相談）
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "{question}" 2>/dev/null

# 実装あり
codex exec --model gpt-5.3-codex --sandbox workspace-write --full-auto "{task}" 2>/dev/null
```

→ 詳細: `.claude/rules/02-codex-delegation.md`

---

## Gemini を使う時

- **マルチモーダルファイル読取**（PDF/動画/音声/画像 → 自動委譲）
- **コードベース全体分析**（1M context でプロジェクト全体を把握）
- **クレートリサーチ**（最新バージョン・API・ベストプラクティス調査）

```bash
# クレート調査
gemini -p "Research Rust crate: {name}. Latest version, key features, async support, alternatives." 2>/dev/null

# コードベース分析
gemini -p "Analyze this Rust codebase: architecture, key traits, error handling strategy." 2>/dev/null

# マルチモーダル
gemini -p "Extract: {what to extract}" < /path/to/file.pdf 2>/dev/null
```

→ 詳細: `.claude/rules/03-gemini-delegation.md`

---

## Tech Stack

- **Language**: Rust (stable, 2024 edition)
- **Async**: Tokio
- **Testing**: `cargo nextest`
- **Lint/Format**: `rustfmt`, `clippy`
- **Task Runner**: `cargo-make` (docker compose 前提)

```bash
cargo make build-tools  # ツールコンテナをビルド
cargo make fmt          # フォーマット（docker compose 内で実行）
cargo make clippy       # 静的解析（clippy -D warnings）
cargo make test         # テスト実行（nextest）
cargo make ci           # 全チェック（docker compose 内で fmt + clippy + test + deny）
cargo make check-layers     # レイヤー依存関係チェック（標準CIに含む）
cargo make verify-arch-docs # ドキュメント乖離チェック（標準CIに含む）
cargo make add <files>  # ファイルをステージング（git add の代替）
cargo make commit       # CI チェック付きコミット
```

> **注意**: `fmt-local`, `clippy-local`, `ci-local` などの `-local` サフィックス付きタスクは
> コンテナ内部用の実装詳細。ホストから直接呼び出してはならない。
> 常に compose ラッパー（`cargo make fmt` / `cargo make ci` など）を使うこと。

→ 詳細: `conductor/tech-stack.md`, `.claude/rules/07-dev-environment.md`

---

## スキルパイプライン

```
/track:plan <feature>      → 計画フェーズ（Gemini分析 + Codex設計 + ユーザー承認）
    ↓ 承認後
/track:full-cycle <task>   → 自動実装・レビュー
    または
/track:implement           → 並列実装（Agent Teams）
    ↓ 完了後
/track:review              → 並列レビュー（Agent Teams）
/track:status              → 進捗確認
```

→ 詳細: `.claude/commands/track/plan.md`

アーキテクチャ変更時:

```bash
/architecture-customizer    # workspace層構成の変更ワークフロー
```

→ 詳細: `.claude/skills/architecture-customizer/SKILL.md`

---

## ドキュメント体系

| 場所 | 内容 |
|------|------|
| `.claude/rules/` | Rust コーディング・セキュリティ・委譲ルール |
| `.claude/docs/DESIGN.md` | 設計決定の記録 |
| `.claude/docs/WORKFLOW.md` | ワークフロー詳細 |
| `.claude/docs/research/` | 調査結果（サブエージェント経由） |
| `.claude/docs/libraries/` | クレート制約ドキュメント |
| `.claude/logs/cli-tools.jsonl` | Codex/Gemini 呼び出しログ（明示有効化時のみ・内容はマスク） |
| `conductor/tracks/<id>/spec.md` | 機能仕様書 |
| `conductor/tracks/<id>/plan.md` | 実装計画書 |

---

## 実行前提

- **必須**: `docker compose` が利用可能であること
- **推奨**: ローカルRustツールチェーンは補助用途（通常はコンテナ内実行）

---

## 権限プロファイル

- **デフォルト（Compose前提）**: ローカル編集 + docker compose 実行
- **拡張時のみ許可**: `curl`, `wget`, `WebSearch`, `WebFetch`
- **CLIログ**: `CLAUDE_LOG_CLI_TOOLS=1` の時だけ `.claude/logs/cli-tools.jsonl` にメタデータを記録

---

## Language Protocol

- **思考・コード・CLI出力**: English
- **ユーザー対話**: 日本語
