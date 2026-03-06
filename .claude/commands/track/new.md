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
- Create `spec.md`, `plan.md`, and `verification.md` in the new track directory.
- Create `metadata.json` in the new track directory with at least:
  - `id`
  - `title`
  - `status` (`planned` on creation)
  - `created_at`
  - `updated_at`
- `metadata.json.id` must exactly match the created track directory name.
- Initialize `spec.md` with feature goal, scope, constraints, and acceptance criteria sections.
- Initialize `plan.md` with a task checklist using track state format: `[ ]`, `[~]`, `[x]`, `[x] <7hex>`.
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
