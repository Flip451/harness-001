---
description: Add a new project convention document and update the conventions index.
---

Create a new document under `project-docs/conventions/` and keep the conventions index in sync.

Execution rules:
- First read `project-docs/conventions/README.md`.
- Ask only for missing values. Minimum required input is the convention name.
- If the user gives a free-form title or non-ASCII name, suggest and confirm an ASCII kebab-case slug separately.
- Suggest a concise title and one-line purpose summary if the user did not provide them.
- Prefer `python3 scripts/convention_docs.py add <name> --slug <slug> --title <title> --summary <summary>` when a separate slug is needed.
- After creation, run:
  - `python3 scripts/convention_docs.py verify-index`
  - `cargo make verify-arch-docs`
- If the new convention changes user-facing workflow guidance, update:
  - `CLAUDE.md`
  - `DEVELOPER_AI_WORKFLOW.md`
  - `.codex/instructions.md`
  only when actually needed.

Output format:
1. Added file
2. README index update
3. Validation results
4. Next suggested step
