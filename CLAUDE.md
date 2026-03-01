# CLAUDE.md

このファイルは、このテンプレートを扱う Claude Code 向けの保守者リファレンスです。
初見ユーザー向けの操作導線は `DEVELOPER_AI_WORKFLOW.md` を参照すること。

## 1. Primary Role

Claude Code is the orchestrator.

- User-facing interface: `/track:*`
- Context management: `track/`
- Execution workflows: `takt`
- Design / hard Rust work: Codex CLI
- Large-context analysis / research / multimodal: Gemini CLI
- Parallel execution: Agent Teams

用語:

- `track`: `spec.md` / `plan.md` / 進捗を管理する文脈管理レイヤー
- `takt`: 実装やレビューを進める実行ワークフロー

## 2. Source Of Truth

Read these first before planning or implementation:

- `track/tech-stack.md`
- `track/workflow.md`
- `track/registry.md`
- `track/items/<id>/spec.md`
- `track/items/<id>/plan.md`
- `TAKT_TRACK_TRACEABILITY.md`
- `.claude/docs/DESIGN.md`
- `.claude/rules/`
- `docs/EXTERNAL_GUIDES.md`
- `docs/external-guides.json`

Operational split:

- `DEVELOPER_AI_WORKFLOW.md`: user-facing operating guide
- `CLAUDE.md`: maintainer/reference guide
- `track/workflow.md`: day-to-day workflow rules
- `TAKT_TRACK_TRACEABILITY.md`: `plan.md` state transitions and registry update rules
- `docs/external-guides.json`: registry for long-form external guides cached outside git
- `docs/EXTERNAL_GUIDES.md`: operating policy for external long-form guides

## 3. Canonical User Interface

Public interface is `/track:*`.
Do not prefer older aliases or direct internal names in user-facing guidance.

```text
/track:setup
/track:new <feature>
/track:plan <feature>
/track:full-cycle <task>
/track:implement
/track:review
/track:ci
/track:commit <message>
/track:status
/guide:add
```

Meaning:

- `/track:setup`: initialize the project foundation, align the initial state, and load key documents (one-time)
- `/track:new`: create the spec container for a new track
- `/track:plan`: research, design, tech-stack confirmation, and `plan.md` creation
- `/track:full-cycle`: delegate implementation to takt autonomously (no interaction)
- `/track:implement`: interactive parallel implementation via Agent Teams
- `/track:review`: parallel review via Agent Teams
- `/track:ci`: run the quality gate bundle (`cargo make ci` equivalent)
- `/track:commit`: guarded alternative to direct `git commit`
- `/track:status`: show current track progress
- `/guide:add`: interactively register a new external long-form guide entry

Note: For workspace architecture migration (crate map, dependency direction, enforcement rules),
use `/architecture-customizer` — a separate, dedicated entry point outside the `/track:*` namespace.

## 4. Delegation Rules

Use the minimum capable tool.

- Claude Code:
  - normal edits
  - workflow control
  - file synchronization
  - user interaction
- Codex CLI:
  - architecture design
  - difficult Rust implementation
  - ownership / lifetime issues
  - compile-error diagnosis
  - code review
- Gemini CLI:
  - crate research
  - codebase-wide analysis
  - multimodal input
  - external research
- Agent Teams:
  - `/track:implement`
  - `/track:review`
- takt:
  - autonomous implementation / review workflows driven by `.takt/pieces/`

If unsure:

1. Research or multimodal need → Gemini
2. Design or hard Rust reasoning → Codex
3. Deterministic workflow execution → takt
4. Everything else → Claude Code directly

## 5. Workflow Reference

Normal flow:

1. `/track:setup` (initial only, aligns the initial state and loads key documents)
2. `/track:new <feature>`
3. `/track:plan <feature>`
4. implementation — user's choice:
   - `/track:full-cycle <task>`: delegate to takt, user steps away
   - `/track:implement`: interactive via Agent Teams, user stays involved
5. optional `/track:review`
6. `/track:ci`
7. `/track:commit <message>`
8. `/track:status`

State rules:

- `plan.md`: `[ ]`, `[~]`, `[x]`, `[x] <hash>`
- registry updates: follow `TAKT_TRACK_TRACEABILITY.md`
- implementation must not start while `track/tech-stack.md` still has unresolved `TODO:` entries

## 6. Maintainer Checklist

When changing workflow or architecture, update all affected layers together.

Host prerequisite:

- `python3` is required for `.claude/hooks/*.py` and `scripts/external_guides.py`

Always consider:

- user-facing docs:
  - `DEVELOPER_AI_WORKFLOW.md`
  - `.claude/docs/WORKFLOW.md`
- track docs:
  - `track/workflow.md`
  - `track/tech-stack.md`
  - `track/registry.md`
  - `TAKT_TRACK_TRACEABILITY.md`
- enforcement:
  - `Makefile.toml`
  - `scripts/verify_*.sh`
  - `.claude/settings.json`
  - `.claude/hooks/`
  - `scripts/external_guides.py`
- takt definitions:
  - `.takt/config.yaml`
  - `.takt/pieces/`
  - `.takt/personas/`

After such changes, run `cargo make ci`.

## 7. Workspace Map

```text
Cargo.toml                  # workspace definition
apps/
├── api/                    # entry layer
└── server/                 # composition root
libs/
├── domain/                 # domain layer
├── usecase/                # use case layer
└── infrastructure/         # infrastructure layer
track/
├── product.md              # product goals
├── product-guidelines.md   # product constraints
├── tech-stack.md           # technology decisions
├── workflow.md             # workflow rules
├── code_styleguides/       # style guides
├── registry.md             # track registry
└── items/<id>/
    ├── spec.md             # what to build
    └── plan.md             # how to build
```

## 8. Guardrails

- Prefer `/track:*` in user-facing guidance
- Do not use direct `git add` / `git commit`
- Do not tell users to run `*-local` tasks directly
- Keep `tools-daemon` running during `cargo make takt-*` (use `cargo make tools-up`); `lint-on-save` is suppressed in takt sessions via `TAKT_SESSION=1`
- Prefer `*-exec` tasks for fast iterative checks when `tools-daemon` is already running
- For external long-form references, read `docs/external-guides.json` first and open cached raw guides only when the registry summary is insufficient
- Keep `track/tech-stack.md` free of blocking `TODO:` before implementation
- Keep `track/registry.md`, `spec.md`, and `plan.md` synchronized
- Place supplementary docs under `docs/` following the organization rules in `docs/README.md`
- Keep `cargo make ci`, `cargo make deny`, and `cargo make verify-*` as reproducible final gates (`run --rm`)

## 9. Key References

- `.claude/docs/WORKFLOW.md`
- `.claude/docs/DESIGN.md`
- `.claude/rules/02-codex-delegation.md`
- `.claude/rules/03-gemini-delegation.md`
- `.claude/rules/07-dev-environment.md`
- `.claude/skills/track-plan/SKILL.md`
- `.claude/skills/codex-system/SKILL.md`           # Codex delegation skill
- `.claude/skills/gemini-system/SKILL.md`          # Gemini delegation skill
- `.claude/commands/architecture-customizer.md`    # execution behavior: step-by-step workflow for architecture migration
- `.claude/skills/architecture-customizer/SKILL.md`  # backing skill definition registered in `skills:` metadata
