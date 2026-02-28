---
description: Stage review is complete and create a guarded commit.
---

Canonical command for final commit in the track workflow.

Arguments:
- Use `$ARGUMENTS` as the commit message.
- If empty, ask for a commit message and stop.

Execution:
- Run:
  `cargo make commit "$ARGUMENTS"`

Behavior:
- This command relies on guarded commit flow (`ci` + commit).
- After execution, summarize:
  1. Commit result
  2. Commit message used
  3. Next recommended action
