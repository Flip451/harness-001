---
name: codex-system
description: |
  Consult Codex CLI when the active profile assigns planner/reviewer/debugger/implementer
  capabilities to Codex. Use for: trait design, ownership/lifetime analysis,
  compiler error diagnosis, implementation planning, and code review.
metadata:
  short-description: Consult Codex for Rust design & complex tasks
---

# /codex-system — Codex CLI Consultation Skill

**Codex CLI を specialist provider として使うためのスキル。**

最初に `.claude/agent-profiles.json` を確認し、対象 capability が Codex に割り当てられている時だけこのスキルを使う。

## When to Use

- Rust trait/architecture design
- Ownership and lifetime planning
- Compiler error diagnosis (E-codes)
- Implementation planning (TDD-friendly)
- Complex Rust code review
- `planner` / `reviewer` / `debugger` / `implementer` capability が Codex に割り当てられている時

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

```bash
codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
Review this Rust implementation:

$(git diff HEAD)

Check for:
1. Ownership/lifetime correctness
2. Idiomatic Rust patterns
3. Error handling completeness
4. Missing test cases
5. Performance issues (unnecessary clones, allocations)
6. Security concerns (unwrap, panic, unsafe)
" 2>/dev/null
```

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

## Notes

- Always ask in English for best results
- Pass full error messages including error codes
- Include relevant code context (not just the error line)
- Save important design decisions to `.claude/docs/DESIGN.md`
