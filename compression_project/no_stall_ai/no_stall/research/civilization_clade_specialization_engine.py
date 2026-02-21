"""Civilization Clade Specialization Engine (61st line)."""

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


def _clip(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def _normalize4(values: List[float]) -> Dict[str, float]:
    keys = ["exploration_drive", "resource_concentration", "defensive_coherence", "mutation_openness"]
    vals = [_clip(float(v), 0.0, 1.0) for v in values[:4]]
    while len(vals) < 4:
        vals.append(0.0)
    s = sum(vals)
    if s <= 0:
        vals = [0.25, 0.25, 0.25, 0.25]
    else:
        vals = [v / s for v in vals]
    return {k: round(v, 4) for k, v in zip(keys, vals)}


def build_specialization(
    clade_adaptation: Dict[str, Any],
    speciation: Dict[str, Any],
    environment_evolution: Dict[str, Any],
    mini_darwin_adaptive: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    clade_adaptation_index = _clip(_safe_float(clade_adaptation.get("clade_adaptation_index"), 0.0), 0.0, 1.0)
    clade_divergence_gain = _clip(_safe_float(clade_adaptation.get("clade_divergence_gain"), 0.0), 0.0, 1.0)

    adaptive_evolution_index = _clip(_safe_float(mini_darwin_adaptive.get("adaptive_evolution_index"), 0.0), 0.0, 1.0)
    mini_xp_multiplier = _clip(_safe_float(mini_darwin_adaptive.get("mini_xp_multiplier"), 0.0), 0.0, 1.0)
    mutation_pressure = _clip(_safe_float(mini_darwin_adaptive.get("darwin_selection_pressure"), 1.0) / 2.0, 0.0, 1.0)

    environment_evolution_index = _clip(_safe_float(environment_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)
    env_rows = environment_evolution.get("environment_rows", []) if isinstance(environment_evolution.get("environment_rows"), list) else []
    trait_intensity = _clip(
        sum(_clip(_safe_float(r.get("environment_attractor_strength"), 0.0), 0.0, 1.0) for r in env_rows) / max(1, len(env_rows)),
        0.0,
        1.0,
    )

    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    coherence_after = _clip(_safe_float(internal_adaptation.get("coherence_after"), 0.0), 0.0, 1.0)

    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)

    speciation_index = _clip(_safe_float(speciation.get("speciation_index"), 0.0), 0.0, 1.0)
    clades = clade_adaptation.get("clades", []) if isinstance(clade_adaptation.get("clades"), list) else []

    specialization_index = _clip(
        0.25 * clade_adaptation_index
        + 0.20 * clade_divergence_gain
        + 0.20 * adaptive_evolution_index
        + 0.15 * environment_evolution_index
        + 0.10 * (1.0 - constraint_pressure)
        + 0.10 * internal_adaptation_index,
        0.0,
        1.0,
    )

    phase = "specialization_seed"
    if specialization_index >= 0.25:
        phase = "early_specialization"
    if specialization_index >= 0.45:
        phase = "specialization_growth"
    if specialization_index >= 0.70:
        phase = "specialization_mature"

    clade_profiles: List[Dict[str, Any]] = []

    for i, c in enumerate(clades):
        if not isinstance(c, dict):
            continue
        pb = c.get("policy_bias", {}) if isinstance(c.get("policy_bias"), dict) else {}

        vec = _normalize4([
            0.4 * _clip(_safe_float(pb.get("explore_bias"), 0.0), 0.0, 1.0) + 0.2 * mutation_pressure,
            0.4 * _clip(_safe_float(pb.get("resource_bias"), 0.0), 0.0, 1.0) + 0.2 * trait_intensity,
            0.3 * coherence_after + 0.3 * (1.0 - constraint_pressure),
            0.5 * mini_xp_multiplier + 0.2 * _clip(_safe_float(pb.get("mutation_bias"), 0.0), 0.0, 1.0),
        ])

        dominant_axis = max(vec, key=vec.get)
        clade_profiles.append(
            {
                "clade_id": str(c.get("clade_id", f"clade_{i+1}")),
                "member_count": int(_safe_float(c.get("member_count"), 0)),
                "specialization_vector": vec,
                "dominant_axis": dominant_axis,
            }
        )

    # if clade list is empty, still emit a global profile
    if not clade_profiles:
        vec = _normalize4([
            0.35 * clade_divergence_gain + 0.2 * mutation_pressure,
            0.35 * trait_intensity + 0.2 * (1.0 - constraint_pressure),
            0.35 * coherence_after + 0.2 * internal_adaptation_index,
            0.35 * mini_xp_multiplier + 0.2 * adaptive_evolution_index,
        ])
        clade_profiles.append(
            {
                "clade_id": "clade_1",
                "member_count": 0,
                "specialization_vector": vec,
                "dominant_axis": max(vec, key=vec.get),
            }
        )

    # aggregate dominant axis
    axis_score = {
        "exploration_drive": 0.0,
        "resource_concentration": 0.0,
        "defensive_coherence": 0.0,
        "mutation_openness": 0.0,
    }
    for p in clade_profiles:
        v = p.get("specialization_vector", {})
        if isinstance(v, dict):
            for k in axis_score:
                axis_score[k] += _clip(_safe_float(v.get(k), 0.0), 0.0, 1.0)

    top_axis = max(axis_score, key=axis_score.get)

    if top_axis == "exploration_drive":
        top_action = "amplify_specialization_vector"
    elif top_axis == "resource_concentration":
        top_action = "increase_clade_role_strength"
    elif top_axis == "defensive_coherence":
        top_action = "fortify_unique_clade_identity"
    else:
        top_action = "intensify_trait_expression"

    if phase == "specialization_seed":
        actions = [
            {"action": "amplify_specialization_vector", "strength": round(_clip(0.2 + specialization_index, 0.0, 1.0), 4), "reason": "seed_phase"},
            {"action": "intensify_trait_expression", "strength": round(_clip(speciation_index + 0.1, 0.0, 1.0), 4), "reason": "pre_specialization"},
        ]
    elif phase == "early_specialization":
        actions = [
            {"action": top_action, "strength": round(_clip(0.3 + specialization_index, 0.0, 1.0), 4), "reason": "early_specialization"},
            {"action": "rebalance_specialization_pressure", "strength": round(_clip(constraint_pressure, 0.0, 1.0), 4), "reason": "pressure_control"},
        ]
    elif phase == "specialization_growth":
        actions = [
            {"action": "increase_clade_role_strength", "strength": round(_clip(clade_divergence_gain + 0.2, 0.0, 1.0), 4), "reason": "role_growth"},
            {"action": "fortify_unique_clade_identity", "strength": round(_clip(specialization_index, 0.0, 1.0), 4), "reason": "identity_reinforcement"},
        ]
    else:
        actions = [
            {"action": "fortify_unique_clade_identity", "strength": round(_clip(specialization_index, 0.0, 1.0), 4), "reason": "mature_stability"},
            {"action": "rebalance_specialization_pressure", "strength": round(_clip(1.0 - constraint_pressure, 0.0, 1.0), 4), "reason": "long_cycle_balance"},
        ]

    output = {
        "timestamp": ts,
        "specialization_phase": phase,
        "specialization_index": round(specialization_index, 4),
        "source": {
            "clade_adaptation_index": round(clade_adaptation_index, 4),
            "clade_divergence_gain": round(clade_divergence_gain, 4),
            "speciation_index": round(speciation_index, 4),
            "environment_evolution_index": round(environment_evolution_index, 4),
        },
        "specialization_axis_score": {k: round(v, 4) for k, v in axis_score.items()},
        "top_axis": top_axis,
        "top_action": top_action,
        "clade_profiles": clade_profiles,
        "actions": actions,
    }

    summary = {
        "specialization_phase": phase,
        "specialization_index": output["specialization_index"],
        "clade_count": len(clade_profiles),
        "top_axis": top_axis,
        "top_action": top_action,
    }

    history = {
        "timestamp": ts,
        "specialization_phase": phase,
        "specialization_index": output["specialization_index"],
        "clade_count": len(clade_profiles),
        "top_axis": top_axis,
        "top_action": top_action,
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Clade Specialization Engine.")
    parser.add_argument("--clade-adaptation-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--environment-speciation-json", default="no_stall/research/civilization_environment_speciation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--mini-darwin-adaptive-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_specialization_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_specialization_history.jsonl")
    args = parser.parse_args()

    rows = build_specialization(
        clade_adaptation=_read_json(Path(args.clade_adaptation_json)),
        speciation=_read_json(Path(args.environment_speciation_json)),
        environment_evolution=_read_json(Path(args.environment_evolution_json)),
        mini_darwin_adaptive=_read_json(Path(args.mini_darwin_adaptive_json)),
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
        external_constraints=_read_json(Path(args.external_constraints_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_clade_specialization_json={p_out}")
    print(f"civilization_clade_specialization_summary_json={p_summary}")
    print(f"civilization_clade_specialization_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
