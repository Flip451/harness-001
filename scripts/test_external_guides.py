import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import scripts.external_guides as external_guides


class ExternalGuidesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = {
            "usage_policy": {
                "goal": "Goal text",
                "read_order": ["step 1", "step 2"],
                "copyright_notes": ["note 1"],
            },
            "guides": [
                {
                    "id": "guide-a",
                    "title": "Guide A",
                    "source_url": "https://example.com/source",
                    "raw_url": "https://example.com/raw",
                    "license": "CC-BY-4.0",
                    "cache_path": ".cache/external-guides/guide-a.md",
                    "trigger_keywords": ["alpha", "beta"],
                    "summary": ["summary"],
                    "project_usage": ["usage"],
                }
            ],
        }

    def test_list_guides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            with mock.patch.object(external_guides, "project_root", return_value=root):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    code = external_guides.list_guides(self.registry)

        output = stdout.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("External Guide Registry", output)
        self.assertIn("- guide-a", output)
        self.assertIn("status: missing", output)

    def test_show_usage(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = external_guides.show_usage(self.registry)

        output = stdout.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Usage Policy", output)
        self.assertIn("Goal text", output)
        self.assertIn("- step 1", output)

    def test_show_setup(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = external_guides.show_setup(self.registry)

        output = stdout.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("External Guide Setup", output)
        self.assertIn("cargo make guides-fetch <guide-id>", output)
        self.assertIn("- guide-a", output)

    def test_fetch_unknown_guide_id(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = external_guides.fetch_guides(self.registry, ["missing-guide"])

        self.assertEqual(code, 1)
        self.assertIn("Unknown guide ids: missing-guide", stderr.getvalue())

    def test_find_relevant_guides_matches_ascii_word_boundaries(self) -> None:
        matches = external_guides.find_relevant_guides(
            "Please review the alpha migration plan before implementation",
            self.registry,
        )

        self.assertEqual(len(matches), 1)
        guide, trigger = matches[0]
        self.assertEqual(guide["id"], "guide-a")
        self.assertEqual(trigger, "alpha")

    def test_find_relevant_guides_ignores_ascii_word_fragments(self) -> None:
        matches = external_guides.find_relevant_guides(
            "alphabet soup should not trigger the guide",
            self.registry,
        )

        self.assertEqual(matches, [])

    def test_find_relevant_guides_for_track_workflow_reads_latest_track_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            track_dir = root / "track" / "items" / "demo"
            track_dir.mkdir(parents=True, exist_ok=True)
            (track_dir / "spec.md").write_text("Schema work touches alpha tables.\n", encoding="utf-8")
            (track_dir / "plan.md").write_text("Review migration ordering.\n", encoding="utf-8")
            (track_dir / "verification.md").write_text("pending\n", encoding="utf-8")

            matches = external_guides.find_relevant_guides_for_track_workflow(
                "/track:implement current task",
                self.registry,
                track_context=external_guides.latest_track_context(root),
            )

        self.assertEqual(len(matches), 1)
        guide, trigger = matches[0]
        self.assertEqual(guide["id"], "guide-a")
        self.assertEqual(trigger, "alpha")

    def test_latest_track_context_returns_empty_when_tracks_are_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)

            self.assertEqual(external_guides.latest_track_context(root), "")

    def test_latest_track_dir_prefers_latest_required_file_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            older = root / "track" / "items" / "old"
            newer = root / "track" / "items" / "new"
            older.mkdir(parents=True, exist_ok=True)
            newer.mkdir(parents=True, exist_ok=True)

            for name in ("spec.md", "plan.md", "verification.md"):
                old_target = older / name
                new_target = newer / name
                old_target.write_text("old\n", encoding="utf-8")
                new_target.write_text("new\n", encoding="utf-8")
                os.utime(old_target, (10, 10))
                os.utime(new_target, (5, 5))

            os.utime(older / "plan.md", (20, 20))

            self.assertEqual(external_guides.latest_track_dir(root), older)

    def test_latest_track_context_reads_available_spec_without_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            track_dir = root / "track" / "items" / "demo"
            track_dir.mkdir(parents=True, exist_ok=True)
            (track_dir / "spec.md").write_text("spec only\n", encoding="utf-8")

            self.assertEqual(external_guides.latest_track_context(root), "spec only\n")

    def test_find_relevant_guides_for_track_workflow_uses_prompt_only_when_context_empty(self) -> None:
        matches = external_guides.find_relevant_guides_for_track_workflow(
            "/track:plan beta rollout",
            self.registry,
            track_context="",
        )

        self.assertEqual(len(matches), 1)
        guide, trigger = matches[0]
        self.assertEqual(guide["id"], "guide-a")
        self.assertEqual(trigger, "beta")

    def test_main_dispatches_help(self) -> None:
        stdout = io.StringIO()
        with mock.patch.object(external_guides, "load_registry", return_value=self.registry):
            with redirect_stdout(stdout):
                code = external_guides.main(["external_guides.py", "help"])

        self.assertEqual(code, 0)
        self.assertIn("cargo make guides-list", stdout.getvalue())
        self.assertIn("cargo make guides-add --", stdout.getvalue())

    def test_main_help_does_not_require_registry(self) -> None:
        stdout = io.StringIO()
        with mock.patch.object(external_guides, "load_registry", side_effect=AssertionError("should not load")):
            with redirect_stdout(stdout):
                code = external_guides.main(["external_guides.py", "--help"])

        self.assertEqual(code, 0)
        self.assertIn("cargo make guides-setup", stdout.getvalue())

    def test_add_guide_derives_raw_url_and_cache_path(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            registry_file = docs_dir / "external-guides.json"
            registry_file.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")

            with mock.patch.object(external_guides, "project_root", return_value=root):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    code = external_guides.main(
                        [
                            "external_guides.py",
                            "add",
                            "--id",
                            "new-guide",
                            "--title",
                            "New Guide",
                            "--source-url",
                            "https://github.com/example/repo/blob/main/docs/guide.md",
                            "--license",
                            "MIT",
                            "--trigger",
                            "sql",
                            "--summary",
                            "Use for SQL design",
                            "--project-usage",
                            "Check before schema changes",
                        ]
                    )

            updated = json.loads(registry_file.read_text(encoding="utf-8"))

        self.assertEqual(code, 0)
        self.assertIn("[OK] Added guide entry: new-guide", stdout.getvalue())
        added = next(guide for guide in updated["guides"] if guide["id"] == "new-guide")
        self.assertEqual(added["raw_url"], "https://raw.githubusercontent.com/example/repo/main/docs/guide.md")
        self.assertEqual(added["cache_path"], ".cache/external-guides/new-guide.md")
        self.assertEqual(added["trigger_keywords"], ["sql"])

    def test_add_guide_accepts_cargo_make_separator(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            docs_dir = root / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            registry_file = docs_dir / "external-guides.json"
            registry_file.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")

            with mock.patch.object(external_guides, "project_root", return_value=root):
                code = external_guides.main(
                    [
                        "external_guides.py",
                        "add",
                        "--",
                        "--id",
                        "separator-guide",
                        "--title",
                        "Separator Guide",
                        "--source-url",
                        "https://example.com/guide.md",
                        "--license",
                        "MIT",
                    ]
                )

            updated = json.loads(registry_file.read_text(encoding="utf-8"))

        self.assertEqual(code, 0)
        self.assertTrue(any(guide["id"] == "separator-guide" for guide in updated["guides"]))

    def test_add_guide_rejects_duplicate_id(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = external_guides.add_guide(
                registry,
                [
                    "external_guides.py",
                    "add",
                    "--id",
                    "guide-a",
                    "--title",
                    "Guide A",
                    "--source-url",
                    "https://example.com/guide-a.md",
                    "--license",
                    "CC-BY-4.0",
                ],
            )

        self.assertEqual(code, 1)
        self.assertIn("Guide id already exists: guide-a", stderr.getvalue())

    def test_add_guide_rejects_non_https_urls(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = external_guides.add_guide(
                registry,
                [
                    "external_guides.py",
                    "add",
                    "--id",
                    "local-guide",
                    "--title",
                    "Local Guide",
                    "--source-url",
                    "file:///tmp/local.md",
                    "--license",
                    "MIT",
                ],
            )

        self.assertEqual(code, 1)
        self.assertIn("Only https URLs are allowed", stderr.getvalue())

    def test_add_guide_rejects_absolute_cache_path(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = external_guides.add_guide(
                registry,
                [
                    "external_guides.py",
                    "add",
                    "--id",
                    "bad-cache",
                    "--title",
                    "Bad Cache",
                    "--source-url",
                    "https://example.com/guide.md",
                    "--license",
                    "MIT",
                    "--cache-path",
                    "/tmp/bad-cache.md",
                ],
            )

        self.assertEqual(code, 1)
        self.assertIn("Invalid cache_path", stderr.getvalue())

    def test_fetch_guides_rejects_cache_path_outside_cache_directory(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        registry["guides"][0]["cache_path"] = "../guide-a.md"
        stderr = io.StringIO()
        with mock.patch("urllib.request.urlopen") as urlopen:
            with redirect_stderr(stderr):
                code = external_guides.fetch_guides(registry, ["guide-a"])

        self.assertEqual(code, 1)
        self.assertIn("Invalid cache_path for guide-a", stderr.getvalue())
        urlopen.assert_not_called()

    def test_fetch_guides_rejects_non_https_raw_url(self) -> None:
        registry = json.loads(json.dumps(self.registry))
        registry["guides"][0]["raw_url"] = "file:///etc/passwd"
        stderr = io.StringIO()
        with mock.patch("urllib.request.urlopen") as urlopen:
            with redirect_stderr(stderr):
                code = external_guides.fetch_guides(registry, ["guide-a"])

        self.assertEqual(code, 1)
        self.assertIn("Unsupported URL scheme for guide-a", stderr.getvalue())
        urlopen.assert_not_called()

    def test_fetch_guides_rejects_downloads_over_size_limit(self) -> None:
        registry = json.loads(json.dumps(self.registry))

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self, _size=None):
                return b"x" * (external_guides.MAX_DOWNLOAD_BYTES + 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            stderr = io.StringIO()
            with mock.patch.object(external_guides, "project_root", return_value=root):
                with mock.patch("urllib.request.urlopen", return_value=FakeResponse()):
                    with redirect_stderr(stderr):
                        code = external_guides.fetch_guides(registry, ["guide-a"])

        self.assertEqual(code, 1)
        self.assertIn("response exceeded download limit", stderr.getvalue())


class DeriveRawUrlTest(unittest.TestCase):
    """Unit tests for derive_raw_url() query/fragment stripping."""

    def test_plain_blob_url_converts_to_raw(self) -> None:
        url = "https://github.com/example/repo/blob/main/docs/guide.md"
        self.assertEqual(
            external_guides.derive_raw_url(url),
            "https://raw.githubusercontent.com/example/repo/main/docs/guide.md",
        )

    def test_blob_url_with_query_strips_query_before_converting(self) -> None:
        url = "https://github.com/example/repo/blob/main/docs/guide.md?plain=1"
        self.assertEqual(
            external_guides.derive_raw_url(url),
            "https://raw.githubusercontent.com/example/repo/main/docs/guide.md",
        )

    def test_blob_url_with_fragment_strips_fragment_before_converting(self) -> None:
        url = "https://github.com/example/repo/blob/main/docs/guide.md#L10-L20"
        self.assertEqual(
            external_guides.derive_raw_url(url),
            "https://raw.githubusercontent.com/example/repo/main/docs/guide.md",
        )

    def test_blob_url_with_query_and_fragment_strips_both(self) -> None:
        url = "https://github.com/example/repo/blob/main/docs/guide.md?plain=1#L10-L20"
        self.assertEqual(
            external_guides.derive_raw_url(url),
            "https://raw.githubusercontent.com/example/repo/main/docs/guide.md",
        )

    def test_non_blob_url_is_returned_unchanged_without_query(self) -> None:
        url = "https://raw.githubusercontent.com/example/repo/main/docs/guide.md"
        self.assertEqual(external_guides.derive_raw_url(url), url)

    def test_non_blob_url_with_query_is_returned_unchanged(self) -> None:
        # Non-GitHub-blob URLs (e.g. signed or versioned raw URLs) must keep their query params.
        url = "https://example.com/docs/guide.md?version=2&token=abc"
        self.assertEqual(external_guides.derive_raw_url(url), url)

    def test_non_blob_url_with_query_and_fragment_is_returned_unchanged(self) -> None:
        url = "https://example.com/docs/guide.md?v=1#section"
        self.assertEqual(external_guides.derive_raw_url(url), url)

    def test_url_with_github_blob_only_in_query_does_not_crash(self) -> None:
        # marker/blob are present in URL but only inside a query param — must not crash.
        url = "https://example.com/path?redirect=https://github.com/example/repo/blob/main/docs/guide.md"
        self.assertEqual(external_guides.derive_raw_url(url), url)


if __name__ == "__main__":
    unittest.main()
