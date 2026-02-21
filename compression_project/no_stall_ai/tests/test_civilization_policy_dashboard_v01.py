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


build_civilization_policy_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_policy_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_policy_dashboard_v01",
    "build_civilization_policy_dashboard",
)
mode_to_color = _load_symbol(
    "no_stall/dashboard/build_civilization_policy_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_policy_dashboard_v01",
    "mode_to_color",
)


def test_policy_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-20T10:00:00+00:00",
            "cycle_id": 1,
            "plan": {"mode": "normal"},
            "plan_score": 0.1,
            "trend": {"c_index": "up", "fallback": "flat", "dropped": "down"},
            "variance": {"c_index_var": 0.01, "fallback_var": 0.0, "dropped_var": 0.0},
            "zero_inference_refine_summary": {
                "iterations": 2,
                "initial_drift": 0.22,
                "final_drift": 0.19,
                "drift_delta": 0.03,
            },
            "safe_mode": False,
        },
        {
            "timestamp": "2026-02-20T11:00:00+00:00",
            "cycle_id": 2,
            "plan": {"mode": "risk_taking"},
            "plan_score": 1.3,
            "trend": {"c_index": "up", "fallback": "down", "dropped": "flat"},
            "variance": {"c_index_var": 0.02, "fallback_var": 0.01, "dropped_var": 0.0},
            "zero_inference_refine_summary": {
                "iterations": 3,
                "initial_drift": 0.20,
                "final_drift": 0.14,
                "drift_delta": 0.06,
            },
            "safe_mode": False,
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_policy_dashboard_v01.html"
    out_json = tmp_path / "civilization_policy_dashboard_v01.json"
    summary = build_civilization_policy_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 2
    assert summary["latest_plan_mode"] == "risk_taking"
    assert "timeline" in summary

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Policy Timeline (Day2.5 v0.1)" in html
    assert "drawPlanModeTimeline" in html
    assert "drawPlanScoreChart" in html
    assert "drawTrendTimeline" in html
    assert "drawRefinementChart" in html
    assert summary["latest_refine_iterations"] == 3
    assert summary["latest_refine_final_drift"] == 0.14


def test_mode_color_mapping() -> None:
    assert mode_to_color("risk_taking") == "#2563eb"
    assert mode_to_color("conservative") == "#f59e0b"
    assert mode_to_color("unknown") == "#94a3b8"


def test_safe_mode_reflected_in_timeline_json(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-20T10:00:00+00:00",
            "cycle_id": 1,
            "plan": {"mode": "halt"},
            "plan_score": -2.0,
            "trend": {"c_index": "down_fast", "fallback": "up_fast", "dropped": "up"},
            "variance": {"c_index_var": 0.2, "fallback_var": 0.1, "dropped_var": 1.0},
            "zero_inference_refine_summary": {
                "iterations": 1,
                "initial_drift": 0.5,
                "final_drift": 0.5,
                "drift_delta": 0.0,
            },
            "safe_mode": True,
        }
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_policy_dashboard_v01.html"
    out_json = tmp_path / "civilization_policy_dashboard_v01.json"
    summary = build_civilization_policy_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=7,
    )
    tl = summary["timeline"]
    assert len(tl) == 1
    assert tl[0]["safe_mode"] is True
    assert tl[0]["plan_mode"] == "halt"
    assert tl[0]["zero_refine"]["iterations"] == 1
    assert summary["safe_mode_count"] == 1
