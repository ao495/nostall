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


build_civilization_meta_policy_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_meta_policy_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_meta_policy_dashboard_v01",
    "build_civilization_meta_policy_dashboard",
)


def test_meta_policy_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "meta_policy": {
                "meta_policy": {
                    "exploration_weight": 0.42,
                    "stability_weight": 0.61,
                    "risk_weight": 0.37,
                    "consolidation_weight": 0.50,
                },
                "meta_policy_reason": ["balanced"],
                "signals": {
                    "exploration_bias": 0.2,
                    "stability_bias": 0.5,
                    "policy_volatility": 0.1,
                    "correction_frequency": 0.0,
                },
            },
        },
        {
            "timestamp": "2026-02-21T11:00:00+00:00",
            "cycle_id": 2,
            "meta_policy": {
                "meta_policy": {
                    "exploration_weight": 0.35,
                    "stability_weight": 0.74,
                    "risk_weight": 0.29,
                    "consolidation_weight": 0.57,
                },
                "meta_policy_reason": ["stability_bias_high"],
                "signals": {
                    "exploration_bias": 0.1,
                    "stability_bias": 0.7,
                    "policy_volatility": 0.05,
                    "correction_frequency": 0.2,
                },
            },
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_meta_policy_dashboard_v01.html"
    out_json = tmp_path / "civilization_meta_policy_dashboard_v01.json"
    summary = build_civilization_meta_policy_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 2
    assert "weights" in summary
    assert len(summary["weights"]["exploration_weight"]) == 2

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Meta-Policy Timeline (Day5.5 v0.1)" in html
    assert "chart-meta-weights" in html
    assert "chart-meta-signals" in html
