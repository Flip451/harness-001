---
description: Initialize the local track workflow foundation.
---

Run track workflow setup for this repository.

Execution rules:
- Verify that `python3` is available because Claude hooks and external guide tasks depend on it.
- Read `track/workflow.md`, `track/tech-stack.md`, `track/product.md`, `track/product-guidelines.md`.
- Read `docs/EXTERNAL_GUIDES.md` and `docs/external-guides.json`.
- Ensure `track/registry.md` exists; if missing, create it with a minimal template list section.
- Confirm required top-level docs exist (`CLAUDE.md`, `.claude/docs/WORKFLOW.md`, `.claude/docs/DESIGN.md`).
- Do not start implementation work in this command.
- Summarize what was initialized and what TODO items must be filled next.

Output format:
1. Setup status (done / already initialized)
2. Commands checked or executed
3. Files checked or created
4. Next required user actions (especially unresolved `TODO:` in `track/tech-stack.md`)
