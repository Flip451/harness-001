# Developer + AI Workflow Guide

この文書は、このテンプレートを使う開発者向けに、AIとの進め方を開始から運用まで一つにまとめたものです。

## 1. 目的

- 仕様駆動で実装を進める
- レイヤー構成とドキュメント整合を維持する
- ローカル開発は `docker compose` を前提に統一する

## 2. 役割分担

- 開発者:
  - 要件・優先度・受け入れ条件を決める
  - AIの提案を承認/修正する
  - 最終判断（設計・スコープ・リリース可否）を行う
- AI:
  - 仕様から計画、実装、検証、ドキュメント更新までを実行する
  - タスク実行前に必要な前提や影響を明示する
  - 変更後に整合チェックを実行する

## 3. プロジェクト開始時の流れ

1. `conductor/tech-stack.md` の `TODO:` を開発者とAIで埋める
2. Gemini CLI で Rust/toolchain/主要クレートの最新版を調査する
3. 調査結果を `.claude/docs/research/version-baseline-YYYY-MM-DD.md` に保存する
4. 調査結果を `Cargo.toml` / `Dockerfile` / 関連ドキュメントへ反映する
5. 開発者が合意したら実装フェーズへ進む

補足:
- Rust Edition は `2024` 前提
- `docker compose` 利用を前提とする

## 4. 日常開発ループ（ローカル）

### 4.1 初回セットアップ

```bash
cargo make build-tools
cargo make build-dev   # 任意: appイメージの事前ビルド
```

### 4.2 開発実行（標準導線）

```bash
cargo make up
cargo make logs
```

停止:

```bash
cargo make down
```

補足:
- `tools` は常駐させず、`docker compose run --rm ...` で使い捨て利用する

### 4.3 セッション運用ループ（推奨）

想定する基本ループは以下です。

1. Claude Code を起動する
2. Claude Code に「現在の進捗確認」を依頼する
3. Claude Code が conductor 情報（`tracks.md`, `tracks/<id>/spec.md`, `plan.md`）を読み、現状を報告する
4. Claude Code が次アクション候補を提案する
5. 開発者が候補を選択、または別案を提示する
6. Claude Code が takt のガードレール（必要な piece 実行）を適用して実行する
7. 必要に応じて 7.2 の委譲ルールで Orchestra（Codex/Gemini）を使う
8. 実行後、進捗を conductor に記録する（`plan.md` の状態更新、関連ドキュメント同期）
9. 2 に戻る

進捗記録の最小ルール:
- タスク開始時: `plan.md` を `[ ] -> [~]`
- 完了時: `[~] -> [x] <commit-hash>`
- 方針変更時: `spec.md` / `tech-stack.md` / 関連ドキュメントを同ターンで更新

## 5. 仕様駆動の実装フロー

1. 仕様作成:
   - `/conductor:newTrack <name>` で `spec.md` を作る
2. 計画:
   - `/startproject <feature>` または `plan.md` をAIと作成する
3. 実装:
   - TDD（Red → Green → Refactor）で進める
   - 層依存ルールを維持する
4. 検証:
   - `cargo make ci`
   - `cargo make check-layers`
   - `cargo make verify-arch-docs`
   - `cargo make verify-conductor`
   - `cargo make verify-orchestra`
5. コミット:
   - `cargo make commit`
   - 直接 `git commit` は使用しない（Claude Code の権限設定で禁止）

## 6. 品質チェックコマンド（AIがよく使う）

```bash
cargo make fmt
cargo make fmt-check
cargo make clippy
cargo make test
cargo make deny
cargo make machete
cargo make check-layers
cargo make verify-arch-docs
cargo make verify-conductor
cargo make verify-orchestra
cargo make verify-latest-track
cargo make ci
```

## 7. Orchestra運用モード

このテンプレートでは、必要に応じて Claude Code Orchestra と takt を組み合わせて運用します。

### 7.1 takt 実行ポイント

- 仕様から実装まで一気に進める時:

```bash
cargo make takt-full-cycle "実行したいタスク内容"
```

- 仕様から実装まで（レビューは別で実施）:

```bash
cargo make takt-spec-to-impl "実行したいタスク内容"
```

- 実装後レビューを集中的に回す時:

```bash
cargo make takt-impl-review "レビュー対象/観点"
```

- 単機能のTDDサイクルを回す時:

```bash
cargo make takt-tdd-cycle "対象関数やモジュール"
```

- キュー運用（対話的にpiece選択して順次実行）:

```bash
cargo make takt-add "実行したいタスク内容"
cargo make takt-run
```

### 7.2 委譲ルール（誰に何を任せるか）

- Claude Code（メイン）:
  - ユーザー対話、タスク分解、最終統合、差分反映
- Codex:
  - 難易度の高いRust実装、設計相談、コンパイルエラー解析
- Gemini:
  - 最新バージョン調査、外部ライブラリ調査、広範囲分析

### 7.3 実務上の使い分け

1. 仕様確定と受け入れ条件の明確化は Claude Code が主導
2. 難所（所有権・ライフタイム・トレイト境界）は Codex に委譲
3. 技術選定やバージョン更新判断は Gemini の調査結果を根拠化
4. 最終的なファイル編集・整合確認・CI導線は Claude Code が完了させる

## 8. bacon の位置づけ

- `bacon` は `dev` ステージ（`app`）向け
- 常駐開発時のログ確認は `cargo make up` + `cargo make logs` を標準とする
- 必要なら単体で:

```bash
cargo make bacon
cargo make bacon-test
```

## 9. アーキテクチャを変更したい場合

1. `/architecture-customizer` で変更方針を決める
2. Workspace構成・依存ルール・ドキュメントを同時に更新する
3. `cargo make check-layers` と `cargo make verify-arch-docs` を通す

## 10. 開発者がAIへ依頼する時のテンプレート

```text
目的:
制約:
受け入れ条件:
影響範囲:
優先度:
```

短い依頼でもよいですが、上記を埋めるとAIの提案精度が上がります。

## 11. 運用ルール（重要）

- 実装前に `conductor/tech-stack.md` の `TODO:` を解消する
- 変更したら関連ドキュメントも同じターンで更新する
- CI相当チェックが通っていない状態でコミットしない
- takt 実行ログと conductor 更新の対応ルールは `TAKT_CONDUCTOR_TRACEABILITY.md` に従う
- 補助文書は `docs/README.md` の区分に従って配置する
