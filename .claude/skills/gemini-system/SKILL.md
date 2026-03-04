---
name: gemini-system
description: |
  Use Gemini CLI when the active profile assigns researcher/multimodal_reader
  capabilities to Gemini. Gemini has 1M context window and Google Search grounding.
metadata:
  short-description: Use Gemini for Rust research & codebase analysis
---

# /gemini-system — Gemini CLI Research Skill

**Gemini CLI を specialist provider として使うためのリサーチスキル。**

最初に `.claude/agent-profiles.json` を確認し、対象 capability が Gemini に割り当てられている時だけこのスキルを使う。

## When to Use

- Rust codebase analysis (1M context advantage)
- Crate research (latest version, features, best practices)
- Multimodal file reading (PDF, video, audio, image)
- Large-scale dependency analysis
- Rust ecosystem surveys
- `researcher` / `multimodal_reader` capability が Gemini に割り当てられている時

## Usage Patterns

### Codebase Analysis

```bash
gemini -p "Analyze this Rust codebase comprehensively:
- Cargo workspace structure and crate boundaries
- Domain model: key types, value objects, aggregates
- Port definitions (traits in domain layer)
- Adapter implementations (infra layer)
- Async patterns and Tokio usage
- Error handling strategy
- Test organization: unit, integration, mocks
- Key dependencies and their roles" 2>/dev/null
```

### Crate Research

```bash
# Single crate deep dive
gemini -p "Research Rust crate: {name}.
- Current stable version and recent changelog
- Core API: key traits, types, functions
- Async support: tokio compatibility, Send+Sync bounds
- Feature flags and their impact
- Known limitations or footguns
- Migration from older versions
- Comparison with alternatives: {alt1}, {alt2}
- Real-world usage patterns from popular OSS projects
Include docs.rs and crates.io links." 2>/dev/null

# Multiple crates comparison
gemini -p "Compare Rust solutions for {problem}: {A} vs {B} vs {C}.
API ergonomics, performance, async support, community support,
maintenance status, license." 2>/dev/null
```

### Rust Pattern Research

```bash
gemini -p "Research Rust design patterns for: {pattern name}.
- Canonical implementation
- When to use vs alternatives
- Async considerations
- Examples from well-known Rust crates (tokio, axum, etc.)
- Performance implications" 2>/dev/null
```

### Dependency Audit Research

```bash
gemini -p "Research security and compatibility of Rust crates:
{crate list with versions}
- Known CVEs or security advisories
- License compatibility (MIT/Apache-2.0 preferred)
- Maintenance status (active/abandoned)
- Alternative recommendations if problematic" 2>/dev/null
```

### Multimodal File Reading

```bash
# PDF
gemini -p "Extract the key technical specifications from this document." < /path/to/spec.pdf 2>/dev/null

# Image (architecture diagram)
gemini -p "Describe the architecture shown in this diagram." < /path/to/diagram.png 2>/dev/null
```

## Output Management

調査結果は必ず保存する：

```bash
# 保存先
.claude/docs/research/{topic}.md       # リサーチ結果
.claude/docs/libraries/{crate-name}.md # クレートドキュメント
```

## Notes

- Ask in English for best results
- Use `-p` flag for prompts (not interactive mode)
- `2>/dev/null` to suppress error output
- For very large codebases, specify which directories to focus on
- Results should be summarized to 5-10 bullet points before reporting to user
