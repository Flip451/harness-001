---
description: Create a new track with spec/plan skeleton.
---

Create a new track from the provided feature name.

Arguments:
- Use `$ARGUMENTS` as the feature name. If empty, ask for a feature name and stop.

Execution rules:
- Create a new directory under `track/items/` using a safe slug and timestamp/id as needed to avoid collisions.
- Create `spec.md` and `plan.md` in the new track directory.
- Initialize `spec.md` with feature goal, scope, constraints, and acceptance criteria sections.
- Initialize `plan.md` with a task checklist using track state format: `[ ]`, `[~]`, `[x]`, `[x] <7hex>`.
- Update `track/registry.md`:
  - add or refresh the active track row
  - set `Current Focus`
  - refresh `Last updated`
- Do not implement code in this command.

Output format:
1. Created track id/path
2. Created/updated files
3. Suggested next command (`/track:plan <feature>`)
