import os
import subprocess
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
WRAPPER = PROJECT_ROOT / "scripts" / "run-python.sh"
VERSION_CHECK = "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"


def fake_python_script(name: str, supports_310: bool, fail_hard: bool = False) -> str:
    if fail_hard:
        return "\n".join(
            [
                "#!/usr/bin/env bash",
                "echo \"No version is set for command python3\" >&2",
                "exit 126",
            ]
        ) + "\n"

    version_exit = "0" if supports_310 else "1"
    return "\n".join(
        [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"if [[ \"${{1:-}}\" == \"-c\" && \"${{2:-}}\" == '{VERSION_CHECK}' ]]; then",
            f"  exit {version_exit}",
            "fi",
            "printf '%s %s\\n' \"$(basename \"$0\")\" \"$*\"",
        ]
    ) + "\n"


class RunPythonWrapperTest(unittest.TestCase):
    def write_executable(self, path: Path, content: str) -> None:
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)

    def run_wrapper(self, args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(WRAPPER), *args],
            cwd=PROJECT_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_python_bin_override_wins_over_path_python3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            path_dir = root / "path-bin"
            override_dir = root / "override-bin"
            path_dir.mkdir()
            override_dir.mkdir()
            self.write_executable(path_dir / "python3", fake_python_script("python3", True))
            self.write_executable(override_dir / "chosen-python", fake_python_script("chosen-python", True))

            env = {
                **os.environ,
                "PATH": f"{path_dir}:{os.environ['PATH']}",
                "PYTHON_BIN": str(override_dir / "chosen-python"),
                "PYTHON_FALLBACK_BIN": "",
            }
            result = self.run_wrapper(["--sentinel"], env)

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("chosen-python --sentinel", result.stdout)

    def test_path_python3_is_used_when_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            path_dir = root / "path-bin"
            path_dir.mkdir()
            self.write_executable(path_dir / "python3", fake_python_script("python3", True))

            env = {
                **os.environ,
                "PATH": f"{path_dir}:{os.environ['PATH']}",
                "PYTHON_FALLBACK_BIN": "",
            }
            result = self.run_wrapper(["--sentinel"], env)

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("python3 --sentinel", result.stdout)

    def test_empty_fallback_bin_disables_default_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            path_dir = root / "path-bin"
            path_dir.mkdir()
            self.write_executable(path_dir / "python3", fake_python_script("python3", True, fail_hard=True))

            env = {
                **os.environ,
                "PATH": f"{path_dir}:{os.environ['PATH']}",
                "PYTHON_FALLBACK_BIN": "",
            }
            result = self.run_wrapper(["--sentinel"], env)

            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("Python 3.10+ interpreter not found", result.stderr)

    def test_falls_back_when_path_python3_is_broken(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            path_dir = root / "path-bin"
            fallback_dir = root / "fallback-bin"
            path_dir.mkdir()
            fallback_dir.mkdir()
            self.write_executable(path_dir / "python3", fake_python_script("python3", True, fail_hard=True))
            self.write_executable(fallback_dir / "fallback-python", fake_python_script("fallback-python", True))

            env = {
                **os.environ,
                "PATH": f"{path_dir}:{os.environ['PATH']}",
                "PYTHON_FALLBACK_BIN": str(fallback_dir / "fallback-python"),
            }
            result = self.run_wrapper(["--sentinel"], env)

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("fallback-python --sentinel", result.stdout)

    def test_rejects_old_python_versions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            path_dir = root / "path-bin"
            fallback_dir = root / "fallback-bin"
            path_dir.mkdir()
            fallback_dir.mkdir()
            self.write_executable(path_dir / "python3", fake_python_script("python3", False))
            self.write_executable(fallback_dir / "fallback-python", fake_python_script("fallback-python", False))

            env = {
                **os.environ,
                "PATH": f"{path_dir}:{os.environ['PATH']}",
                "PYTHON_FALLBACK_BIN": str(fallback_dir / "fallback-python"),
            }
            result = self.run_wrapper(["--sentinel"], env)

            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("Python 3.10+ interpreter not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
