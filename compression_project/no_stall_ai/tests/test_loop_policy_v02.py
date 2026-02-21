from __future__ import annotations

import importlib.util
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
    if "no_stall_ai.no_stall.loop" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall.loop")
        pkg.__path__ = [str(base / "no_stall" / "loop")]
        sys.modules["no_stall_ai.no_stall.loop"] = pkg

    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


extract_loop_trends = _load_symbol(
    "no_stall/loop/loop_policy_v02.py",
    "no_stall_ai.no_stall.loop.loop_policy_v02",
    "extract_loop_trends",
)
generate_next_plan_v02 = _load_symbol(
    "no_stall/loop/loop_policy_v02.py",
    "no_stall_ai.no_stall.loop.loop_policy_v02",
    "generate_next_plan_v02",
)
evaluate_safe_mode_v02 = _load_symbol(
    "no_stall/loop/loop_policy_v02.py",
    "no_stall_ai.no_stall.loop.loop_policy_v02",
    "evaluate_safe_mode_v02",
)


def _row(c_index: float, fallback_rate: float, dropped: int) -> dict:
    return {
        "explore": {"dropped_views_count": dropped},
        "reinforce": {"latest_global_c_index": c_index, "fallback_rate": fallback_rate},
    }


def test_extract_loop_trends_direction() -> None:
    rows = [
        _row(0.51, 0.35, 3),
        _row(0.55, 0.28, 2),
        _row(0.61, 0.20, 1),
        _row(0.66, 0.14, 1),
        _row(0.70, 0.10, 0),
    ]
    trends = extract_loop_trends(rows, max_rows=5)
    assert trends["c_index"] in {"up", "up_fast"}
    assert trends["fallback"] in {"down", "down_fast"}
    assert trends["dropped"] in {"down", "down_fast"}


def test_generate_next_plan_v02_changes_by_trend() -> None:
    reinforce = {"latest_global_c_index": 0.72, "fallback_rate": 0.08}
    trends = {"c_index": "up", "fallback": "flat", "dropped": "down"}
    variance = {"c_index_var": 0.01, "fallback_var": 0.0, "dropped_var": 0.0}
    plan, score = generate_next_plan_v02(reinforce, trends, variance)
    assert plan["mode"] in {"risk_taking", "normal"}
    assert plan["policy_version"] == "v0.2"
    assert isinstance(score, float)


def test_evaluate_safe_mode_v02_by_variance() -> None:
    reinforce = {"latest_global_c_index": 0.6, "fallback_rate": 0.1}
    trends = {"c_index": "flat", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.13, "fallback_var": 0.01, "dropped_var": 0.0}
    assert evaluate_safe_mode_v02(reinforce, trends, variance) is True

