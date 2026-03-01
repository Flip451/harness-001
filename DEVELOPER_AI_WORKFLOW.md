# Developer + AI Workflow Guide

この文書は、このテンプレートを使う開発者向けに、AIとの進め方を開始から運用まで一つにまとめたものです。

実行場所の表記:

- `[Claude Code]`: Claude Code のチャット欄で入力する
- `[Terminal]`: シェルで実行する

## 0. 初見ユーザー向け: 最小ルールセット

### 0.1 前提条件

- 必須: Docker + docker compose
- 必須: Claude Code が利用可能
- 必須: Codex CLI が利用可能
- 必須: Gemini CLI が利用可能
- 必須: `takt` が利用可能
- このテンプレートの正規コマンドは `/track:*`
- 日常導線の正規セット: `/track:setup` / `/track:new` / `/track:plan` / `/track:full-cycle` / `/track:implement` / `/track:review` / `/track:ci` / `/track:commit` / `/track:status`

用語:

- `track`: `spec.md` / `plan.md` / 進捗を管理する文脈管理レイヤー
- `takt`: 実装やレビューを進める実行ワークフロー

### 0.2 最初にやること（初回のみ）

`[Terminal]`

```bash
cargo make build-tools
```

`[Claude Code]`

```text
/track:setup
```

### 0.3 開発の基本フロー（毎回）

```mermaid
flowchart TD
    A["/track:new <feature>"] --> B["/track:plan <feature>"]
    B --> C{実装方法を選ぶ}
    C --> D["/track:full-cycle <task>"]
    C --> E["/track:implement"]
    D --> F["実装完了"]
    E --> F
    F --> G{"レビューする?"}
    G -->|Yes| H["/track:review"]
    G -->|No| I["/track:ci"]
    H --> I
    I --> J["/track:commit <message>"]
```

注記: `/track:status` はどの段階でも実行できる。

1. `[Claude Code]` 仕様作成: `/track:new <feature>`
2. `[Claude Code]` 計画作成: `/track:plan <feature>`
3. 実装（どちらか）:
   - `[Claude Code]` `/track:full-cycle <task>`（自律実行）
   - `[Claude Code]` `/track:implement`（対話しながら並列実装）
4. レビュー（必要に応じて）:
   - `[Claude Code]` `/track:review`
5. チェック:
   - `[Claude Code]` `/track:ci`
6. コミット:
   - `[Claude Code]` `/track:commit <message>`
7. 進捗確認:
   - `[Claude Code]` `/track:status`

使い分け:

- `/track:new <feature>` は spec の器を作るコマンド
- `/track:plan <feature>` は調査・技術選定・設計・`plan.md` 作成を行うコマンド

### 0.4 `<feature>` と `<task>` の使い分け

- `<feature>`: 作りたい機能名・作業名のこと
- `<task>`: その機能の中で今回実行したい具体的な作業のこと

例:

- `/track:new user-auth`
- `/track:plan user-auth`
- `/track:full-cycle "login endpoint with JWT validation"`

目安:

- まず `<feature>` でトラックを作る
- その後、実行単位ごとに `<task>` を指定する

### 0.5 最低限守ること

1. `git add` / `git commit` を直接使わない（`cargo make add <files>` と `/track:commit` または `cargo make commit` を使う）。
2. `*-local` タスクをホストから直接実行しない（`/track:ci` または `cargo make ci` など通常コマンドを使う）。
3. 本番コードで `unwrap()` を使わない（`?` または `Result` で伝播）。

### 0.6 困った時の考え方

- 通常は Claude Code が Codex / Gemini への委譲を自動で判断する
- 開発者はまず `/track:*` コマンドで進めればよい
- どのエージェントを使うかで迷ったら、Claude Code にそのまま依頼すればよい

### 0.7 `track:*` コマンド比較

