# Takt / Track Traceability Rules

この文書は、takt 実行ログと `track/items/<id>/plan.md` 更新の対応ルールを固定するための基準です。

## 1. 役割分担（固定）

- `track`:
  - 仕様 (`spec.md`)・進捗状態の真実の源泉
  - **`metadata.json` が SSoT（Single Source of Truth）**: タスク状態・トラックステータスは `metadata.json` で管理する
  - `plan.md` は `metadata.json` から `render_plan()` で生成される **読み取り専用ビュー**（直接編集禁止）
- `takt`:
  - 実行手順のガードレール（piece/movement による進行制御）
- `Makefile/CI`:
  - 強制品質ゲートの最終判定

## 2. 対応付けルール

`metadata.json` がタスク状態の SSoT。状態遷移は `scripts/track_state_machine.py` の API（`transition_task()`, `add_task()`, `set_track_override()`）を経由する。

1. takt で実装を開始したら、`transition_task(track_dir, task_id, "in_progress")` で状態を更新する
2. 完了したタスクは `transition_task(track_dir, task_id, "done", commit_hash=hash)` で更新する
3. 不要になったタスクは `transition_task(track_dir, task_id, "skipped")` でスキップする（`plan.md` では `[-]`）
4. `plan.md` は `render_plan()` で再生成する（直接編集しない）
5. takt 実行中に仕様変更が必要になった場合、`spec.md` と `metadata.json` を同ターンで更新し、`plan.md` を再生成する
6. `commit` 前に `verify-plan-progress` が `plan.md` と `metadata.json` の同期を検証する
7. トラック全体のステータスはタスク状態から自動導出される（`effective_track_status()`）。`done` と `skipped` はどちらも「解決済み」として扱われ、全タスクが解決済みならトラックは `done` になる
8. ブロック・キャンセルには `set_track_override()` を使う
9. `commit` 前に最新トラックの `spec.md` / `plan.md` / `verification.md` が `metadata.json.updated_at` 基準で選ばれ、placeholder なしで埋まっていることを確認する
10. ユーザー向けのコミットは `/track:commit <message>` を使う（直接 `git commit` は禁止）。terminal 直実行時のみ低レベル代替として `cargo make commit` を使ってよい

この文書は state transition と検証ルールだけを扱う。
日常の作業手順と品質ゲートの全体像は `track/workflow.md` を参照する。

## 3. 強制ポイント

- `cargo make ci` が実行するゲート（`ci-local` 経由）:
  - `fmt-check-local` — Rust formatter の差分検知
  - `clippy-local` — warnings deny の静的解析
  - `test-local` — nextest によるテスト実行
  - `test-doc-local` — doctest の実行
  - `deny-local` — 禁止依存 / ライセンス検証
  - `scripts-selftest-local` — verify script 回帰テスト
  - `hooks-selftest-local` — Claude hook 回帰テスト
  - `check-layers-local` — 層依存ルール検証（推移依存を含む）
  - `verify-arch-docs-local` — アーキテクチャ文書整合検証
  - `verify-plan-progress-local` — plan.md と metadata.json の同期検証
  - `verify-track-metadata-local` — metadata.json スキーマ・タスクグラフ・ステータス整合検証
  - `verify-tech-stack-local` — tech-stack.md の blocking `TODO:` 検証
  - `verify-track-registry-local` — registry.md と metadata.json の同期検証
  - `verify-orchestra-local` — hooks・権限・agent定義検証
  - `verify-latest-track-local` — 最新トラックの spec.md / plan.md / verification.md 完成度確認
- `/track:commit <message>` = 推奨経路。必要なら pending-note の適用まで行う
- `cargo make commit` = `cargo make ci` + `git commit` の低レベル代替（追加の独立ゲートなし、note 自動適用なし）
- exact automation wrapper:
  - `cargo make add-all` = worktree 全体を stage（`.takt/pending-*` の transient file は除外）
  - `cargo make commit-pending-message` = `.takt/pending-commit-message.txt` を commit message に使い、成功後に削除
  - `cargo make note-pending` = `.takt/pending-note.md` を git note に適用し、成功後に削除
  - `cargo make track-commit-message` = `tmp/track-commit/commit-message.txt` を commit message に使い、成功後に削除
  - `cargo make track-note` = `tmp/track-commit/note.md` を git note に適用し、成功後に削除
