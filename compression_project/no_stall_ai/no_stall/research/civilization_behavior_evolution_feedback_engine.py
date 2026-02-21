"""Civilization Behavior->Evolution Feedback engine (48th line)."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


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


def _phase(field_strength: float, tension_norm: float, entropy_score: float, coherence_index: float) -> str:
    if field_strength > 0.65 or tension_norm > 0.55:
        return "Tension"
    if entropy_score > 0.60:
        return "Disorder"
    if coherence_index > 0.70:
        return "Align"
    return "Collapse"


def _dot(a: Dict[str, float], b: Dict[str, float]) -> float:
    return (
        _safe_float(a.get("signal"), 0.0) * _safe_float(b.get("signal"), 0.0)
        + _safe_float(a.get("constraint"), 0.0) * _safe_float(b.get("constraint"), 0.0)
        + _safe_float(a.get("delta"), 0.0) * _safe_float(b.get("delta"), 0.0)
    )


def build_feedback(
    structural_field: Dict[str, Any],
    behavioral: Dict[str, Any],
    behavioral_summary: Dict[str, Any],
    structural_coherence: Dict[str, Any],
    structural_evolution: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    field_strength = _clip(_safe_float(structural_field.get("field_strength"), 0.0), 0.0, 1.0)
    field_phase = str(structural_field.get("field_phase", "Collapse"))
    tension_norm = _clip(_safe_float(structural_field.get("tension_tensor_norm"), 0.0), 0.0, 5.0)
    entropy_score = _clip(_safe_float(structural_coherence.get("entropy_score"), 0.0), 0.0, 1.0)
    coherence_index = _clip(_safe_float(structural_coherence.get("coherence_index"), 0.0), 0.0, 1.0)
    fracture_score = _clip(_safe_float(structural_coherence.get("fracture_score"), 0.0), 0.0, 1.0)

    b = behavioral.get("behavior_vector", {}) if isinstance(behavioral.get("behavior_vector"), dict) else {}
    cgrad = behavioral.get("cohesion_gradient", {}) if isinstance(behavioral.get("cohesion_gradient"), dict) else {}
    pflow = behavioral.get("potential_flow", {}) if isinstance(behavioral.get("potential_flow"), dict) else {}
    w = behavioral.get("weights", {}) if isinstance(behavioral.get("weights"), dict) else {}

    wt = _safe_float(w.get("alpha"), 0.34)
    wc = _safe_float(w.get("beta"), 0.33)
    wp = _safe_float(w.get("gamma"), 0.33)
    s = wt + wc + wp
    if s <= 1e-9:
        wt, wc, wp = 0.34, 0.33, 0.33
    else:
        wt, wc, wp = wt / s, wc / s, wp / s

    dot_c = _dot(b, cgrad)
    dot_p = _dot(b, pflow)
    delta_field = {
        "signal": wt * _safe_float(b.get("signal"), 0.0) + wc * dot_c * _safe_float(cgrad.get("signal"), 0.0) + wp * dot_p * _safe_float(pflow.get("signal"), 0.0),
        "constraint": wt * _safe_float(b.get("constraint"), 0.0) + wc * dot_c * _safe_float(cgrad.get("constraint"), 0.0) + wp * dot_p * _safe_float(pflow.get("constraint"), 0.0),
        "delta": wt * _safe_float(b.get("delta"), 0.0) + wc * dot_c * _safe_float(cgrad.get("delta"), 0.0) + wp * dot_p * _safe_float(pflow.get("delta"), 0.0),
    }
    delta_field = {k: round(v, 4) for k, v in delta_field.items()}
    delta_norm = _clip(math.sqrt(sum((float(v) ** 2 for v in delta_field.values()))) / math.sqrt(3), 0.0, 1.0)

    predicted_cohesion = _clip(
        (sum((_safe_float(v, 0.0) for v in structural_field.get("cohesion_field", {}).values())) / max(1, len(structural_field.get("cohesion_field", {}))))
        + 0.25 * dot_c,
        0.0,
        1.0,
    )
    predicted_field_strength = _clip(field_strength + 0.2 * delta_norm - 0.15 * predicted_cohesion, 0.0, 1.0)
    predicted_tension_norm = _clip(tension_norm + 0.45 * delta_norm - 0.25 * dot_c, 0.0, 5.0)
    predicted_entropy = _clip(entropy_score + 0.18 * abs(dot_p) - 0.12 * dot_c, 0.0, 1.0)
    predicted_coherence = _clip(coherence_index + 0.2 * dot_c - 0.15 * abs(dot_p) - 0.1 * fracture_score, 0.0, 1.0)
    predicted_phase = _phase(predicted_field_strength, predicted_tension_norm, predicted_entropy, predicted_coherence)

    action_contribution_score = _clip(
        0.45 * _clip(_safe_float(behavioral_summary.get("behavior_strength"), _safe_float(behavioral.get("behavior_strength"), 0.0)), 0.0, 1.0)
        + 0.35 * _clip(_safe_float(behavioral_summary.get("expected_ci_gain"), 0.0), 0.0, 1.0)
        + 0.20 * _clip(1.0 - fracture_score, 0.0, 1.0),
        0.0,
        1.0,
    )
    feedback_confidence = _clip(
        0.5 * action_contribution_score
        + 0.3 * _clip(1.0 - abs(predicted_field_strength - field_strength), 0.0, 1.0)
        + 0.2 * _clip(1.0 - abs(predicted_coherence - coherence_index), 0.0, 1.0),
        0.0,
        1.0,
    )
    expected_ci_shift = round(
        _clip(
            0.5 * action_contribution_score
            + 0.3 * _clip(predicted_coherence - coherence_index + 0.5, 0.0, 1.0)
            + 0.2 * _clip(1.0 - predicted_field_strength, 0.0, 1.0),
            0.0,
            1.0,
        ),
        4,
    )

    output = {
        "timestamp": ts,
        "field_current": {
            "phase": field_phase,
            "strength": round(field_strength, 4),
            "tension_norm": round(tension_norm, 4),
            "coherence_index": round(coherence_index, 4),
            "entropy_score": round(entropy_score, 4),
        },
        "weights": {"wt": round(wt, 4), "wc": round(wc, 4), "wp": round(wp, 4)},
        "behavior_vector": {
            "signal": round(_safe_float(b.get("signal"), 0.0), 4),
            "constraint": round(_safe_float(b.get("constraint"), 0.0), 4),
            "delta": round(_safe_float(b.get("delta"), 0.0), 4),
        },
        "delta_field": delta_field,
        "field_next_prediction": {
            "phase": predicted_phase,
            "strength": round(predicted_field_strength, 4),
            "tension_norm": round(predicted_tension_norm, 4),
            "coherence_index": round(predicted_coherence, 4),
            "entropy_score": round(predicted_entropy, 4),
        },
        "feedback_metrics": {
            "action_contribution_score": round(action_contribution_score, 4),
            "feedback_confidence": round(feedback_confidence, 4),
            "expected_ci_shift": expected_ci_shift,
        },
    }

    actions = []
    if predicted_phase == "Tension":
        actions = [
            {"action": "increase_dampening", "strength": round(_clip(predicted_tension_norm / 5.0, 0.0, 1.0), 4)},
            {"action": "reduce_delta_actuation", "strength": round(_clip(abs(delta_field["delta"]), 0.0, 1.0), 4)},
        ]
    elif predicted_phase == "Disorder":
        actions = [
            {"action": "reconstruct_behavior_paths", "strength": round(_clip(predicted_entropy, 0.0, 1.0), 4)},
            {"action": "rebalance_behavior_axes", "strength": round(_clip(abs(delta_field["signal"] - delta_field["constraint"]), 0.0, 1.0), 4)},
        ]
    elif predicted_phase == "Align":
        actions = [
            {"action": "amplify_cohesive_behavior", "strength": round(_clip(predicted_coherence, 0.0, 1.0), 4)},
            {"action": "expand_behavior_frontier", "strength": round(_clip(_safe_float(behavioral_summary.get("expected_ci_gain"), 0.0), 0.0, 1.0), 4)},
        ]
    else:
        actions = [
            {"action": "preserve_core_behavior", "strength": round(_clip(1.0 - predicted_coherence, 0.0, 1.0), 4)},
            {"action": "throttle_behavior_spread", "strength": round(_clip(predicted_field_strength, 0.0, 1.0), 4)},
        ]

    actions_output = {
        "timestamp": ts,
        "predicted_phase": predicted_phase,
        "actions": actions,
        "top_action": actions[0]["action"] if actions else "",
    }
    summary = {
        "field_phase_current": field_phase,
        "field_phase_next": predicted_phase,
        "feedback_confidence": round(feedback_confidence, 4),
        "expected_ci_shift": expected_ci_shift,
        "top_action": actions_output["top_action"],
    }
    history_row = {
        "timestamp": ts,
        "field_phase_current": field_phase,
        "field_phase_next": predicted_phase,
        "feedback_confidence": round(feedback_confidence, 4),
        "expected_ci_shift": expected_ci_shift,
        "top_action": actions_output["top_action"],
    }
    return {"output": output, "actions": actions_output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Behavior->Evolution Feedback engine.")
    parser.add_argument("--civilization-structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--civilization-behavioral-dynamics-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--civilization-behavioral-dynamics-summary-json", default="no_stall/research/civilization_behavioral_dynamics_summary.json")
    parser.add_argument("--civilization-structural-coherence-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--civilization-structural-evolution-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_behavior_evolution_feedback.json")
    parser.add_argument("--output-actions-json", default="no_stall/research/civilization_behavior_evolution_feedback_actions.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_behavior_evolution_feedback_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_behavior_evolution_feedback_history.jsonl")
    args = parser.parse_args()

    rows = build_feedback(
        structural_field=_read_json(Path(args.civilization_structural_field_json)),
        behavioral=_read_json(Path(args.civilization_behavioral_dynamics_json)),
        behavioral_summary=_read_json(Path(args.civilization_behavioral_dynamics_summary_json)),
        structural_coherence=_read_json(Path(args.civilization_structural_coherence_json)),
        structural_evolution=_read_json(Path(args.civilization_structural_evolution_json)),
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

    print(f"civilization_behavior_evolution_feedback_json={p_out}")
    print(f"civilization_behavior_evolution_feedback_actions_json={p_actions}")
    print(f"civilization_behavior_evolution_feedback_summary_json={p_summary}")
    print(f"civilization_behavior_evolution_feedback_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
