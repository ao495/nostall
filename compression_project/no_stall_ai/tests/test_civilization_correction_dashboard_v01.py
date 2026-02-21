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


build_civilization_correction_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_correction_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_correction_dashboard_v01",
    "build_civilization_correction_dashboard",
)
compute_effect_score = _load_symbol(
    "no_stall/dashboard/build_civilization_correction_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_correction_dashboard_v01",
    "compute_effect_score",
)


def test_correction_timeline_parsing(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "reinforce": {"latest_global_c_index": 0.41, "fallback_rate": 0.32},
            "variance": {"c_index_var": 0.14},
            "correction": {
                "triggered": True,
                "trigger_reason": ["c_index_down_streak", "variance_spike"],
                "actions": ["rebuild_views_minimal", "reduce_fuse_threshold"],
                "effect": {"post_cindex": 0.63, "post_fallback": 0.10},
            },
            "safe_mode": False,
        }
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    out_html = tmp_path / "civilization_correction_dashboard_v01.html"
    out_json = tmp_path / "civilization_correction_dashboard_v01.json"
    summary = build_civilization_correction_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 1
    assert summary["triggered_count"] == 1
    tl = summary["timeline"]
    assert len(tl) == 1
    assert tl[0]["correction_triggered"] is True
    assert "c_index_down_streak" in tl[0]["trigger_reason"]


def test_correction_effect_score_calculation() -> None:
    pre = {"c_index": 0.41, "fallback_rate": 0.32, "variance": 0.14}
    post = {"c_index": 0.63, "fallback_rate": 0.10, "variance": 0.04}
    score = compute_effect_score(pre, post)
    assert score > 0


def test_html_includes_correction_draw_functions(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "reinforce": {"latest_global_c_index": 0.55, "fallback_rate": 0.12},
            "variance": {"c_index_var": 0.05},
            "correction": {"triggered": False, "trigger_reason": [], "actions": []},
            "safe_mode": False,
        }
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    out_html = tmp_path / "civilization_correction_dashboard_v01.html"
    build_civilization_correction_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json="",
        window_days=7,
    )
    html = out_html.read_text(encoding="utf-8")
    assert "drawTriggerTimeline" in html
    assert "drawRecoveryChart" in html
    assert "drawEffectScoreChart" in html