| コマンド | 役割 | いつ使うか |
| ------- | ---- | --------- |
| `/track:setup` | 初期確認と前提ツール確認 | テンプレート利用開始時 |
| `/track:new <feature>` | spec の器を作る | 新機能・新作業を始める時 |
| `/track:plan <feature>` | 調査・設計・plan 作成 | 実装前に計画を固める時 |
| `/track:full-cycle <task>` | 自律実装 | 承認後にまとめて進めたい時 |
| `/track:implement` | 対話型並列実装 | 実装中に途中判断を挟みたい時 |
| `/track:review` | 実装レビュー | 実装内容を確認したい時 |
| `/track:ci` | 品質ゲート一括実行 | レビュー前・コミット前 |
| `/track:commit <message>` | ガード付きコミット | 直接 `git commit` の代わりに使う時 |
| `/track:status` | 進捗確認 | 現在地を知りたい時 |
| `/guide:add` | 外部長文ガイド索引を対話的に追加 | 新しい外部ガイドを取り込みたい時 |

## 1. 目的

- `/track:*` を入口にして、仕様から計画、実装、レビュー、コミットまでを一貫して進める
- `track/items/` の `spec.md` / `plan.md` を真実の源泉として維持する
- Claude Code を主操作面にしつつ、必要なときだけ内部で Codex / Gemini / takt を使う
- ローカル実行は `docker compose` 前提で統一する

## 2. 役割分担

- 開発者:
  - 何を作るかを決める
  - 計画を承認する
  - スコープ変更や最終コミット可否を判断する
- AI:
  - `/track:*` コマンドに沿って仕様、計画、実装、検証、更新を進める
  - 必要に応じて Codex / Gemini / Agent Teams / takt を内部的に使う
  - 実行後に関連ドキュメントと進捗状態を同期する

## 3. `/track:*` ベースの運用フロー

### 3.1 標準フロー

基本的には次の順で進める。

1. `[Claude Code]` `/track:setup`（初回のみ）
   - `python3` が使えることを確認し、テンプレート初期状態と主要ドキュメントを確認する
2. `[Claude Code]` `/track:new <feature>`
   - 新しいトラックを作り、`spec.md` / `plan.md` の器を準備する
3. `[Claude Code]` `/track:plan <feature>`
   - 要件整理、技術調査、設計、計画作成、承認確認を行う
   - `/track:new` はトラックを作って仕様を書き始める入口
   - `/track:plan` はその仕様を前提に、実装前の調査と計画確定を行う入口

4. 実装
   - `[Claude Code]` `/track:full-cycle <task>`: 自律的にまとめて進める
   - `[Claude Code]` `/track:implement`: 対話しながら並列実装する
5. `[Claude Code]` `/track:review`
   - 必要に応じてレビューを実行する
6. `[Claude Code]` `/track:ci`
   - `cargo make ci` 相当の品質ゲートを実行する
7. `[Claude Code]` `/track:commit <message>`
   - 直接 `git commit` の代わりにガード付きコミットを実行する
8. `[Claude Code]` `/track:status`
   - 現在地と次アクションを確認する

補足:

- `track:status` はどの段階でも呼べる
- `/track:ci` は品質ゲートをまとめて走らせる正規コマンド
- `/track:commit` は直接 `git commit` の代替として使う正規コマンド

### 3.2 日常運用ループ

日常運用では、次のループを繰り返す。

1. `[Claude Code]` `/track:status`
2. Claude Code が `track/registry.md`, `track/items/<id>/spec.md`, `track/items/<id>/plan.md` を読んで状況を整理する
3. Claude Code が次に使うべき `/track:*` コマンドを提案する
4. 開発者が提案を採用するか、別の進め方を指示する
5. Claude Code がコマンドを実行し、必要なら内部で Codex / Gemini / takt / Agent Teams を使う
6. 実行後に `plan.md` と関連ドキュメントを更新する
7. 1 に戻る

進捗記録のルール:

- 開始時: `plan.md` を `[ ] -> [~]`
- 完了時: `[~] -> [x]`
- コミット後: 必要なら `[x] -> [x] <commit-hash>`
- 方針変更時: `spec.md` / `tech-stack.md` / 関連ドキュメントを同ターンで更新する

