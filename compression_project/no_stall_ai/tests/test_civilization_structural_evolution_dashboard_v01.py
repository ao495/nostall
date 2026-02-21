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


build_civilization_structural_evolution_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_structural_evolution_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_structural_evolution_dashboard_v01",
    "build_civilization_structural_evolution_dashboard",
)


def test_structural_evolution_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "structural_evolution": {
                "mode": "expand_views",
                "fitness_score": 0.82,
                "modifiers": {"enable_new_views": True},
                "signals": {
                    "view_utilization": 0.83,
                    "correction_resilience": 0.91,
                    "fuse_efficiency": 0.88,
                    "policy_alignment": 0.92,
                    "volatility": 0.11,
                },
                "reason": ["fitness_high_and_stable"],
            },
        },
        {
            "timestamp": "2026-02-21T11:00:00+00:00",
            "cycle_id": 2,
            "structural_evolution": {
                "mode": "micro_tune",
                "fitness_score": 0.64,
                "modifiers": {"minor_weight_shift": True},
                "signals": {
                    "view_utilization": 0.71,
                    "correction_resilience": 0.78,
                    "fuse_efficiency": 0.69,
                    "policy_alignment": 0.81,
                    "volatility": 0.23,
                },
                "reason": ["default_micro_tune"],
            },
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_structural_evolution_dashboard_v01.html"
    out_json = tmp_path / "civilization_structural_evolution_dashboard_v01.json"
    summary = build_civilization_structural_evolution_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 2
    assert summary["latest_mode"] == "micro_tune"
    assert "modifier_activity" in summary

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Structural Evolution Timeline (Day6.5 v0.1)" in html
    assert "chart-structural-mode" in html
    assert "chart-structural-fitness" in html
    assert "chart-structural-modifiers" in html

