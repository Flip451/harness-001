import unittest

from test_helpers import load_hook_module


shared = load_hook_module("_shared")
check_codex_before_write = load_hook_module("check-codex-before-write")
suggest_gemini_research = load_hook_module("suggest-gemini-research")


class PreToolHooksTest(unittest.TestCase):
    def test_check_codex_before_write_reads_structured_content(self) -> None:
        tool_input_data = {
            "file_path": "libs/domain/src/lib.rs",
            "content": [{"type": "text", "text": "pub trait UserRepo {}"}],
        }

        content = shared.tool_input_text(tool_input_data, "content", "new_string")
        should_suggest, reason = check_codex_before_write.should_suggest_codex(
            tool_input_data["file_path"], content
        )

        self.assertTrue(should_suggest)
        self.assertEqual(
            reason,
            check_codex_before_write.CONTENT_REASON_TEMPLATE.format(indicator="pub trait "),
        )

    def test_check_codex_before_write_uses_path_reason_when_content_is_generic(self) -> None:
        should_suggest, reason = check_codex_before_write.should_suggest_codex(
            "libs/domain/src/lib.rs",
            "let x = 1;",
        )

        self.assertTrue(should_suggest)
        self.assertEqual(
            reason,
            check_codex_before_write.PATH_REASON_TEMPLATE.format(indicator="domain/"),
        )

    def test_suggest_gemini_research_uses_constant_message(self) -> None:
        query = "latest rust crates"
        self.assertEqual(
            suggest_gemini_research.build_research_suggestion(query),
            suggest_gemini_research.RESEARCH_SUGGESTION_TEMPLATE.format(
                prefix=suggest_gemini_research.RESEARCH_SUGGESTION_PREFIX,
                query=query,
            ),
        )


if __name__ == "__main__":
    unittest.main()
