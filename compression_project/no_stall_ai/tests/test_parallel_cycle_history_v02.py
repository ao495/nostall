from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path


def _load_symbol(module_relpath: str, module_name: str, symbol_name: str):
    base = Path(__file__).resolve().parents[1]
    module_path = base / module_relpath
    if "no_stall_ai" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai")
        pkg.__path__ = [str(base)]
        sys.modules["no_stall_ai"] = pkg
    if "no_stall_ai.no_stall" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall")
        pkg.__path__ = [str(base / "no_stall")]
        sys.modules["no_stall_ai.no_stall"] = pkg
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


append_parallel_cycle_history = _load_symbol(
    "no_stall/minis/build_parallel_cycle_history_v02.py",
    "no_stall_ai.no_stall.minis.build_parallel_cycle_history_v02",
    "append_parallel_cycle_history",
)


def test_append_parallel_cycle_history_creates_row(tmp_path: Path) -> None:
    report = {
        "version": "v0.2",
        "timestamp": "2026-02-20T21:00:00+00:00",
        "views": ["abstract", "implementation"],
        "global": {
            "global_c_index": 0.73,
            "flags": {"fallback_used": False, "global_instability": False},
            "fuse_details": {"dropped_views": []},
        },
    }
    report_path = tmp_path / "report.json"
    history_path = tmp_path / "history.jsonl"
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")

    result = append_parallel_cycle_history(str(report_path), str(history_path))
    assert result["status"] == "ok"
    assert history_path.exists()
    lines = history_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["global_c_index"] == 0.73
    assert row["fallback_used"] is False
    assert row["dropped_views_count"] == 0
