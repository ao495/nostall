# commander package
# Commander関連のユーティリティモジュール

# commander.pyからappを再エクスポート（uvicorn用）
import sys
from pathlib import Path

# commander.pyのパスを取得（親ディレクトリ）
_commander_py_path = Path(__file__).resolve().parent.parent / "commander.py"

if _commander_py_path.exists():
    # commander.pyを動的にインポート
    import importlib.util
    spec = importlib.util.spec_from_file_location("commander_module", _commander_py_path)
    if spec and spec.loader:
        commander_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(commander_module)
        # appを再エクスポート
        if hasattr(commander_module, "app"):
            app = commander_module.app
        # 主要な関数も再エクスポート（CLIやテストから直接使えるようにする）
        if hasattr(commander_module, "select_mini_by_role"):
            select_mini_by_role = commander_module.select_mini_by_role
        if hasattr(commander_module, "run_role"):
            run_role = commander_module.run_role

from .auto_locate import (
    locate_file,
    locate_multiple,
    get_file_content,
    resolve_target_file
)

from .intent_detector import IntentDetector

__all__ = [
    "app",
    "select_mini_by_role",
    "run_role",
    "locate_file",
    "locate_multiple",
    "get_file_content",
    "resolve_target_file",
    "IntentDetector"
]

