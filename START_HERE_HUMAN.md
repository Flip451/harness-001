# START HERE (Human)

このファイルは「人間が最初に読む運用導線」です。  
AI が強く自動化されているため、先に責務境界と禁止操作を確認してください。

## 1. 最短オンボーディング

1. `DEVELOPER_AI_WORKFLOW.md` の 0 章を読む
2. `track/workflow.md` の Guiding Principles と Task Workflow を読む
3. `TAKT_TRACK_TRACEABILITY.md` の state transition ルールを読む
4. 初回は `cargo make build-tools` を実行し、その後 `/track:setup` を実行する

## 2. 人間と AI の責務境界

- 人間が決めること:
  - スコープ、優先順位、受け入れ条件
  - 計画承認（`/track:plan` 後）
  - 最終コミット可否（`/track:commit` 前）
- AI が担当すること:
  - `/track:*` フロー内の実装、検証、ドキュメント更新
  - takt 実行時の movement 遷移と profile-aware 実行

## 3. 必須レビュー・承認ポイント

1. `/track:plan <feature>` 後
   - `track/items/<id>/spec.md` と `plan.md` を人間が承認してから実装へ進む
2. `/track:review` または `cargo make ci` 完了後
   - 重大指摘がないこと、`verification.md` が更新されていることを確認する
3. `/track:commit <message>` 前
   - 差分、検証結果、必要な note を確認してから実行する

## 4. 人間が手動編集しないファイル（原則）

次は AI/ツールの状態ファイル・生成物です。原則として人間は直接編集しません。

- `.takt/tasks.yaml`
- `.takt/session-state.json`
- `.takt/persona_sessions.json`
- `.takt/runtime/personas/*.md`
- `.takt/last-failure.log`
- `.takt/debug-report.md`
- `.takt/pending-note.md`

例外:
- 障害復旧で緊急に編集する場合は、理由を `verification.md` に残す
- 復旧後に `cargo make takt-render-personas` 等で再生成し整合を戻す

## 5. 安全運用ルール

- profile-aware な takt 実行は wrapper (`cargo make takt-*`) を使う
- 直接 `git add` / `git commit` は使わず、`/track:commit` か `cargo make commit` を使う
- `cargo make ci` が落ちた状態でコミットしない