## 4. Terminal で使う補助コマンド

通常の開発導線は `/track:*` で進めればよい。以下は補助用の Terminal コマンド。

用語:

- `tools` イメージ: `fmt` / `clippy` / `test` / `ci` などの開発ツールを実行するためのコンテナイメージ
- `app` イメージ: ローカル開発用にアプリケーション本体を起動するためのコンテナイメージ

### 4.1 セットアップとローカル実行

```bash
cargo make build-tools  # tools イメージをビルド
cargo make build-dev    # app イメージを事前ビルド（任意）
cargo make up           # 開発用 compose サービスを起動
cargo make logs         # app ログを表示
cargo make down         # 開発用 compose サービスを停止
```

`cargo make takt-*` を実行する場合は `tools-daemon` を起動したままで構わない。
`cargo make takt-*` タスクは `TAKT_SESSION=1` を設定して takt を起動するため、
ネストした Claude Code セッション内では `.claude/hooks/lint-on-save.py` が自動的にスキップされる。
`tools-daemon` が動いていれば TDD ループ中に `cargo make test-exec` / `cargo make test-one-exec <name>` /
`cargo make clippy-exec` / `cargo make fmt-exec` / `cargo make check-exec` /
`cargo make machete-exec` / `cargo make deny-exec` / `cargo make llvm-cov-exec` が使えて、
コンテナ起動オーバーヘッドなしに高速なフィードバックが得られる。
一方で `cargo make ci` / `cargo make deny` / `cargo make verify-*` は再現性優先で `run --rm` を維持する。

### 4.2 直接確認したい時の品質コマンド

```bash
cargo make fmt               # フォーマットを適用
cargo make clippy            # 静的解析を実行
cargo make test              # テストを実行
cargo make ci                # 標準CIチェックを一括実行
cargo make check-layers      # 層依存ルール違反を検査
cargo make verify-arch-docs  # アーキテクチャ文書整合を検査
cargo make verify-plan-progress  # plan.md 進捗記法を検査
cargo make verify-latest-track  # 最新トラックの spec.md / plan.md 非空確認
cargo make verify-orchestra  # フック・権限・エージェント設定を検査
```

### 4.3 `bacon` を使う場合

- `bacon` は補助的な Terminal ツール
- 通常の `/track:*` 導線には含めない
- ローカルで継続的に確認したい時だけ使う

```bash
cargo make bacon       # 保存に追従して継続チェック
cargo make bacon-test  # テスト寄りの継続チェック
```

### 4.4 外部の長文ガイドを導入する場合

著作権とコンテキスト消費の両方に配慮するため、外部ガイドは git に本文を含めず、
索引だけを管理し、必要な本文だけをローカルキャッシュへ取得する。

運用方針の参照先:

- `docs/EXTERNAL_GUIDES.md`
- `docs/external-guides.json`

```bash
cargo make guides-setup                 # 導入フローを表示
cargo make guides-list                  # 利用可能な外部ガイドを一覧表示
cargo make guides-usage                 # 最小コンテキスト参照ルールを表示
cargo make guides-fetch <guide-id>      # 必要なガイドだけローカルに取得
```

新しい外部ガイドを索引へ追加する時は、Claude Code から `/guide:add` を使う。
このコマンドは不足している項目だけを質問し、`docs/external-guides.json` への登録内容を確認してから反映する。

運用ルール:

- まず `guides-list` の要約とトリガー語だけを見る
- 要約で足りない時だけローカルキャッシュ済み本文を読む
- 原文は `.cache/external-guides/` に保存され、git 管理しない
- プロジェクト固有の判断は原文を転載せず、`track/` や設計文書に要約して残す

実装・設計フローへの反映:

- DB やセキュリティなどの深い設計判断が必要な時は、まず外部ガイド索引を確認する
- 採用した判断は `track/tech-stack.md`、`spec.md`、`plan.md`、`.claude/docs/DESIGN.md` のいずれかへ反映する

## 5. Orchestra運用モード

