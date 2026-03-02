import importlib.util
import sys
from pathlib import Path


def load_hook_module(module_name: str):
    hooks_dir = Path(__file__).resolve().parent
    module_path = hooks_dir / f"{module_name}.py"
    if str(hooks_dir) not in sys.path:
        sys.path.insert(0, str(hooks_dir))
    spec = importlib.util.spec_from_file_location(module_name.replace("-", "_"), module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
