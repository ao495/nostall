"""Civilization Internal Adaptation Engine (54th line)."""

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


def _tensor_norm(t: Dict[str, Any]) -> float:
    vals = []
    for key in ("xx", "xy", "xz", "yx", "yy", "yz", "zx", "zy", "zz"):
        vals.append(_safe_float(t.get(key), 0.0))
    if not vals:
        return 0.0
    return math.sqrt(sum(v * v for v in vals) / len(vals))


def _phase(cp: float, iac: float, constraint_phase: str) -> str:
    if cp > 0.72 and iac < 0.42:
        return "recover"
    if cp > 0.62:
        return "restructure"
    if iac >= 0.55:
        return "recompose"
    if constraint_phase == "balanced":
        return "adapt"
    return "adapt"


def build_internal_adaptation(
    external_constraints: Dict[str, Any],
    structural_field: Dict[str, Any],
    structural_coherence: Dict[str, Any],
    behavioral_dynamics: Dict[str, Any],
    diversity_coherence: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    cp = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)
    cr = _clip(_safe_float(external_constraints.get("constraint_resilience"), 0.0), 0.0, 1.0)
    aci = _clip(_safe_float(external_constraints.get("adaptive_constraint_index"), 0.0), 0.0, 1.0)
    constraint_phase = str(external_constraints.get("constraint_phase", "balanced"))

    coherence_before = _clip(_safe_float(structural_coherence.get("coherence_index"), 0.5), 0.0, 1.0)
    entropy = _clip(_safe_float(structural_coherence.get("entropy_score"), 0.0), 0.0, 1.0)
    field_strength = _clip(_safe_float(structural_field.get("field_strength"), 0.0), 0.0, 1.0)
    tension_before = _clip(
        _safe_float(structural_field.get("tension_tensor_norm"), _tensor_norm(structural_field.get("tension_tensor", {}))),
        0.0,
        1.0,
    )
    bvec = behavioral_dynamics.get("behavior_vector", {}) if isinstance(behavioral_dynamics.get("behavior_vector"), dict) else {}
    b_strength = _clip(_safe_float(behavioral_dynamics.get("behavior_strength"), 0.0), 0.0, 1.0)

    divergence = _clip(_safe_float(diversity_coherence.get("divergence_score"), 0.0), 0.0, 1.0)
    interaction = _clip(_safe_float(diversity_coherence.get("interaction_strength"), 0.0), 0.0, 1.0)

    internal_adaptation_index = _clip(
        0.30 * cr + 0.25 * aci + 0.20 * coherence_before + 0.15 * (1.0 - cp) + 0.10 * b_strength,
        0.0,
        1.0,
    )

    phase = _phase(cp, internal_adaptation_index, constraint_phase)

    # Internal reconfiguration deltas.
    coherence_shift = _clip(0.25 * cr + 0.15 * aci - 0.22 * cp - 0.08 * entropy, -1.0, 1.0)
    tension_shift = _clip(-0.30 * cp + 0.22 * cr - 0.10 * interaction, -1.0, 1.0)
    density_shift = _clip(0.18 * aci - 0.12 * cp + 0.10 * divergence, -1.0, 1.0)
    potential_shift = _clip(0.20 * b_strength + 0.16 * cr - 0.12 * cp, -1.0, 1.0)

    coherence_after = _clip(coherence_before + coherence_shift * 0.20, 0.0, 1.0)
    tension_after = _clip(tension_before + tension_shift * 0.20, 0.0, 1.0)
    field_after = _clip(field_strength + (0.15 * abs(tension_shift) - 0.12 * coherence_shift), 0.0, 1.0)

    signal = _safe_float(bvec.get("signal"), 0.0)
    constraint = _safe_float(bvec.get("constraint"), 0.0)
    delta = _safe_float(bvec.get("delta"), 0.0)
    behavior_after = {
        "signal": round(_clip(signal + 0.10 * potential_shift - 0.06 * cp, -1.0, 1.0), 4),
        "constraint": round(_clip(constraint + 0.12 * cr - 0.08 * cp, -1.0, 1.0), 4),
        "delta": round(_clip(delta + 0.09 * density_shift - 0.05 * cp, -1.0, 1.0), 4),
    }

    absorption = {
        "resource_absorption": round(_clip(0.65 * aci + 0.20 * cr - 0.15 * cp, 0.0, 1.0), 4),
        "communication_absorption": round(_clip(0.60 * cr + 0.20 * coherence_before - 0.15 * cp, 0.0, 1.0), 4),
        "noise_absorption": round(_clip(0.55 * aci + 0.10 * b_strength - 0.20 * entropy, 0.0, 1.0), 4),
    }

    actions: List[Dict[str, Any]] = []
    if phase == "recover":
        actions = [
            {"action": "reduce_internal_load", "strength": round(cp, 4), "reason": "high_constraint_pressure"},
            {"action": "stabilize_tension_core", "strength": round(abs(tension_shift), 4), "reason": "protect_core"},
        ]
    elif phase == "restructure":
        actions = [
            {"action": "rebalance_internal_axes", "strength": round(abs(coherence_shift), 4), "reason": "coherence_rebuild"},
            {"action": "recompose_density_map", "strength": round(abs(density_shift), 4), "reason": "field_reconfiguration"},
        ]
    elif phase == "recompose":
        actions = [
            {"action": "amplify_adaptive_pathways", "strength": round(internal_adaptation_index, 4), "reason": "high_adaptation"},
            {"action": "expand_potential_channels", "strength": round(abs(potential_shift), 4), "reason": "growth_window"},
        ]
    else:
        actions = [{"action": "maintain_internal_adaptation", "strength": round(internal_adaptation_index, 4), "reason": "steady_state"}]

    output = {
        "timestamp": ts,
        "internal_adaptation_phase": phase,
        "internal_adaptation_index": round(internal_adaptation_index, 4),
        "constraint_absorption_curve": absorption,
        "internal_stability_map": {
            "coherence_before": round(coherence_before, 4),
            "coherence_after": round(coherence_after, 4),
            "tension_before": round(tension_before, 4),
            "tension_after": round(tension_after, 4),
            "field_strength_before": round(field_strength, 4),
            "field_strength_after": round(field_after, 4),
        },
        "internal_shift_vector": {
            "coherence_shift": round(coherence_shift, 4),
            "tension_shift": round(tension_shift, 4),
            "density_shift": round(density_shift, 4),
            "potential_shift": round(potential_shift, 4),
        },
        "behavior_vector_before": {
            "signal": round(signal, 4),
            "constraint": round(constraint, 4),
            "delta": round(delta, 4),
        },
        "behavior_vector_after": behavior_after,
        "actions": actions,
    }
    summary = {
        "internal_adaptation_phase": phase,
        "internal_adaptation_index": output["internal_adaptation_index"],
        "coherence_after": output["internal_stability_map"]["coherence_after"],
        "tension_after": output["internal_stability_map"]["tension_after"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "internal_adaptation_phase": phase,
        "internal_adaptation_index": output["internal_adaptation_index"],
        "coherence_after": output["internal_stability_map"]["coherence_after"],
        "tension_after": output["internal_stability_map"]["tension_after"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Internal Adaptation Engine.")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--structural-coherence-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--behavioral-dynamics-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--diversity-coherence-json", default="no_stall/research/civilization_diversity_coherence.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_internal_adaptation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_internal_adaptation_history.jsonl")
    args = parser.parse_args()

    rows = build_internal_adaptation(
        external_constraints=_read_json(Path(args.external_constraints_json)),
        structural_field=_read_json(Path(args.structural_field_json)),
        structural_coherence=_read_json(Path(args.structural_coherence_json)),
        behavioral_dynamics=_read_json(Path(args.behavioral_dynamics_json)),
        diversity_coherence=_read_json(Path(args.diversity_coherence_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)

    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_internal_adaptation_json={p_out}")
    print(f"civilization_internal_adaptation_summary_json={p_summary}")
    print(f"civilization_internal_adaptation_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
