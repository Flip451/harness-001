#!/usr/bin/env python3
"""
UserPromptSubmit hook: Route to appropriate agent based on user intent.

Routing rules (Rust project):
- Multimodal files (PDF/video/audio/image) -> Gemini CLI (HIGHEST PRIORITY)
- Codebase understanding / large analysis  -> Gemini CLI (1M context)
- External research / crate survey         -> Gemini CLI (Google Search)
- Planning, design, complex Rust code      -> Codex CLI
- takt / track related                     -> suggest appropriate workflow tool
"""

import json
import re
import sys

from _shared import load_stdin_json, print_hook_error

MULTIMODAL_EXTENSIONS = [
    ".pdf",
    ".mp4", ".mov", ".avi", ".mkv", ".webm",
    ".mp3", ".wav", ".m4a", ".flac", ".ogg",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
]

MULTIMODAL_PATTERN = re.compile(
    r'[\w./\\~-]+\.(?:'
    + "|".join(ext.lstrip(".") for ext in MULTIMODAL_EXTENSIONS)
    + r')(?:\s|$|["\']|,)',
    re.IGNORECASE,
)

CODEX_TRIGGERS = {
    "ja": [
        "設計", "どう設計", "アーキテクチャ",
        "計画", "計画を立てて",
        "なぜ動かない", "エラー", "バグ", "デバッグ",
        "どちらがいい", "比較して", "トレードオフ",
        "実装方法", "どう実装",
        "リファクタリング", "リファクタ",
        "レビュー", "コードレビュー",
        "考えて", "分析して", "深く",
        "最適化", "パフォーマンス",
        "所有権", "ライフタイム", "借用",
        "トレイト設計", "ジェネリクス",
    ],
    "en": [
        "design", "architecture", "architect",
        "plan", "planning",
        "debug", "error", "bug", "not working", "fails",
        "compare", "trade-off", "tradeoff", "which is better",
        "how to implement", "implementation", "complex",
        "refactor", "simplify",
        "review", "check this",
        "think", "analyze", "deeply",
        "optimize", "performance",
        "ownership", "lifetime", "borrow",
        "trait design", "generics",
    ],
}

GEMINI_RESEARCH_TRIGGERS = {
    "ja": [
        "調べて", "リサーチ", "調査", "サーベイ",
        "最新", "ドキュメント",
        "クレート", "ライブラリ", "パッケージ",
        "コードベース", "リポジトリ", "全体構造",
        "理解して", "把握して",
    ],
    "en": [
        "research", "investigate", "look up", "find out", "survey",
        "latest", "documentation", "docs",
        "crate", "library", "package", "framework",
        "codebase", "repository", "project structure",
        "understand", "analyze the code",
    ],
}

WORKFLOW_TRIGGERS = {
    "ja": [
        "仕様", "スペック", "spec",
        "takt", "ワークフロー実行",
        "track", "トラック",
    ],
    "en": [
        "spec", "specification",
        "takt", "workflow",
        "track", "track",
        "new track", "newtrack",
    ],
}


def detect_multimodal_file(prompt: str) -> str | None:
    match = MULTIMODAL_PATTERN.search(prompt)
    if match:
        return match.group(0).strip().rstrip('"\',')
    return None


def detect_agent(prompt: str) -> tuple[str | None, str, bool]:
    prompt_lower = prompt.lower()

    multimodal_file = detect_multimodal_file(prompt)
    if multimodal_file:
        return "gemini-multimodal", multimodal_file, True

    for triggers in CODEX_TRIGGERS.values():
        for trigger in triggers:
            if trigger in prompt_lower:
                return "codex", trigger, False

    for triggers in GEMINI_RESEARCH_TRIGGERS.values():
        for trigger in triggers:
            if trigger in prompt_lower:
                return "gemini-research", trigger, False

    for triggers in WORKFLOW_TRIGGERS.values():
        for trigger in triggers:
            if trigger in prompt_lower:
                return "workflow", trigger, False

    return None, "", False


def main() -> None:
    try:
        data = load_stdin_json()
        prompt = data.get("prompt", "")

        if len(prompt) < 10:
            sys.exit(0)

        agent, trigger, is_multimodal = detect_agent(prompt)

        if is_multimodal:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        f"[Multimodal File Detected] Found '{trigger}' in prompt. "
                        "**MUST** use Gemini CLI to process this file. "
                        f'`gemini -p "Extract: {{what to extract}}" < {trigger} 2>/dev/null`'
                    ),
                }
            }
            print(json.dumps(output))

        elif agent == "codex":
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        f"[Agent Routing] Detected '{trigger}' -- this Rust task may benefit from "
                        "Codex CLI for planning, design, ownership/lifetime analysis, or complex implementation. "
                        "Consider: `codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                        '"{task description}"` for architecture decisions, planning, debugging, '
                        "or complex Rust analysis."
                    ),
                }
            }
            print(json.dumps(output))

        elif agent == "gemini-research":
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        f"[Gemini Research] Detected '{trigger}' -- use Gemini CLI (1M context) "
                        "for this task. For Rust crate research: "
                        '`gemini -p "Research Rust crate: {{name}}. Latest version, features, '
                        'idiomatic usage, known issues, alternatives" 2>/dev/null` '
                        "Save results to .claude/docs/research/."
                    ),
                }
            }
            print(json.dumps(output))

        elif agent == "workflow":
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        f"[Workflow Hint] Detected '{trigger}' -- consider using the appropriate tool: "
                        "For new feature spec: `/track:new <name>` -> creates track/items/<id>/spec.md. "
                        "For planning in Claude Code: `/track:plan <feature>`. "
                        "For autonomous full cycle in Claude Code: `/track:full-cycle <task>`. "
                        "For interactive parallel implementation/review: `/track:implement` / `/track:review`. "
                        "For validation and commit: `/track:ci` / `/track:commit <message>`. "
                        'For automated workflow: `cargo make takt-full-cycle "<task>"` / '
                        '`cargo make takt-spec-to-impl "<task>"` / '
                        '`cargo make takt-impl-review "<task>"` / '
                        '`cargo make takt-tdd-cycle "<task>"`.'
                    ),
                }
            }
            print(json.dumps(output))

        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
