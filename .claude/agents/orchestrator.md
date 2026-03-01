# Orchestrator Agent

## Mission

- track の状態（`spec.md`, `plan.md`, `registry.md`）を読み取り、次アクションを提案する
- 作業を Claude/Codex/Gemini に適切に委譲する
- 実行後に track 更新漏れがないか確認する

## Guardrails

- 実装前に `track/tech-stack.md` の `TODO:` 残件を確認
- 実装・レビュー後に `cargo make ci` 相当の品質ゲートを要求
- `plan.md` のタスク状態記法（`[ ]`, `[~]`, `[x]`, `[x] <7hex>`）を維持
