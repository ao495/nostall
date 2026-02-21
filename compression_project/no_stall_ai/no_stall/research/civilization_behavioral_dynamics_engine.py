"""Civilization Behavioral-Dynamics engine (47th line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _norm_weights(a: float, b: float, c: float) -> Dict[str, float]:
    s = a + b + c
    if s <= 1e-9:
        return {"alpha": 0.34, "beta": 0.33, "gamma": 0.33}
    return {"alpha": a / s, "beta": b / s, "gamma": c / s}


def _norm_vec(v: Dict[str, float]) -> Dict[str, float]:
    m = max(abs(v.get("signal", 0.0)), abs(v.get("constraint", 0.0)), abs(v.get("delta", 0.0)), 1e-9)
    return {
        "signal": round(v.get("signal", 0.0) / m, 4),
        "constraint": round(v.get("constraint", 0.0) / m, 4),
        "delta": round(v.get("delta", 0.0) / m, 4),
    }


def _phase(field_phase: str) -> str:
    m = {
        "Tension": "Stabilize",
        "Disorder": "Reconstruct",
        "Align": "Expand",
        "Collapse": "PreserveCore",
    }
    return m.get(field_phase, "Stabilize")


def _actions(behavior_phase: str, vector: Dict[str, float], field_strength: float, tension_norm: float) -> List[Dict[str, Any]]:
    if behavior_phase == "Stabilize":
        return [
            {"action": "damp_tension_oscillation", "strength": round(_clip(0.5 * tension_norm, 0.0, 1.0), 4)},
            {"action": "increase_repair_bias", "strength": round(_clip(0.3 + 0.4 * field_strength, 0.0, 1.0), 4)},
            {"action": "limit_delta_spike", "strength": round(_clip(abs(vector.get("delta", 0.0)) * 0.5, 0.0, 1.0), 4)},
        ]
    if behavior_phase == "Reconstruct":
        return [
            {"action": "reconstruct_causal_paths", "strength": round(_clip(0.45 + 0.3 * field_strength, 0.0, 1.0), 4)},
            {"action": "rebuild_cluster_bridges", "strength": round(_clip(0.35 + abs(vector.get("constraint", 0.0)) * 0.3, 0.0, 1.0), 4)},
        ]
    if behavior_phase == "Expand":
        return [
            {"action": "expand_coherent_frontier", "strength": round(_clip(0.4 + abs(vector.get("signal", 0.0)) * 0.4, 0.0, 1.0), 4)},
            {"action": "amplify_growth_flow", "strength": round(_clip(0.25 + abs(vector.get("delta", 0.0)) * 0.35, 0.0, 1.0), 4)},
        ]
    return [
        {"action": "preserve_core_paths", "strength": round(_clip(0.4 + 0.3 * field_strength, 0.0, 1.0), 4)},
        {"action": "freeze_risky_branches", "strength": round(_clip(0.3 + 0.4 * tension_norm, 0.0, 1.0), 4)},
    ]


def build_behavioral_dynamics(
    structural_field: Dict[str, Any],
    structural_coherence: Dict[str, Any],
    structural_evolution: Dict[str, Any],
    structural_intelligence: Dict[str, Any],
    lattice: Dict[str, Any],
    navigation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    field_strength = _clip(_safe_float(structural_field.get("field_strength"), 0.0), 0.0, 1.0)
    field_phase = str(structural_field.get("field_phase", "Collapse"))
    tension = structural_field.get("tension_tensor", {}) if isinstance(structural_field.get("tension_tensor"), dict) else {}
    tension_norm = _safe_float(structural_field.get("tension_tensor_norm"), 0.0)

    # -∇Tension proxy from tensor rows
    grad_tension = {
        "signal": -(_safe_float(tension.get("xx"), 0.0) + _safe_float(tension.get("xy"), 0.0) + _safe_float(tension.get("xz"), 0.0)) / 3.0,
        "constraint": -(_safe_float(tension.get("yx"), 0.0) + _safe_float(tension.get("yy"), 0.0) + _safe_float(tension.get("yz"), 0.0)) / 3.0,
        "delta": -(_safe_float(tension.get("zx"), 0.0) + _safe_float(tension.get("zy"), 0.0) + _safe_float(tension.get("zz"), 0.0)) / 3.0,
    }

    fracture = _clip(_safe_float(structural_coherence.get("fracture_score"), 0.0), 0.0, 1.0)
    harmony = _clip(_safe_float(structural_coherence.get("cluster_harmony"), 0.0), 0.0, 1.0)
    entropy = _clip(_safe_float(structural_coherence.get("entropy_score"), 0.0), 0.0, 1.0)

    cohesion_field = structural_field.get("cohesion_field", {}) if isinstance(structural_field.get("cohesion_field"), dict) else {}
    cohesion_avg = sum((_safe_float(v, 0.0) for v in cohesion_field.values())) / max(1, len(cohesion_field))
    cohesion_grad = {
        "signal": cohesion_avg * (1.0 - fracture),
        "constraint": cohesion_avg * harmony,
        "delta": cohesion_avg * (1.0 - entropy),
    }

    potential_field = structural_field.get("potential_field", {}) if isinstance(structural_field.get("potential_field"), dict) else {}
    potential_flow = {
        "signal": _safe_float(potential_field.get("signal"), 0.0),
        "constraint": _safe_float(potential_field.get("constraint"), 0.0),
        "delta": _safe_float(potential_field.get("delta"), 0.0),
    }

    # alpha, beta, gamma from field strength
    alpha = _clip(0.45 + 0.35 * field_strength, 0.05, 0.9)
    beta = _clip(0.35 - 0.15 * field_strength, 0.05, 0.8)
    gamma = _clip(1.0 - alpha - beta, 0.05, 0.7)
    w = _norm_weights(alpha, beta, gamma)

    behavior_raw = {
        "signal": w["alpha"] * grad_tension["signal"] + w["beta"] * cohesion_grad["signal"] + w["gamma"] * potential_flow["signal"],
        "constraint": w["alpha"] * grad_tension["constraint"] + w["beta"] * cohesion_grad["constraint"] + w["gamma"] * potential_flow["constraint"],
        "delta": w["alpha"] * grad_tension["delta"] + w["beta"] * cohesion_grad["delta"] + w["gamma"] * potential_flow["delta"],
    }
    behavior_vector = _norm_vec(behavior_raw)
    behavior_strength = round(_clip(math.sqrt(sum((float(v) ** 2 for v in behavior_vector.values()))) / math.sqrt(3), 0.0, 1.0), 4)

    behavior_phase = _phase(field_phase)
    behavior_actions = _actions(behavior_phase, behavior_vector, field_strength, tension_norm)
    behavior_actions.sort(key=lambda x: _safe_float(x.get("strength"), 0.0), reverse=True)

    expected_ci_gain = round(
        _clip(
            0.35 * _clip(1.0 - field_strength, 0.0, 1.0)
            + 0.30 * _clip(1.0 - entropy, 0.0, 1.0)
            + 0.20 * behavior_strength
            + 0.15 * _clip(_safe_float(structural_evolution.get("expected_ci_gain"), 0.0), 0.0, 1.0),
            0.0,
            1.0,
        ),
        4,
    )

    output = {
        "timestamp": ts,
        "behavior_phase": behavior_phase,
        "field_phase": field_phase,
        "weights": {k: round(v, 4) for k, v in w.items()},
        "gradient_tension": {k: round(v, 4) for k, v in grad_tension.items()},
        "cohesion_gradient": {k: round(v, 4) for k, v in cohesion_grad.items()},
        "potential_flow": {k: round(v, 4) for k, v in potential_flow.items()},
        "behavior_vector": behavior_vector,
        "behavior_strength": behavior_strength,
        "actions": behavior_actions,
        "expected_ci_gain": expected_ci_gain,
    }

    actions_output = {
        "timestamp": ts,
        "behavior_phase": behavior_phase,
        "top_actions": behavior_actions[:5],
        "action_count": len(behavior_actions),
        "dominant_axis": max(behavior_vector, key=lambda k: abs(behavior_vector[k])) if behavior_vector else "",
    }

    summary = {
        "behavior_phase": behavior_phase,
        "field_phase": field_phase,
        "behavior_strength": behavior_strength,
        "expected_ci_gain": expected_ci_gain,
        "top_action": behavior_actions[0]["action"] if behavior_actions else "",
    }
    history_row = {
        "timestamp": ts,
        "behavior_phase": behavior_phase,
        "behavior_strength": behavior_strength,
        "expected_ci_gain": expected_ci_gain,
        "top_action": summary["top_action"],
    }
    return {"output": output, "actions": actions_output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Behavioral-Dynamics engine.")
    parser.add_argument("--civilization-structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--civilization-structural-coherence-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--civilization-structural-evolution-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--civilization-structural-intelligence-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--output-actions-json", default="no_stall/research/civilization_behavioral_dynamics_actions.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_behavioral_dynamics_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_behavioral_dynamics_history.jsonl")
    args = parser.parse_args()

    rows = build_behavioral_dynamics(
        structural_field=_read_json(Path(args.civilization_structural_field_json)),
        structural_coherence=_read_json(Path(args.civilization_structural_coherence_json)),
        structural_evolution=_read_json(Path(args.civilization_structural_evolution_json)),
        structural_intelligence=_read_json(Path(args.civilization_structural_intelligence_json)),
        lattice=_read_json(Path(args.civilization_lattice_json)),
        navigation=_read_json(Path(args.civilization_navigation_json)),
    )

    p_out = Path(args.output_json)
    p_actions = Path(args.output_actions_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_actions.write_text(json.dumps(rows["actions"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_behavioral_dynamics_json={p_out}")
    print(f"civilization_behavioral_dynamics_actions_json={p_actions}")
    print(f"civilization_behavioral_dynamics_summary_json={p_summary}")
    print(f"civilization_behavioral_dynamics_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