ユーザーは通常 `/track:*` を使えばよい。以下はその内部で使われる仕組みの整理。

### 5.1 内部的な実行レイヤ

- `/track:plan`:
  - 要件整理、コードベース理解、技術調査、設計、計画作成を行う
- `/track:full-cycle`:
  - 主に `takt full-cycle` を使う自律実行
- `/track:implement`:
  - 主に Agent Teams を使う対話型実装
- `/track:review`:
  - レビュー観点に応じて Agent Teams や品質チェックを使う
- `/track:ci` / `/track:commit`:
  - `cargo make ci` / `cargo make commit` を実行する

### 5.2 内部的な委譲ルール

- Claude Code（メイン）:
  - ユーザー対話、タスク分解、最終統合、差分反映
- Codex:
  - 難易度の高いRust実装、設計相談、コンパイルエラー解析
- Gemini:
  - 最新バージョン調査、外部ライブラリ調査、広範囲分析
- Agent Teams（サブエージェント）:
  - 並列実装（`/track:implement`）・並列レビュー（`/track:review`）
  - ユーザーが途中で判断を挟む対話型実装

### 5.3 実務上の使い分け

1. まず `/track:*` で依頼する
2. 実装をまとめて進めたい時は `/track:full-cycle`
3. 実装途中でも判断を挟みたい時は `/track:implement`
4. 技術調査や難実装は内部で Codex / Gemini に委譲される
5. 最終的な整合確認とコミット導線は `/track:ci` と `/track:commit` で統一する

## 6. アーキテクチャを変更したい場合

1. `/architecture-customizer` で変更方針を決める
2. Claude Code が Workspace構成・依存ルール・ドキュメントを同時に更新する
3. Claude Code が内部で `cargo make check-layers` と `cargo make verify-arch-docs` を実行し、整合性を確認する

## 7. AIへの依頼方法

通常は、`/track:*` コマンドを起点に依頼すればよい。
自由文で依頼する場合も、最初から情報を完全に整理して渡す必要はない。
Claude Code が必要に応じて次の観点を対話で確認し、要件を整理する。

- 目的
- 制約
- 受け入れ条件
- 影響範囲
- 優先度

基本的な呼び出し方:

- 新しい作業を始める: `/track:new <feature>`
- 計画を作る: `/track:plan <feature>`
- 自律的に実装を進める: `/track:full-cycle <task>`
- 対話しながら実装する: `/track:implement`
- レビューする: `/track:review`
- 状況を確認する: `/track:status`

依頼例:

- `/track:new user-auth`
- `/track:plan user-auth`
- `/track:full-cycle "login endpoint with JWT validation"`
- `/track:status`

自由文の依頼例:

- 「認証機能を追加したい。どの `/track:*` コマンドから始めるべきか教えて」
- 「注文検索APIを改善したい。必要なら計画から進めて」
- 「この設計で進めてよいか確認したい」

分かる範囲だけ先に伝えればよく、不足情報は Claude Code が質問して補完する。

## 8. 運用ルール（重要）

1. 新しい作業は必ずトラックとして開始する。
   `spec.md` と `plan.md` を持たない作業をそのまま実装しない。
2. 実装前に `track/tech-stack.md` の `TODO:` を解消する。
   技術選定が未確定のまま進めない。
3. 進捗と設計を同時に更新する。
   `plan.md` は `[ ]`, `[~]`, `[x]`, `[x] <7hex>` の記法に従い、方針変更時は関連ドキュメントも同じターンで更新する。
4. 品質確認とコミットは `/track:*` 経由で行う。
   コミット前は `/track:ci`、コミット時は `/track:commit <message>` を使う。
5. `git add` / `git commit` や `*-local` タスクを直接使わない。
   通常は Claude Code から実行し、必要な検証は内部の `cargo make` に委ねる。
6. トラック更新と補助文書の整合を保つ。
   takt 実行ログとの対応は `TAKT_TRACK_TRACEABILITY.md`、補助文書の配置は `docs/README.md` に従う。
