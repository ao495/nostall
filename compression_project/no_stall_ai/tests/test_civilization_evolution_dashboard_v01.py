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


build_civilization_evolution_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_evolution_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_evolution_dashboard_v01",
    "build_civilization_evolution_dashboard",
)
strategy_to_color = _load_symbol(
    "no_stall/dashboard/build_civilization_evolution_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_evolution_dashboard_v01",
    "strategy_to_color",
)


def test_evolution_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "plan": {"mode": "risk_taking"},
            "reinforce": {"latest_global_c_index": 0.68, "fallback_rate": 0.05},
            "variance": {"c_index_var": 0.01},
            "correction": {"triggered": False},
            "evolution": {"mode": "expansion", "strategy_score": 0.81},
        },
        {
            "timestamp": "2026-02-21T11:00:00+00:00",
            "cycle_id": 2,
            "plan": {"mode": "normal"},
            "reinforce": {"latest_global_c_index": 0.66, "fallback_rate": 0.07},
            "variance": {"c_index_var": 0.03},
            "correction": {"triggered": True},
            "evolution": {"mode": "stabilization", "strategy_score": 0.72},
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_evolution_dashboard_v01.html"
    out_json = tmp_path / "civilization_evolution_dashboard_v01.json"
    summary = build_civilization_evolution_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 2
    assert summary["latest_strategy"] == "stabilization"
    assert "timeline" in summary
    assert len(summary["timeline"]) == 2

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Evolution Timeline (Day4.5 v0.1)" in html
    assert "drawEvolutionStrategyTimeline" in html
    assert "drawLongTrendView" in html
    assert "drawPolicyEvolutionCorrelation" in html


def test_strategy_color_mapping() -> None:
    assert strategy_to_color("expansion") == "#2563eb"
    assert strategy_to_color("consolidation") == "#16a34a"
    assert strategy_to_color("stabilization") == "#f59e0b"
    assert strategy_to_color("reconstruction") == "#dc2626"
    assert strategy_to_color("unknown") == "#64748b"
