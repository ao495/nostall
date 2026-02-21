"""Civilization Co-Evolution Engine (64th line)."""

from __future__ import annotations

import argparse
import json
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


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _phase(coupling: float) -> str:
    if coupling < 0.35:
        return "weak_coupling"
    if coupling < 0.55:
        return "moderate_coupling"
    if coupling < 0.75:
        return "strong_coupling"
    return "coevolution_lockin"


def build_output(
    clade_interaction_evolution: Dict[str, Any],
    clade_specialization: Dict[str, Any],
    clade_adaptation: Dict[str, Any],
    mini_darwin_adaptive_evolution: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    environment_evolution: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    evolutionary_pressure_index = _clip(
        _safe_float(clade_interaction_evolution.get("evolutionary_pressure_index"), 0.0), 0.0, 1.0
    )
    adaptive_evolution_boost = _clip(
        _safe_float(clade_interaction_evolution.get("adaptive_evolution_boost"), 0.0), 0.0, 1.0
    )
    internal_adaptation_shift = _clip(
        _safe_float(clade_interaction_evolution.get("internal_adaptation_shift"), 0.0), 0.0, 1.0
    )
    environment_evolution_shift = _clip(
        _safe_float(clade_interaction_evolution.get("environment_evolution_shift"), 0.0), 0.0, 1.0
    )
    source = clade_interaction_evolution.get("source", {})
    if not isinstance(source, dict):
        source = {}

    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    clade_adaptation_index = _clip(_safe_float(clade_adaptation.get("clade_adaptation_index"), 0.0), 0.0, 1.0)
    adaptive_evolution_index = _clip(
        _safe_float(mini_darwin_adaptive_evolution.get("adaptive_evolution_index"), 0.0), 0.0, 1.0
    )
    env_evo_index = _clip(_safe_float(environment_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)

    lineage_distance = _clip(_safe_float(source.get("clade_divergence_gain"), 0.0), 0.0, 1.0)
    trait_split_strength = _clip(
        _safe_float(environment_evolution.get("environment_speciation_score"), 0.0), 0.0, 1.0
    )
    hybridization_potential = _clip(_safe_float(source.get("hybridization_potential"), 0.0), 0.0, 1.0)

    resource_bias = _clip(
        _safe_float(clade_adaptation.get("clades", [{}])[0].get("policy_bias", {}).get("resource_bias"), 0.0), 0.0, 1.0
    )
    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)
    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)

    co_evolution_coupling = _clip(
        0.25 * evolutionary_pressure_index
        + 0.20 * adaptive_evolution_boost
        + 0.15 * internal_adaptation_shift
        + 0.15 * environment_evolution_shift
        + 0.15 * specialization_index
        + 0.10 * clade_adaptation_index
    )

    evolution_drift = _clip(
        0.40 * lineage_distance
        + 0.30 * trait_split_strength
        + 0.30 * hybridization_potential
    )

    civilization_pressure = _clip(0.6 * evolutionary_pressure_index + 0.4 * specialization_index)
    mini_pressure = _clip(0.5 * adaptive_evolution_index + 0.5 * resource_bias)
    dual_pressure_vector = _clip((civilization_pressure + mini_pressure) / 2.0)

    phase = _phase(co_evolution_coupling)
    action_map = {
        "weak_coupling": "stabilize_coevolution_field",
        "moderate_coupling": "couple_specialization_paths",
        "strong_coupling": "amplify_mutual_adaptation",
        "coevolution_lockin": "redistribute_evolution_pressure",
    }

    if phase == "strong_coupling" and evolution_drift >= 0.35:
        top_action = "diversify_mini_clades"
    else:
        top_action = action_map[phase]

    output = {
        "timestamp": ts,
        "co_evolution_phase": phase,
        "co_evolution_coupling": round(co_evolution_coupling, 4),
        "evolution_drift": round(evolution_drift, 4),
        "dual_pressure_vector": {
            "civilization_pressure": round(civilization_pressure, 4),
            "mini_pressure": round(mini_pressure, 4),
            "combined": round(dual_pressure_vector, 4),
        },
        "pressure_channels": {
            "evolutionary_pressure_index": round(evolutionary_pressure_index, 4),
            "adaptive_evolution_boost": round(adaptive_evolution_boost, 4),
            "internal_adaptation_shift": round(internal_adaptation_shift, 4),
            "environment_evolution_shift": round(environment_evolution_shift, 4),
            "specialization_index": round(specialization_index, 4),
            "clade_adaptation_index": round(clade_adaptation_index, 4),
        },
        "constraints": {
            "constraint_pressure": round(constraint_pressure, 4),
            "internal_adaptation_index": round(internal_adaptation_index, 4),
        },
        "actions": [
            {"action": top_action, "strength": round(co_evolution_coupling, 4), "reason": phase},
            {
                "action": "contain_constraint_pressure" if constraint_pressure > 0.6 else "preserve_constraint_band",
                "strength": round(constraint_pressure, 4),
                "reason": "constraint_guard",
            },
        ],
        "top_action": top_action,
    }

    summary = {
        "co_evolution_phase": output["co_evolution_phase"],
        "co_evolution_coupling": output["co_evolution_coupling"],
        "evolution_drift": output["evolution_drift"],
        "dual_pressure_vector": output["dual_pressure_vector"]["combined"],
        "civilization_pressure": output["dual_pressure_vector"]["civilization_pressure"],
        "mini_pressure": output["dual_pressure_vector"]["mini_pressure"],
        "top_action": output["top_action"],
    }

    history = {"timestamp": ts, **summary}
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Co-Evolution Engine.")
    parser.add_argument("--clade-interaction-evolution-json", default="no_stall/research/civilization_clade_interaction_evolution.json")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--clade-adaptation-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--mini-darwin-adaptive-evolution-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_co_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_co_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_co_evolution_history.jsonl")
    args = parser.parse_args()

    rows = build_output(
        clade_interaction_evolution=_read_json(Path(args.clade_interaction_evolution_json)),
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
        clade_adaptation=_read_json(Path(args.clade_adaptation_json)),
        mini_darwin_adaptive_evolution=_read_json(Path(args.mini_darwin_adaptive_evolution_json)),
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
        environment_evolution=_read_json(Path(args.environment_evolution_json)),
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

    print(f"civilization_co_evolution_json={p_out}")
    print(f"civilization_co_evolution_summary_json={p_summary}")
    print(f"civilization_co_evolution_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()

