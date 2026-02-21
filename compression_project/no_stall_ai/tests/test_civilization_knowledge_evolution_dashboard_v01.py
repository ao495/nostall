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


build_civilization_knowledge_evolution_dashboard = _load_symbol(
    "no_stall/dashboard/build_civilization_knowledge_evolution_dashboard_v01.py",
    "no_stall_ai.no_stall.dashboard.build_civilization_knowledge_evolution_dashboard_v01",
    "build_civilization_knowledge_evolution_dashboard",
)


def test_knowledge_evolution_dashboard_builds_outputs(tmp_path: Path) -> None:
    history = tmp_path / "loop_history_v01.jsonl"
    rows = [
        {
            "timestamp": "2026-02-21T10:00:00+00:00",
            "cycle_id": 1,
            "knowledge_evolution": {
                "mode": "refine_concepts",
                "fitness_score": 0.66,
                "mutations": ["merge_duplicate_concepts", "normalize_alias_clusters"],
                "signals": {
                    "coherence": 0.72,
                    "redundancy_pressure": 0.18,
                    "novelty_pressure": 0.33,
                    "stability": 0.84,
                    "meta_alignment": 0.79,
                },
                "reason": ["redundancy_high"],
            },
        },
        {
            "timestamp": "2026-02-21T11:00:00+00:00",
            "cycle_id": 2,
            "knowledge_evolution": {
                "mode": "consolidate_knowledge",
                "fitness_score": 0.71,
                "mutations": ["strengthen_core_concepts"],
                "signals": {
                    "coherence": 0.78,
                    "redundancy_pressure": 0.12,
                    "novelty_pressure": 0.27,
                    "stability": 0.88,
                    "meta_alignment": 0.82,
                },
                "reason": ["default_consolidation"],
            },
        },
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    out_html = tmp_path / "civilization_knowledge_evolution_dashboard_v01.html"
    out_json = tmp_path / "civilization_knowledge_evolution_dashboard_v01.json"
    summary = build_civilization_knowledge_evolution_dashboard(
        history_jsonl=str(history),
        output_html=str(out_html),
        output_json=str(out_json),
        window_days=365,
    )
    assert out_html.exists()
    assert out_json.exists()
    assert summary["sample_count"] == 2
    assert summary["latest_mode"] == "consolidate_knowledge"
    assert "mutation_type_count" in summary
    assert summary["mutation_type_count"].get("merge_duplicate_concepts", 0) == 1

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Knowledge Evolution Timeline (Day7.5 v0.1)" in html
    assert "chart-knowledge-mode" in html
    assert "chart-knowledge-fitness" in html
    assert "chart-knowledge-mutations" in html
