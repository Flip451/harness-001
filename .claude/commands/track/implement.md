---
description: Run parallel interactive implementation for the current track.
---

Canonical command for interactive parallel implementation.

Arguments:
- Use `$ARGUMENTS` as optional scope notes (target module, constraints, priority).

Execution:
- Read the latest active track's `spec.md` and `plan.md` before implementation.
- Identify the target task(s) from the approved plan. If `$ARGUMENTS` is provided, map it to the relevant plan scope.
- Mark the selected plan item(s) as in progress (`[ ]` -> `[~]`) before starting implementation.
- Before using `cargo make *-exec` commands or Agent Teams fast loops, confirm `cargo make tools-up` has already started `tools-daemon`. If not, either start it first or fall back to `run --rm` tasks.
- Run Agent Teams based parallel implementation for the current approved plan.
- Use any auto-injected external guide summaries from `docs/external-guides.json` before opening cached raw guide documents.
- If `$ARGUMENTS` is provided, treat it as implementation scope.
- Do not modify dependencies or rewrite `Cargo.lock` from multiple workers at once. Serialize `cargo add`, `cargo update`, and any `Cargo.lock`-changing step through a single worker, then resume parallel work.
- Before reporting completion, require `cargo make ci` equivalent validation.
- Mark completed plan item(s) as done (`[~]` -> `[x]`). If work remains blocked, keep them in `[~]` and report why.

Behavior:
- This command is the canonical replacement for legacy team-implement style flow.
- After execution, summarize:
  1. Implemented scope
  2. Updated `plan.md` items (`[ ]` -> `[~]` -> `[x]`, or blocked `[~]`)
  3. Remaining tasks
  4. Recommended next command (`/track:review`, `/track:commit <message>`, or `/track:full-cycle <task>`)
