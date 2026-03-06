import json
import tempfile
import unittest
from pathlib import Path

import scripts.check_layers as check_layers


class CheckLayersTest(unittest.TestCase):
    def rules(self) -> dict:
        return {
            "version": 1,
            "layers": [
                {"crate": "domain", "path": "libs/domain", "may_depend_on": [], "deny_reason": "domain"},
                {"crate": "usecase", "path": "libs/usecase", "may_depend_on": ["domain"], "deny_reason": "usecase"},
                {"crate": "api", "path": "apps/api", "may_depend_on": ["usecase"], "deny_reason": "api"},
                {"crate": "server", "path": "apps/server", "may_depend_on": ["api"], "deny_reason": ""},
                {"crate": "infrastructure", "path": "libs/infrastructure", "may_depend_on": ["domain"], "deny_reason": "infra"},
            ],
        }

    def metadata(self, graph: dict[str, set[str]]) -> dict:
        names = sorted(graph)
        workspace_members = [f"path+file:///repo/{name}#0.1.0" for name in names]
        packages = [{"id": member_id, "name": name} for name, member_id in zip(names, workspace_members, strict=True)]
        id_by_name = {package["name"]: package["id"] for package in packages}
        nodes = []
        for name in names:
            nodes.append(
                {
                    "id": id_by_name[name],
                    "dependencies": [id_by_name[dependency] for dependency in sorted(graph[name])],
                }
            )
        return {
            "packages": packages,
            "workspace_members": workspace_members,
            "resolve": {"nodes": nodes},
        }

    def test_validate_dependencies_allows_expected_transitive_paths(self) -> None:
        graph = {
            "domain": set(),
            "usecase": {"domain"},
            "api": {"usecase"},
            "server": {"api"},
            "infrastructure": {"domain"},
        }

        errors = check_layers.validate_dependencies(self.rules(), graph, mode="transitive")

        self.assertEqual(errors, [])

    def test_validate_dependencies_detects_prohibited_transitive_path(self) -> None:
        graph = {
            "domain": set(),
            "usecase": {"domain"},
            "api": {"usecase", "infrastructure"},
            "server": {"api"},
            "infrastructure": {"domain"},
        }

        errors = check_layers.validate_dependencies(self.rules(), graph, mode="transitive")

        self.assertIn("api: prohibited direct dependency path api -> infrastructure", errors)
        self.assertIn("server: prohibited transitive dependency path server -> api -> infrastructure", errors)

    def test_validate_dependencies_transitive_mode_still_rejects_direct_skip_dependency(self) -> None:
        graph = {
            "domain": set(),
            "usecase": {"domain"},
            "api": {"usecase"},
            "server": {"api", "domain"},
            "infrastructure": {"domain"},
        }

        errors = check_layers.validate_dependencies(self.rules(), graph, mode="transitive")

        self.assertIn("server: prohibited direct dependency path server -> domain", errors)

    def test_main_accepts_metadata_file_for_testing(self) -> None:
        graph = {
            "domain": set(),
            "usecase": {"domain"},
            "api": {"usecase"},
            "server": {"api"},
            "infrastructure": {"domain"},
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "architecture-rules.json").write_text(
                json.dumps(self.rules(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            metadata_path = root / "metadata.json"
            metadata_path.write_text(json.dumps(self.metadata(graph)) + "\n", encoding="utf-8")

            code = check_layers.main(
                [
                    "check_layers.py",
                    "--root",
                    str(root),
                    "--metadata-file",
                    str(metadata_path),
                    "--mode",
                    "transitive",
                ]
            )

        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
