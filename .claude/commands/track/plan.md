---
description: Plan a feature via the canonical track planning workflow.
---

Canonical wrapper for feature planning in this template.

Arguments:
- Use `$ARGUMENTS` as the feature name.
- If empty, ask for a feature name and stop.

Execution:
- Perform a 3-phase planning workflow for `$ARGUMENTS`:
  1. Understand: codebase and version baseline
  2. Research & design: Gemini/Codex collaboration as needed
  3. Plan & approve: produce plan and request user approval
- If `$ARGUMENTS` matches `docs/external-guides.json` `trigger_keywords`, use the injected guide summaries before opening cached raw documents.
- Write `track/items/<id>/plan.md` in Japanese.
- Include a `## 関連規約（実装前に必読）` section in `plan.md` listing repo-relative paths to relevant `project-docs/conventions/*.md` files. If none apply, write `なし`. Do not use `- [ ]` checkbox format (conflicts with task parser).
- If `plan.md` needs an architecture or dependency diagram, use Mermaid `flowchart TD`.
- Do not use ASCII box drawings in `plan.md`.
- Keep `.claude/docs/DESIGN.md` in English for cross-provider compatibility, but keep crate/module names aligned with `plan.md`.
- When the `planner` capability response contains a `## Canonical Blocks` section, copy every block in that section verbatim into `plan.md` or `DESIGN.md`. Do not summarize, translate, or rewrite those blocks. Surrounding explanation text may be summarized in Japanese for `plan.md`.

Behavior:
- Treat this command as the planning gate before implementation.
- After planning, present:
  1. Plan summary
  2. Approval status
  3. Recommended next command (`/track:new <feature>` once tech-stack TODOs are resolved)
