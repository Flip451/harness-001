---
description: Run review for current track implementation.
---

Canonical command for review in the track workflow.

Arguments:
- Use `$ARGUMENTS` as optional review scope (files/modules/concerns).

Execution:
- Run review workflow for current track implementation.
- Prefer parallel review style when applicable.

Behavior:
- After execution, summarize:
  1. Major findings (if any)
  2. Required fixes
  3. Merge/commit readiness
