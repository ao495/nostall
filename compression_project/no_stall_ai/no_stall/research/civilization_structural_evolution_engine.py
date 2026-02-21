"""Civilization Structural-Evolution engine (44th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _norm3(signal: float, constraint: float, delta: float) -> Dict[str, float]:
    s = abs(signal) + abs(constraint) + abs(delta)
    if s <= 1e-9:
        return {"signal": 0.0, "constraint": 0.0, "delta": 0.0}
    return {
        "signal": round(signal / s, 4),
        "constraint": round(constraint / s, 4),
        "delta": round(delta / s, 4),
    }


def build_structural_evolution(
    structural_intelligence: Dict[str, Any],
    meta_causality: Dict[str, Any],
    causal_decision: Dict[str, Any],
    multiagent: Dict[str, Any],
    autoexecutor: Dict[str, Any],
    adaptive_loop: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    structural_score = _safe_float(structural_intelligence.get("structural_score"), 0.0)
    structure_pattern = str(structural_intelligence.get("structure_pattern", "Fragmented"))
    weak_points = structural_intelligence.get("weak_points", [])
    if not isinstance(weak_points, list):
        weak_points = []
    weak_points_count = len(weak_points)

    structural_pressure = _clip(1.0 - structural_score, 0.0, 1.0)
    weak_point_pressure = _clip(weak_points_count / 5.0, 0.0, 1.0)

    trend_rate = _safe_float(adaptive_loop.get("cycle_trend", {}).get("rate"), 0.0)
    decision_strength = _safe_float(causal_decision.get("decision_strength"), 0.0)
    multi_conflict = _safe_float(multiagent.get("conflict_level"), 1.0)
    risk_level = str(autoexecutor.get("risk_level", "High"))
    if risk_level not in {"Low", "Medium", "High"}:
        risk_level = "High"

    top_edges = meta_causality.get("top_edges", []) if isinstance(meta_causality.get("top_edges"), list) else []
    top_edge = top_edges[0] if top_edges and isinstance(top_edges[0], dict) else {}
    top_corr = _safe_float(top_edge.get("evidence", {}).get("corr"), 0.0)
    negative_chain = top_corr < -0.2

    if structure_pattern in {"Fragmented", "Sparse"} and trend_rate > 0.05 and risk_level != "High":
        evolution_phase = "Expand"
    elif structure_pattern == "Overdense" or multi_conflict > 0.75:
        evolution_phase = "Contract"
    elif negative_chain or multi_conflict > 0.6:
        evolution_phase = "Rewire"
    elif structure_pattern in {"Fragmented", "Linear-Stack"} and multi_conflict > 0.45 and trend_rate > 0:
        evolution_phase = "Hybrid"
    else:
        evolution_phase = "None"

    signal = trend_rate * 0.4 + decision_strength * 0.3
    constraint = weak_point_pressure * 0.5
    delta = structural_pressure * 0.4
    evolution_vector = _norm3(signal, constraint, delta)

    rewire_actions: List[Dict[str, Any]] = []
    expand_actions: List[Dict[str, Any]] = []
    contract_actions: List[Dict[str, Any]] = []

    if evolution_phase in {"Rewire", "Hybrid"}:
        rewire_actions = [
            {"action": "cut_high_conflict_edges", "weight": round(_clip(multi_conflict, 0.0, 1.0), 4)},
            {"action": "remove_low_causality_paths", "weight": round(_clip(1.0 - _safe_float(top_edge.get("causality"), 0.0), 0.0, 1.0), 4)},
            {"action": "add_core_shortcuts", "weight": round(_clip(structural_pressure * 0.7, 0.0, 1.0), 4)},
        ]
    if evolution_phase in {"Expand", "Hybrid"}:
        expand_actions = [
            {"action": "spawn_potential_nodes", "weight": round(_clip(max(0.0, trend_rate) + 0.3, 0.0, 1.0), 4)},
            {"action": "expand_high_delta_regions", "weight": round(_clip(delta, 0.0, 1.0), 4)},
        ]
    if evolution_phase == "Contract":
        contract_actions = [
            {"action": "prune_redundant_nodes", "weight": round(_clip(multi_conflict + 0.2, 0.0, 1.0), 4)},
            {"action": "compact_overdense_regions", "weight": round(_clip(structural_pressure + 0.1, 0.0, 1.0), 4)},
        ]

    structural_pressure_reduction = _clip(0.6 * structural_pressure, 0.0, 1.0)
    conflict_reduction = _clip(0.8 * (1.0 - multi_conflict), 0.0, 1.0)
    cycle_rate_improvement = _clip(0.5 + trend_rate, 0.0, 1.0)
    stability_gain = _clip(0.4 + _safe_float(adaptive_loop.get("homeostasis_score"), 0.0), 0.0, 1.0)
    expected_ci_gain = _clip(
        0.25 * structural_pressure_reduction
        + 0.25 * conflict_reduction
        + 0.25 * cycle_rate_improvement
        + 0.25 * stability_gain,
        0.0,
        1.0,
    )

    if risk_level == "High":
        expected_ci_gain = round(_clip(expected_ci_gain * 0.85, 0.0, 1.0), 4)
    else:
        expected_ci_gain = round(expected_ci_gain, 4)

    output = {
        "timestamp": ts,
        "evolution_phase": evolution_phase,
        "structural_pressure": round(structural_pressure, 4),
        "weak_point_pressure": round(weak_point_pressure, 4),
        "evolution_vector": evolution_vector,
        "rewire_actions": rewire_actions,
        "expand_actions": expand_actions,
        "contract_actions": contract_actions,
        "expected_ci_gain": expected_ci_gain,
        "risk_level": risk_level,
    }

    action_weights = rewire_actions + expand_actions + contract_actions
    action_weights.sort(key=lambda x: _safe_float(x.get("weight"), 0.0), reverse=True)
    actions = {
        "timestamp": ts,
        "evolution_phase": evolution_phase,
        "top_actions": action_weights[:5],
        "generation_shift_suggestion": round(_safe_float(structural_intelligence.get("generation_shift_suggestion"), 0.0), 4),
        "source_pattern": structure_pattern,
    }

    summary = {
        "evolution_phase": evolution_phase,
        "structural_pressure": output["structural_pressure"],
        "weak_point_pressure": output["weak_point_pressure"],
        "expected_ci_gain": expected_ci_gain,
        "risk_level": risk_level,
        "top_action": action_weights[0]["action"] if action_weights else "",
    }
    return {"output": output, "actions": actions, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Structural-Evolution engine.")
    parser.add_argument("--civilization-structural-intelligence-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-multiagent-output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--civilization-autoexecutor-output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    parser.add_argument("--civilization-adaptive-loop-output-json", default="no_stall/research/civilization_adaptive_loop_output.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--output-actions-json", default="no_stall/research/civilization_structural_evolution_actions.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_structural_evolution_summary.json")
    args = parser.parse_args()

    rows = build_structural_evolution(
        structural_intelligence=_read_json(Path(args.civilization_structural_intelligence_json)),
        meta_causality=_read_json(Path(args.civilization_meta_causality_json)),
        causal_decision=_read_json(Path(args.civilization_causal_decision_json)),
        multiagent=_read_json(Path(args.civilization_multiagent_output_json)),
        autoexecutor=_read_json(Path(args.civilization_autoexecutor_output_json)),
        adaptive_loop=_read_json(Path(args.civilization_adaptive_loop_output_json)),
    )

    p_out = Path(args.output_json)
    p_actions = Path(args.output_actions_json)
    p_summary = Path(args.output_summary_json)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_actions.write_text(json.dumps(rows["actions"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_structural_evolution_json={p_out}")
    print(f"civilization_structural_evolution_actions_json={p_actions}")
    print(f"civilization_structural_evolution_summary_json={p_summary}")


if __name__ == "__main__":
    main()
