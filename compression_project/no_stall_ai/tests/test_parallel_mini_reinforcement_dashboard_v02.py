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


build_parallel_mini_reinforcement_dashboard = _load_symbol(
    "no_stall/dashboard/build_parallel_mini_reinforcement_dashboard_v02.py",
    "no_stall_ai.no_stall.dashboard.build_parallel_mini_reinforcement_dashboard_v02",
    "build_parallel_mini_reinforcement_dashboard",
)
moving_average = _load_symbol(
    "no_stall/dashboard/build_parallel_mini_reinforcement_dashboard_v02.py",
    "no_stall_ai.no_stall.dashboard.build_parallel_mini_reinforcement_dashboard_v02",
    "moving_average",
)


def test_parallel_mini_reinforcement_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "parallel_cycle_history_v02.jsonl"
    rows = [
        {
            "timestamp": "2026-02-20T10:00:00+00:00",
            "global_c_index": 0.62,
            "fallback_used": False,
            "dropped_views_count": 1,
        },
        {
            "timestamp": "2026-02-20T11:00:00+00:00",
            "global_c_index": 0.74,
            "fallback_used": True,
            "dropped_views_count": 2,
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "parallel_mini_reinforcement_dashboard_v02.html"
    out_json = tmp_path / "parallel_mini_reinforcement_dashboard_v02.json"

    summary = build_parallel_mini_reinforcement_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    html = out_html.read_text(encoding="utf-8")
    assert "Mini Reinforcement Trend (v0.2)" in html
    assert "latest_global_c_index" in html
    assert "window-7" in html and "window-30" in html
    assert "chart-cindex" in html
    assert "drawThresholdLine" in html
    assert summary["sample_count"] == 2
    assert summary["fallback_rate"] == 0.5
    assert "thresholds" in summary
    assert summary["thresholds"]["c_index"]["warning"] == 0.5
    assert "moving_average" in summary


def test_moving_average_generation() -> None:
    values = [0.5, 0.6, 0.7, 0.8]
    ma3 = moving_average(values, 3)
    assert len(ma3) == 2
    assert round(ma3[0], 6) == round((0.5 + 0.6 + 0.7) / 3.0, 6)
    assert round(ma3[1], 6) == round((0.6 + 0.7 + 0.8) / 3.0, 6)
