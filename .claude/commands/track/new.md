---
description: Create a new track with spec/plan skeleton.
---

Create a new track from the provided feature name.

Arguments:
- Use `$ARGUMENTS` as the feature name. If empty, ask for a feature name and stop.

Execution rules:
- Use this only after `/track:plan <feature>` has finished and `track/tech-stack.md` blocking `TODO:` entries are resolved.
- Remind the user that unresolved tech-stack `TODO:` will fail CI.
- Create a new directory under `track/items/` using a safe slug and timestamp/id as needed to avoid collisions.
- Create `spec.md`, `verification.md`, and `metadata.json` in the new track directory.
- Create `metadata.json` (SSoT) with schema_version 2 and all required fields:
  - `schema_version`: 2
  - `id` (must exactly match the created track directory name)
  - `title`
  - `status`: `"planned"`
  - `created_at` (ISO 8601)
  - `updated_at` (ISO 8601)
  - `tasks`: array of task objects (`{id, description, status, commit_hash}`)
  - `plan`: `{summary, sections}` where sections reference task IDs
- Generate `plan.md` from `metadata.json` via `scripts/track_markdown.py` `render_plan()`. Do NOT write `plan.md` directly — it is a read-only view rendered from metadata.json.
- Initialize `spec.md` with feature goal, scope, constraints, and acceptance criteria sections.
- Initialize `verification.md` with sections for:
  - scope verified
  - manual verification steps
  - result / open issues
  - verified_at
- Update `track/registry.md`:
  - add or refresh the active track row
  - set `Current Focus`
  - refresh `Last updated`
- Do not implement code in this command.

Output format:
1. Created track id/path
2. Created/updated files
3. Suggested next command (`/track:full-cycle <task>` or `/track:implement`)