- `cargo make machete` = 依存整理時の補助監査。標準 `ci` には含めない

## 4. Interactive Implementation Contract

`/track:implement` でも、`/track:full-cycle` と同じ状態遷移を維持する。

1. 実装開始時に `transition_task(track_dir, task_id, "in_progress")` で状態を更新する
2. 実装完了時に `transition_task(track_dir, task_id, "done", commit_hash=hash)` で更新する
3. ブロック時は `in_progress` を維持し、理由を明記する
4. 完了報告には更新した `metadata.json` のタスク項目を含める
5. `plan.md` は `render_plan()` で再生成する
6. 完了扱いにする前に `cargo make ci` 相当の品質ゲートを通す

## 5. `track/registry.md` Update Rules

| Trigger | Required updates |
| ------- | ---------------- |
| `/track:new <feature>` | Add or refresh the active track row, set `Current Focus`, set `Next recommended command` to `/track:plan <feature>`, update `Last updated` |
| `/track:plan <feature>` approved | Keep the track as current focus, set `Next recommended command` to `/track:full-cycle <task>` or `/track:implement`, update `Last updated` |
| `/track:commit <message>` | Refresh the registry status/result for the current track, move finished work to `Completed Tracks` when appropriate, update `Last updated` |
| `/track:archive <id>` | Set track status to `archived`, move from Completed to `Archived Tracks`, update `Last updated`. Only resolved tracks (all tasks `done` or `skipped`) can be archived |

## 6. Git Notes (実装トレーサビリティ補完)

takt の全ピース（`full-cycle`, `spec-to-impl`, `impl-review`, `tdd-cycle`）は
最終ステップで `note-writer` ペルソナが `.takt/pending-note.md` を生成する。

`/track:commit` フローでは、pending-note.md が存在すればその内容を git note として付与する。

`cargo make commit` を terminal から直接実行した場合は、必要に応じて後続で `cargo make note ...` を実行する：

```bash
cargo make note "$(cat .takt/pending-note.md)"   # from takt output (preferred)
cargo make note "note text here"                 # inline text
cargo make note-pending                          # apply .takt/pending-note.md and delete it
```

`cargo make note` は `git notes add -f -m "$CARGO_MAKE_TASK_ARGS" HEAD` を使って text をそのまま渡す。
そのため、inline text でも `$(cat .takt/pending-note.md)` 経由でも同じ経路で適用される。
自動化フローでは `.takt/pending-commit-message.txt` を作成して `cargo make commit-pending-message` を使ってよい。
`/track:commit` の非-takt 経路では `tmp/track-commit/commit-message.txt` / `tmp/track-commit/note.md` を scratch file として使う。

note は `track/workflow.md` の「Git Notes」セクションに定義したフォーマットに従う。

## 7. 参照コマンド

```bash
# Direct piece execution
cargo make takt-full-cycle "task summary"
cargo make takt-spec-to-impl "task summary"
cargo make takt-impl-review "review scope"
cargo make takt-tdd-cycle "target scope"

# Queue-based execution
cargo make takt-add "task summary"
cargo make takt-run

# Traceability / consistency checks
cargo make ci
cargo make verify-plan-progress
cargo make verify-latest-track

# Git notes
cargo make note "$(cat .takt/pending-note.md)"  # from takt output (preferred)
cargo make note "note text here"                # inline text
cargo make note-pending                         # apply .takt/pending-note.md and delete it
cargo make track-note                           # apply tmp/track-commit/note.md and delete it
git notes show HEAD
git notes list
```

`cargo make takt-add` は active profile snapshot を task entry に保存する。
`cargo make takt-run` はその snapshot で host/provider を再現し、pending task に複数 snapshot が
混在している場合は provider drift を避けるため abort する。
