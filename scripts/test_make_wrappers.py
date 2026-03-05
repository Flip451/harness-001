import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


GUIDES_STUB = textwrap.dedent(
    """\
    import json
    import os
    import sys

    print(
        json.dumps(
            {
                "script": "external_guides.py",
                "argv": sys.argv[1:],
                "python": sys.executable,
                "python_bin": os.environ.get("PYTHON_BIN"),
            }
        )
    )
    """
)


TAKT_STUB = textwrap.dedent(
    """\
    import json
    import os
    import sys

    print(
        json.dumps(
            {
                "script": "takt_profile.py",
                "argv": sys.argv[1:],
                "python": sys.executable,
                "python_bin": os.environ.get("PYTHON_BIN"),
                "takt_session": os.environ.get("TAKT_SESSION"),
            }
        )
    )
    """
)


PASSING_TEST = textwrap.dedent(
    """\
    import unittest


    class SmokeTest(unittest.TestCase):
        def test_ok(self) -> None:
            self.assertTrue(True)


    if __name__ == "__main__":
        unittest.main()
    """
)


class MakeWrappersTest(unittest.TestCase):
    def write_text(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def make_fixture(self, root: Path) -> None:
        self.write_text(root / "Makefile.toml", (PROJECT_ROOT / "Makefile.toml").read_text(encoding="utf-8"))
        self.write_text(
            root / "scripts" / "run-python.sh",
            (PROJECT_ROOT / "scripts" / "run-python.sh").read_text(encoding="utf-8"),
        )
        self.write_text(root / "scripts" / "external_guides.py", GUIDES_STUB)
        self.write_text(root / "scripts" / "takt_profile.py", TAKT_STUB)

        for test_name in (
            "test_architecture_rules.py",
            "test_verify_scripts.py",
            "test_convention_docs.py",
            "test_external_guides.py",
            "test_make_wrappers.py",
            "test_run_python_wrapper.py",
            "test_takt_failure_report.py",
            "test_takt_profile.py",
        ):
            self.write_text(root / "scripts" / test_name, PASSING_TEST)

        self.write_text(root / ".claude" / "hooks" / "test_wrapper_hook.py", PASSING_TEST)

    def make_docker_stub(self, root: Path) -> Path:
        docker_path = root / "bin" / "docker"
        self.write_text(
            docker_path,
            textwrap.dedent(
                f"""\
                #!{sys.executable}
                import json
                import os
                import sys

                print(
                    json.dumps(
                        {{
                            "script": "docker",
                            "argv": sys.argv[1:],
                            "docker_buildkit": os.environ.get("DOCKER_BUILDKIT"),
                            "compose_docker_cli_build": os.environ.get("COMPOSE_DOCKER_CLI_BUILD"),
                        }}
                    )
                )
                """
            ),
        )
        os.chmod(docker_path, 0o755)
        return docker_path

    def run_make(
        self,
        root: Path,
        task: str,
        *args: str,
        env_updates: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["cargo", "make", task, *args],
            cwd=root,
            env={**os.environ, "PYTHON_BIN": sys.executable, **(env_updates or {})},
            text=True,
            capture_output=True,
            check=False,
        )

    def parse_json_line(self, output: str) -> dict[str, object]:
        for line in output.splitlines():
            stripped = line.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                return json.loads(stripped)
        self.fail(f"no JSON payload found in output:\n{output}")

    def test_guides_wrappers_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.make_fixture(root)

            cases = (
                ("guides-list", (), ["list"]),
                ("guides-fetch", ("demo-guide",), ["fetch", "demo-guide"]),
                ("guides-usage", (), ["usage"]),
                ("guides-setup", (), ["setup"]),
            )
            for task, args, expected in cases:
                result = self.run_make(root, task, *args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                payload = self.parse_json_line(result.stdout)
                self.assertEqual(payload["script"], "external_guides.py")
                self.assertEqual(payload["argv"], expected)
                self.assertEqual(payload["python"], sys.executable)
                self.assertEqual(payload["python_bin"], sys.executable)

    def test_selftest_wrappers_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.make_fixture(root)

            # make_fixture replaces every referenced selftest target with PASSING_TEST,
            # so this smoke test validates wrapper wiring without executing production tests.
            for task in ("guides-selftest", "scripts-selftest-local", "hooks-selftest-local"):
                result = self.run_make(root, task)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                combined_output = result.stdout + result.stderr
                self.assertIn("OK", combined_output)

    def test_takt_wrappers_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.make_fixture(root)

            cases = (
                ("takt-add", ("queue-task",), ["add-task", "queue-task"]),
                ("takt-run", (), ["run-queue"]),
                ("takt-render-personas", (), ["render-personas"]),
                ("takt-full-cycle", ("smoke-task",), ["run-piece", "full-cycle", "smoke-task"]),
                ("takt-spec-to-impl", ("smoke-task",), ["run-piece", "spec-to-impl", "smoke-task"]),
                ("takt-impl-review", ("smoke-task",), ["run-piece", "impl-review", "smoke-task"]),
                ("takt-tdd-cycle", ("smoke-task",), ["run-piece", "tdd-cycle", "smoke-task"]),
            )
            for task, args, expected in cases:
                result = self.run_make(root, task, *args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                payload = self.parse_json_line(result.stdout)
                self.assertEqual(payload["script"], "takt_profile.py")
                self.assertEqual(payload["argv"], expected)
                self.assertEqual(payload["python"], sys.executable)
                self.assertEqual(payload["python_bin"], sys.executable)
                self.assertEqual(payload["takt_session"], "1")

    def test_docker_wrappers_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.make_fixture(root)
            self.make_docker_stub(root)

            cases = (
                ("scripts-selftest", (), ["compose", "run", "--rm", "tools", "cargo", "make", "scripts-selftest-local"]),
                ("hooks-selftest", (), ["compose", "run", "--rm", "tools", "cargo", "make", "hooks-selftest-local"]),
                ("build-tools", (), ["compose", "build", "tools"]),
                ("build-dev", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "build", "app"]),
                ("up", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "up", "-d", "app"]),
                ("down", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "down"]),
                ("logs", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "logs", "-f", "app"]),
                ("ps", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "ps"]),
                ("shell", (), ["compose", "run", "--rm", "tools", "bash"]),
                ("tools-up", (), ["compose", "up", "-d", "tools-daemon"]),
                ("tools-down", (), ["compose", "stop", "tools-daemon"]),
                ("fmt-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "fmt-local"]),
                ("clippy-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "clippy-local"]),
                ("test-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "test-local"]),
                ("test-one-exec", ("server::tests",), ["compose", "exec", "-T", "tools-daemon", "cargo", "nextest", "run", "server::tests"]),
                ("check-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "check-local"]),
                ("machete-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "machete-local"]),
                ("deny-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "deny-local"]),
                ("llvm-cov-exec", (), ["compose", "exec", "-T", "tools-daemon", "cargo", "make", "llvm-cov-local"]),
                ("fmt", (), ["compose", "run", "--rm", "tools", "cargo", "make", "fmt-local"]),
                ("fmt-check", (), ["compose", "run", "--rm", "tools", "cargo", "make", "fmt-check-local"]),
                ("clippy", (), ["compose", "run", "--rm", "tools", "cargo", "make", "clippy-local"]),
                ("test", (), ["compose", "run", "--rm", "tools", "cargo", "make", "test-local"]),
                ("test-doc", (), ["compose", "run", "--rm", "tools", "cargo", "make", "test-doc-local"]),
                ("test-nocapture", (), ["compose", "run", "--rm", "tools", "cargo", "make", "test-nocapture-local"]),
                ("bacon", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "run", "--rm", "app", "bacon"]),
                ("bacon-test", (), ["compose", "-f", "compose.yml", "-f", "compose.dev.yml", "run", "--rm", "app", "bacon", "test", "--headless"]),
                ("check", (), ["compose", "run", "--rm", "tools", "cargo", "make", "check-local"]),
                ("deny", (), ["compose", "run", "--rm", "tools", "cargo", "make", "deny-local"]),
                ("machete", (), ["compose", "run", "--rm", "tools", "cargo", "make", "machete-local"]),
                ("clippy-tests", (), ["compose", "run", "--rm", "tools", "cargo", "make", "clippy-tests-local"]),
                ("llvm-cov", (), ["compose", "run", "--rm", "tools", "cargo", "make", "llvm-cov-local"]),
                ("check-layers", (), ["compose", "run", "--rm", "tools", "cargo", "make", "check-layers-local"]),
                ("verify-arch-docs", (), ["compose", "run", "--rm", "tools", "cargo", "make", "verify-arch-docs-local"]),
                ("verify-plan-progress", (), ["compose", "run", "--rm", "tools", "cargo", "make", "verify-plan-progress-local"]),
                ("verify-track-metadata", (), ["compose", "run", "--rm", "tools", "cargo", "make", "verify-track-metadata-local"]),
                ("verify-tech-stack", (), ["compose", "run", "--rm", "tools", "cargo", "make", "verify-tech-stack-local"]),
                ("verify-orchestra", (), ["compose", "run", "--rm", "tools", "cargo", "make", "verify-orchestra-local"]),
                ("ci", (), ["compose", "run", "--rm", "tools", "cargo", "make", "ci-local"]),
                ("clean", (), ["compose", "down", "--volumes", "--remove-orphans"]),
            )

            path_with_stub = str(root / "bin") + os.pathsep + os.environ["PATH"]
            for task, args, expected in cases:
                with self.subTest(task=task):
                    result = self.run_make(root, task, *args, env_updates={"PATH": path_with_stub})
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    payload = self.parse_json_line(result.stdout)
                    self.assertEqual(payload["script"], "docker")
                    self.assertEqual(payload["argv"], expected)
                    self.assertEqual(payload["docker_buildkit"], "1")
                    self.assertEqual(payload["compose_docker_cli_build"], "1")


if __name__ == "__main__":
    unittest.main()
