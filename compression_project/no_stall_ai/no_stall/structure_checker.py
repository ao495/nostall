# structure_checker.py
import sys
import json
from pathlib import Path
import importlib.util


class StructureCheckError(Exception):
    """構造チェックに失敗したときに投げる例外"""
    pass


def check_file_exists(path: Path, description: str):
    if not path.exists():
        raise StructureCheckError(f"[Missing] {description}: {path}")
    return True


def check_module_import(module_path: Path, module_name: str):
    if not module_path.exists():
        raise StructureCheckError(f"[ImportFail] commander.py が存在しません: {module_path}")

    try:
        spec = importlib.util.spec_from_file_location(module_name, module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        raise StructureCheckError(f"[ImportFail] モジュールの読み込み失敗: {module_path}\n{e}")


def check_required_functions(module, funcs):
    missing = [f for f in funcs if not hasattr(module, f)]
    if missing:
        raise StructureCheckError(f"[MissingFunction] commander に必要な関数がありません: {missing}")
    return True


def check_json_file(path: Path):
    if not path.exists():
        return True  # 任意ファイルなので存在しなくてもOK

    try:
        json.loads(path.read_text(encoding="utf-8"))
        return True
    except json.JSONDecodeError:
        raise StructureCheckError(f"[JSONError] JSON構文エラー: {path}")


def run_structure_check(verbose=True):
    base = Path(__file__).resolve().parent
    commander_file = base / "commander.py"
    config_file = base / "config.json"  # 任意（あればチェック）
    daemon_config = base.parent / "daemon_config.json"

    if verbose:
        print("[StructureCheck] 開始")

    # ファイル存在チェック
    check_file_exists(commander_file, "Commander file")

    # JSON構文チェック（任意ファイル）
    check_json_file(config_file)
    check_json_file(daemon_config)

    # モジュール読み込み
    module = check_module_import(commander_file, "no_stall_ai.no_stall.commander")

    # 必須関数チェック
    check_required_functions(
        module,
        ["run_clarify_commit_flow", "run_parallel_commit_flow"]
    )

    if verbose:
        print("[StructureCheck] OK - すべて正常")
    return True














