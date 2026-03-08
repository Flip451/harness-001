---
name: codex-system
description: |
  Use this skill whenever the user needs deep Rust reasoning — whether asked casually or
  formally, in Japanese or English. Trigger for: Rust compiler errors (E0382, E0505, E0507
  etc. or "コンパイル通らない"), ownership/borrowing/lifetime questions ("moved value", "所有権",
  clone vs borrow), trait design or review ("トレイト設計", Repository pattern, method signatures,
  return types), Rust architecture planning (domain layer, usecase layer, hexagonal/DDD,
  Command/Query patterns), and implementation planning for Rust features ("実装計画", "設計したい").
  Also trigger when the active profile assigns planner/reviewer/debugger/implementer roles
  to Codex. Do NOT trigger for simple Cargo.toml edits, cargo fmt/clippy fixes, test assertion
  updates, dependency version lookups, or non-Rust tasks.
metadata:
  short-description: Consult Codex for Rust design & complex tasks
---

# /codex-system — Codex CLI Consultation Skill

Skill for using Codex CLI as a specialist provider.

Check `.claude/agent-profiles.json` first. Use this skill only when the target capability is assigned to Codex.

## When to Use

- Rust trait/architecture design
- Ownership and lifetime planning
- Compiler error diagnosis (E-codes)
- Implementation planning (TDD-friendly)
- Complex Rust code review
- When `planner` / `reviewer` / `debugger` / `implementer` capability is assigned to Codex

## Usage Patterns

### Architecture Design

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Design Rust architecture for: {feature description}

Current context:
- Architecture pattern: Hexagonal (Ports & Adapters)
- Async runtime: Tokio
- Error handling: thiserror

Provide:
1. Trait definitions (ports) with method signatures
2. Adapter structure (infra layer)
3. Ownership model (Arc<dyn Trait>, owned types)
4. Error type hierarchy
5. Module layout
" 2>/dev/null
```

### Ownership/Lifetime Design

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Design the ownership model for:

{struct or function description}

Context: {how it's used, what it holds}

Provide:
1. Recommended ownership approach (owned vs borrowed vs Arc/Rc)
2. Lifetime annotations if needed
3. Alternative designs with trade-offs
4. Potential pitfalls
" 2>/dev/null
```

### Compiler Error Diagnosis

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Diagnose this Rust compiler error:

Error code: {E0XXX}
Full error:
{paste full error message}

Relevant code:
{paste code snippet}

Analyze root cause (ownership/borrow/lifetime/trait bounds)
and suggest a fix that preserves the intended semantics.
" 2>/dev/null
```

### Implementation Planning

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Create a TDD implementation plan for: {feature}

Requirements: {list of requirements}
Constraints: {crates to use, architecture patterns}

Output:
1. Step-by-step plan (domain types → traits → tests → impl → integration)
2. Key design decisions with rationale
3. Potential challenges and mitigations
" 2>/dev/null
```

### Code Review

Git diff can be large and contain special characters — use the file-based briefing pattern
(see below) to avoid shell escaping issues.

```bash
# 1. Write diff to briefing file
git diff HEAD > tmp/codex-briefing.md

# 2. Run Codex with file reference
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Read tmp/codex-briefing.md and review this Rust implementation.

Check for:
1. Ownership/lifetime correctness
2. Idiomatic Rust patterns
3. Error handling completeness
4. Missing test cases
5. Performance issues (unnecessary clones, allocations)
6. Security concerns (unwrap, panic, unsafe)
" 2>/dev/null

# 3. Delete briefing file
rm tmp/codex-briefing.md
```

## File-Based Briefing Pattern

Prefer writing content to a file over inline embedding when:

| Situation | Reason |
|-----------|--------|
| Diff or error log is long | Shell escaping (quotes, special chars) can break the command |
| Passing full `spec.md` / `plan.md` | Inline embedding risks truncation errors |
| Combining content from multiple files | Heredocs become unwieldy |

`read-only` sandbox can still read existing files — the file-based approach works without relaxing sandbox constraints.

### Steps

1. **Write the briefing file** (Claude Code uses the Write tool)

   ```
   tmp/codex-briefing.md
   ```

2. **Run Codex with a file reference**

   ```bash
   codex exec --model gpt-5.3-codex --sandbox read-only --full-auto \
     "Read tmp/codex-briefing.md and perform the task described there." 2>/dev/null
   ```

3. **Delete the briefing file** (Claude Code uses Bash tool)

   ```bash
   rm tmp/codex-briefing.md
   ```

### Briefing File Template

```markdown
# Task

{task type: Architecture Design / Code Review / Compiler Error Diagnosis / etc.}

## Context

{feature name, relevant spec excerpt, architecture constraints}

## Input

{diff, error message, code snippet — verbatim}

## Output Required

{numbered list of what Codex should return}
```

Short queries (1–2 paragraphs) are fine as inline prompts.
Use this file-based pattern when content is long or contains special characters.

## Output Format

Codex will return structured output. Extract and relay to user in Japanese:

```markdown
## Analysis
{Deep analysis of the Rust problem}

## Recommendation
{Clear, actionable recommendation with code if needed}

## Implementation Plan (if applicable)
1. {Step 1}
2. {Step 2}

## Rust Code Example
\`\`\`rust
{concrete Rust code}
\`\`\`

## Risks
{Potential issues to watch}
```

## Iterative Review Loop

For review-fix-review cycles ("修正→レビュー→修正→…→指摘なし"):

1. **Write review prompt** to `tmp/codex-review-prompt.md` with: files to review, design rules, changes since last review, review checklist, output format
2. **Run Codex** with file reference: `codex exec -m gpt-5.4 --sandbox read-only --full-auto "Read tmp/codex-review-prompt.md for instructions. Then read {files}. Follow the review checklist and output format in the prompt file."`
3. **Add RED tests** for each finding (TDD)
4. **Implement GREEN fixes**
5. **Update review prompt** with "Changes Since Last Review" and repeat from step 2
6. Stop when Codex returns "LGTM"

### Tips

- Instruct Codex "do not run Python code" if you want text-only analysis (faster)
- Codex may run code in `read-only` sandbox to verify edge cases — this is fine and often produces better findings
- Each round's review prompt should reference only the delta, not the full history
- Keep review prompts under ~2KB; for larger context, tell Codex to read files directly

## Execution Tips

- **Model flag**: use `-m gpt-5.4` (not `--model gpt-5.4-codex`)
- **Foreground preferred**: `2>&1` captures both stdout and stderr reliably; `2>/dev/null` may hide useful diagnostics
- **Long prompts**: always use the file-based briefing pattern — inline prompts over ~1KB risk shell escaping issues or timeouts
- **Short prompts**: inline is fine for 1–2 paragraph queries

## Notes

- Always ask in English for best results
- Pass full error messages including error codes
- Include relevant code context (not just the error line)
- Save important design decisions to `.claude/docs/DESIGN.md`
