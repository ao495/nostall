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


detect_correction_trigger = _load_symbol(
    "no_stall/loop/loop_correction_v03.py",
    "no_stall_ai.no_stall.loop.loop_correction_v03",
    "detect_correction_trigger",
)
run_civilization_loop_v01 = _load_symbol(
    "no_stall/loop/run_civilization_loop_v01.py",
    "no_stall_ai.no_stall.loop.run_civilization_loop_v01",
    "run_civilization_loop_v01",
)


def _row(c_index: float, fallback_rate: float, dropped: int, mode: str = "normal") -> dict:
    return {
        "explore": {"dropped_views_count": dropped},
        "reinforce": {"latest_global_c_index": c_index, "fallback_rate": fallback_rate},
        "plan": {"mode": mode},
    }


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def test_detect_correction_trigger_cindex_down_streak() -> None:
    history = [
        _row(0.72, 0.10, 0),
        _row(0.65, 0.12, 0),
        _row(0.58, 0.13, 1),
    ]
    trends = {"c_index": "down", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.02, "fallback_var": 0.0, "dropped_var": 0.0}
    triggered, reasons = detect_correction_trigger(history, trends, variance)
    assert triggered is True
    assert "c_index_down_streak" in reasons


def test_detect_correction_trigger_variance_spike() -> None:
    history = [_row(0.70, 0.10, 0), _row(0.69, 0.11, 1), _row(0.68, 0.12, 1)]
    trends = {"c_index": "flat", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.13, "fallback_var": 0.0, "dropped_var": 0.0}
    triggered, reasons = detect_correction_trigger(history, trends, variance)
    assert triggered is True
    assert "variance_spike" in reasons


def test_correction_plan_overrides_loop_plan(tmp_path: Path) -> None:
    state = tmp_path / "loop_state_v01.json"
    history = tmp_path / "loop_history_v01.jsonl"
    explore = tmp_path / "parallel_cycle_report_v02.json"
    reinforce = tmp_path / "parallel_mini_reinforcement_dashboard_v02.json"

    history.parent.mkdir(parents=True, exist_ok=True)
    with history.open("w", encoding="utf-8") as fp:
        fp.write(
            json.dumps(
                {
                    "cycle_id": 1,
                    "explore": {"dropped_views_count": 0},
                    "reinforce": {"latest_global_c_index": 0.72, "fallback_rate": 0.08},
                    "plan": {"mode": "normal"},
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        fp.write(
            json.dumps(
                {
                    "cycle_id": 2,
                    "explore": {"dropped_views_count": 0},
                    "reinforce": {"latest_global_c_index": 0.64, "fallback_rate": 0.09},
                    "plan": {"mode": "normal"},
                },
                ensure_ascii=False,
            )
            + "\n"
        )

    _write_json(
        explore,
        {
            "views": ["abstract", "implementation", "counterexample"],
            "global": {
                "global_c_index": 0.55,
                "flags": {"fallback_used": False},
                "fuse_details": {"dropped_views": []},
            },
        },
    )
    _write_json(
        reinforce,
        {
            "latest_global_c_index": 0.56,
            "fallback_rate": 0.10,
            "avg_dropped_views_count": 0.0,
        },
    )

    result = run_civilization_loop_v01(
        state_path=str(state),
        history_path=str(history),
        explore_json=str(explore),
        reinforce_json=str(reinforce),
        return_dict=True,
    )
    assert isinstance(result, dict)
    assert result["plan"]["mode"] == "recalibrate"
    row = result.get("row", {})
    correction = row.get("correction", {})
    assert correction.get("triggered") is True
