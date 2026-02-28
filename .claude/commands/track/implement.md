---
description: Run parallel interactive implementation for the current track.
---

Canonical command for interactive parallel implementation.

Arguments:
- Use `$ARGUMENTS` as optional scope notes (target module, constraints, priority).

Execution:
- Run Agent Teams based parallel implementation for the current approved plan.
- If `$ARGUMENTS` is provided, treat it as implementation scope.

Behavior:
- This command is the canonical replacement for legacy team-implement style flow.
- After execution, summarize:
  1. Implemented scope
  2. Remaining tasks
  3. Recommended next command (`/track:review` or `/track:full-cycle <task>`)
