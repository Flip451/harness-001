---
description: Show current track progress from track/tracks.md and latest plan state.
---

Report current progress for the track workflow.

Execution rules:
- Read `track/tracks.md`.
- If any track exists, identify the latest active track directory under `track/tracks/`.
- Read the latest track's `spec.md` and `plan.md` (if present).
- Summarize:
  - active tracks
  - latest track id/name
  - task state counts in `plan.md` (`[ ]`, `[~]`, `[x]`)
  - next recommended action

Output format:
1. Track summary
2. Latest track status
3. Recommended next command
