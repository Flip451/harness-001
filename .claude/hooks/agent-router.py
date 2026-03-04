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
from pathlib import Path

from _shared import load_stdin_json, print_hook_error

HOOKS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = HOOKS_DIR.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import scripts.external_guides as external_guides

MULTIMODAL_EXTENSIONS = [
    ".pdf",
    ".mp4", ".mov", ".avi", ".mkv", ".webm",
    ".mp3", ".wav", ".m4a", ".flac", ".ogg",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
]

MULTIMODAL_PATTERN = re.compile(
    r'[\w./\\~-]+\.(?:'
    + "|".join(ext.lstrip(".") for ext in MULTIMODAL_EXTENSIONS)
    + r')(?:\s|$|["\']|[.,;:!?)])',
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
        "track",
        "new track", "newtrack",
    ],
}

MULTIMODAL_PREFIX = "[Multimodal File Detected]"
MULTIMODAL_TEMPLATE = (
    "{prefix} Found '{trigger}' in prompt. "
    "**MUST** use Gemini CLI to process this file. "
    '`gemini -p "Extract: {{what to extract}}" < {trigger} 2>/dev/null`'
)
CODEX_PREFIX = "[Agent Routing]"
CODEX_TEMPLATE = (
    "{prefix} Detected '{trigger}' -- this Rust task may benefit from "
    "Codex CLI for planning, design, ownership/lifetime analysis, or complex implementation. "
    'Consider: `codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "{{task description}}"` '
    "for architecture decisions, planning, debugging, or complex Rust analysis."
)
GEMINI_RESEARCH_PREFIX = "[Gemini Research]"
GEMINI_RESEARCH_TEMPLATE = (
    "{prefix} Detected '{trigger}' -- use Gemini CLI (1M context) "
    "for this task. For Rust crate research: "
    '`gemini -p "Research Rust crate: {{name}}. Latest version, features, '
    'idiomatic usage, known issues, alternatives" 2>/dev/null` '
    "Save results to .claude/docs/research/."
)
WORKFLOW_PREFIX = "[Workflow Hint]"
WORKFLOW_TEMPLATE = (
    "{prefix} Detected '{trigger}' -- consider using the appropriate tool: "
    "For new feature spec: `/track:new <name>` -> creates track/items/<id>/spec.md. "
    "For a new project convention doc: `/conventions:add <name>`. "
    "For planning in Claude Code: `/track:plan <feature>`. "
    "For autonomous full cycle in Claude Code: `/track:full-cycle <task>`. "
    "For interactive parallel implementation/review: `/track:implement` / `/track:review`. "
    "For validation and commit: `/track:ci` / `/track:commit <message>`. "
    'For automated workflow: `cargo make takt-full-cycle "<task>"` / '
    '`cargo make takt-spec-to-impl "<task>"` / '
    '`cargo make takt-impl-review "<task>"` / '
    '`cargo make takt-tdd-cycle "<task>"`.'
)
EXTERNAL_GUIDES_PREFIX = "[External Guide Context]"
EXTERNAL_GUIDES_COMMAND_TRIGGERS = [
    "/track:plan",
    "/track:implement",
    "/track:full-cycle",
    "cargo make takt-full-cycle",
    "cargo make takt-spec-to-impl",
    "cargo make takt-tdd-cycle",
]


def detect_multimodal_file(prompt: str) -> str | None:
    match = MULTIMODAL_PATTERN.search(prompt)
    if match:
        return match.group(0).strip().rstrip('"\',.;:!?)')
    return None


def trigger_matches(prompt_lower: str, trigger: str) -> bool:
    if re.search(r"[a-z0-9]", trigger):
        pattern = rf"(?<![a-z0-9_]){re.escape(trigger)}(?![a-z0-9_])"
        return re.search(pattern, prompt_lower) is not None
    return trigger in prompt_lower


def detect_agent(prompt: str) -> tuple[str | None, str, bool]:
    prompt_lower = prompt.lower()

    multimodal_file = detect_multimodal_file(prompt)
    if multimodal_file:
        return "gemini-multimodal", multimodal_file, True

    # Explicit slash commands should always surface workflow guidance first.
    if "/architecture-customizer" in prompt_lower:
        return "workflow", "/architecture-customizer", False
    if "/conventions:add" in prompt_lower:
        return "workflow", "/conventions:add", False
    if "/track:" in prompt_lower:
        return "workflow", "track", False

    for triggers in GEMINI_RESEARCH_TRIGGERS.values():
        for trigger in triggers:
            if trigger_matches(prompt_lower, trigger):
                return "gemini-research", trigger, False

    for triggers in CODEX_TRIGGERS.values():
        for trigger in triggers:
            if trigger_matches(prompt_lower, trigger):
                return "codex", trigger, False

    for triggers in WORKFLOW_TRIGGERS.values():
        for trigger in triggers:
            if trigger_matches(prompt_lower, trigger):
                return "workflow", trigger, False

    return None, "", False


def build_multimodal_message(trigger: str) -> str:
    return MULTIMODAL_TEMPLATE.format(prefix=MULTIMODAL_PREFIX, trigger=trigger)


def build_codex_message(trigger: str) -> str:
    return CODEX_TEMPLATE.format(prefix=CODEX_PREFIX, trigger=trigger)


def build_gemini_research_message(trigger: str) -> str:
    return GEMINI_RESEARCH_TEMPLATE.format(prefix=GEMINI_RESEARCH_PREFIX, trigger=trigger)


def build_workflow_message(trigger: str) -> str:
    return WORKFLOW_TEMPLATE.format(prefix=WORKFLOW_PREFIX, trigger=trigger)


def should_inject_external_guides(prompt: str) -> bool:
    prompt_lower = prompt.lower()
    return any(trigger in prompt_lower for trigger in EXTERNAL_GUIDES_COMMAND_TRIGGERS)


def find_external_guide_matches(prompt: str) -> list[tuple[dict, str]]:
    if not should_inject_external_guides(prompt):
        return []
    try:
        return external_guides.find_relevant_guides_for_track_workflow(prompt)
    except Exception:
        return []


def build_external_guides_message(matches: list[tuple[dict, str]]) -> str:
    if not matches:
        return ""

    lines = [f"{EXTERNAL_GUIDES_PREFIX} Relevant guide summaries for this track workflow:"]
    for guide, trigger in matches:
        summary = " ".join(guide.get("summary", [])) or "Summary not recorded."
        usage = " ".join(guide.get("project_usage", [])) or "Project usage not recorded."
        lines.append(f"- {guide['id']} (trigger: {trigger}): {summary}")
        lines.append(f"  project usage: {usage}")
    lines.append("Read docs/external-guides.json first; open cached raw guide only when the summary is insufficient.")
    return "\n".join(lines)


def build_user_prompt_context(prompt: str) -> str | None:
    agent, trigger, is_multimodal = detect_agent(prompt)
    messages: list[str] = []

    if is_multimodal:
        messages.append(build_multimodal_message(trigger))
    elif agent == "codex":
        messages.append(build_codex_message(trigger))
    elif agent == "gemini-research":
        messages.append(build_gemini_research_message(trigger))
    elif agent == "workflow":
        messages.append(build_workflow_message(trigger))

    guide_message = build_external_guides_message(find_external_guide_matches(prompt))
    if guide_message:
        messages.append(guide_message)

    return "\n\n".join(messages) if messages else None


def main() -> None:
    try:
        data = load_stdin_json()
        prompt = data.get("prompt", "")

        if len(prompt) < 10:
            sys.exit(0)

        context = build_user_prompt_context(prompt)
        if context:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": context,
                }
            }
            print(json.dumps(output))

        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
