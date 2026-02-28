# Gemini Delegation Rule

**Gemini CLI は 1M context を活用し、大規模分析・リサーチ・マルチモーダル読取を担当する。**

## Gemini の3つの役割

### 1. コードベース・リポジトリ理解（1M context）

```bash
gemini -p "Analyze this Rust codebase:
- Cargo workspace structure and crate organization
- Key traits (domain ports) and their implementations (adapters)
- Async patterns and Tokio usage
- Error handling strategy
- Test structure and coverage approach" 2>/dev/null
```

### 2. 外部リサーチ・サーベイ（Google Search grounding）

```bash
# Rust クレート調査
gemini -p "Research Rust crate: {name}.
Latest version, key features, async support, idiomatic usage,
known issues, alternatives. Include docs.rs links." 2>/dev/null

# ベストプラクティス
gemini -p "Research Rust best practices for {topic}.
Latest recommendations from Rust community." 2>/dev/null
```

### 3. マルチモーダルファイル読取（自動委譲）

PDF/動画/音声/画像ファイルが登場したら自動でGeminiへ：

```bash
gemini -p "Extract: {what to extract}" < /path/to/file.pdf 2>/dev/null
```

## NOT Gemini's Job

| Task | Who Does It |
|------|-------------|
| Rust architecture design / planning | **Codex CLI** |
| Compiler error debugging | **Codex CLI** |
| Code implementation | **Claude Code / Subagent** |

## Output

調査結果は `.claude/docs/research/{topic}.md` に保存する。

## Language Protocol

1. Ask Gemini in **English**
2. Receive response in **English**
3. Report to user in **Japanese**
