import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import scripts.architecture_rules as architecture_rules


class ArchitectureRulesTest(unittest.TestCase):
    def test_expected_deny_rules_are_derived_from_layers(self) -> None:
        rules = {
            "version": 1,
            "layers": [
                {"crate": "domain", "path": "libs/domain", "may_depend_on": []},
                {"crate": "usecase", "path": "libs/usecase", "may_depend_on": ["domain"]},
                {"crate": "api", "path": "apps/api", "may_depend_on": ["usecase"]},
            ],
        }

        self.assertEqual(
            architecture_rules.expected_deny_rules(rules),
            [
                {"crate": "domain", "wrappers": ["usecase"]},
                {"crate": "usecase", "wrappers": ["api"]},
            ],
        )

    def test_direct_check_matrix_lists_forbidden_direct_dependencies(self) -> None:
        rules = {
            "version": 1,
            "layers": [
                {"crate": "domain", "path": "libs/domain", "may_depend_on": []},
                {"crate": "usecase", "path": "libs/usecase", "may_depend_on": ["domain"]},
                {"crate": "api", "path": "apps/api", "may_depend_on": ["usecase"]},
            ],
        }

        self.assertEqual(
            architecture_rules.direct_check_matrix(rules),
            [
                ("domain", ["api", "usecase"]),
                ("usecase", ["api"]),
                ("api", ["domain"]),
            ],
        )

    def test_verify_sync_accepts_matching_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "architecture-rules.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "layers": [
                            {"crate": "domain", "path": "libs/domain", "may_depend_on": []},
                            {"crate": "usecase", "path": "libs/usecase", "may_depend_on": ["domain"]},
                            {"crate": "api", "path": "apps/api", "may_depend_on": ["usecase"]},
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "Cargo.toml").write_text(
                "\n".join(
                    [
                        "[workspace]",
                        'members = ["libs/domain", "libs/usecase", "apps/api"]',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "deny.toml").write_text(
                "\n".join(
                    [
                        "deny = [",
                        '  { crate = "usecase", wrappers = ["api"], reason = "usecase" },',
                        '  { crate = "domain", wrappers = ["usecase"], reason = "domain" },',
                        "]",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            self.assertEqual(architecture_rules.verify_sync(root), [])

    def test_verify_sync_reports_workspace_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "architecture-rules.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "layers": [
                            {"crate": "domain", "path": "libs/domain", "may_depend_on": []},
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "Cargo.toml").write_text("[workspace]\nmembers = [\"libs/other\"]\n", encoding="utf-8")
            (root / "deny.toml").write_text("deny = []\n", encoding="utf-8")

            errors = architecture_rules.verify_sync(root)

        self.assertEqual(len(errors), 1)
        self.assertIn("workspace members mismatch", errors[0])

    def test_main_verify_sync_emits_error_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "architecture-rules.json").write_text(
                json.dumps({"version": 1, "layers": []}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            (root / "Cargo.toml").write_text("[workspace]\nmembers = []\n", encoding="utf-8")
            (root / "deny.toml").write_text("deny = []\n", encoding="utf-8")

            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                with unittest.mock.patch.object(architecture_rules, "project_root", return_value=root):
                    code = architecture_rules.main(["architecture_rules.py", "verify-sync"])

        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Failed to load architecture rules", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
