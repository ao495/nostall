"""Civilization Clade Interaction -> Evolution Integration Engine (63rd line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


AXES = [
    "exploration_drive",
    "resource_concentration",
    "defensive_coherence",
    "mutation_openness",
]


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


def _normalize_vector(values: Dict[str, float]) -> Dict[str, float]:
    clamped = {k: _clip(_safe_float(v), 0.0, 1.0) for k, v in values.items()}
    total = sum(clamped.values())
    if total <= 0:
        return {k: round(1.0 / len(clamped), 4) for k in clamped}
    return {k: round(v / total, 4) for k, v in clamped.items()}


def _phase_and_action(index_value: float) -> tuple[str, str]:
    if index_value < 0.25:
        return "low_dynamic", "stabilize_clade_relations"
    if index_value < 0.45:
        return "moderate_dynamic", "adjust_evolution_pressure"
    if index_value < 0.70:
        return "high_dynamic", "increase_adaptive_diversity"
    return "critical_dynamic", "redistribute_coevolution_intensity"


def build_output(
    clade_interaction: Dict[str, Any],
    clade_specialization: Dict[str, Any],
    clade_adaptation: Dict[str, Any],
    mini_darwin_adaptive: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    environment_evolution: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    timestamp = datetime.now(timezone.utc).isoformat()

    competition_pressure = _clip(_safe_float(clade_interaction.get("competition_pressure"), 0.0), 0.0, 1.0)
    cooperation_gain = _clip(_safe_float(clade_interaction.get("cooperation_gain"), 0.0), 0.0, 1.0)
    interference_index = _clip(_safe_float(clade_interaction.get("interference_index"), 0.0), 0.0, 1.0)
    hybridization_potential = _clip(_safe_float(clade_interaction.get("hybridization_potential"), 0.0), 0.0, 1.0)
    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    adaptive_evolution_index = _clip(_safe_float(mini_darwin_adaptive.get("adaptive_evolution_index"), 0.0), 0.0, 1.0)
    environment_evolution_index = _clip(_safe_float(environment_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)
    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)

    environment_resilience = _clip(_safe_float(environment_evolution.get("multiworld_resilience"), 0.5), 0.0, 1.0)
    clade_divergence_gain = _clip(_safe_float(clade_adaptation.get("clade_divergence_gain"), 0.0), 0.0, 1.0)

    evolutionary_pressure_index = _clip(
        0.30 * competition_pressure
        + 0.20 * cooperation_gain
        + 0.20 * hybridization_potential
        + 0.15 * interference_index
        + 0.15 * specialization_index
    )

    adaptive_evolution_boost = _clip(
        0.5 * competition_pressure
        + 0.3 * interference_index
        + 0.2 * hybridization_potential
    )

    internal_adaptation_shift = _clip(
        0.6 * cooperation_gain
        + 0.4 * (1.0 - competition_pressure)
    )

    environment_evolution_shift = _clip(
        0.4 * hybridization_potential
        + 0.3 * specialization_index
        + 0.3 * environment_evolution_index
    )

    clade_profiles = clade_specialization.get("clade_profiles", [])
    if not isinstance(clade_profiles, list):
        clade_profiles = []

    role_rebalance_rows: List[Dict[str, Any]] = []
    aggregate_raw = {k: 0.0 for k in AXES}
    for idx, profile in enumerate(clade_profiles):
        clade_id = str(profile.get("clade_id", f"clade_{idx + 1}"))
        vec = profile.get("specialization_vector", {}) if isinstance(profile.get("specialization_vector"), dict) else {}
        shifted = {}
        for axis in AXES:
            base_val = _clip(_safe_float(vec.get(axis), 0.0), 0.0, 1.0)
            shifted_val = _clip(
                base_val
                + 0.2 * cooperation_gain
                - 0.2 * competition_pressure
                + 0.1 * hybridization_potential
                - 0.1 * interference_index,
                0.0,
                1.0,
            )
            shifted[axis] = shifted_val
            aggregate_raw[axis] += shifted_val
        role_rebalance_rows.append(
            {
                "clade_id": clade_id,
                "before_vector": {k: round(_clip(_safe_float(vec.get(k), 0.0), 0.0, 1.0), 4) for k in AXES},
                "after_vector": _normalize_vector(shifted),
            }
        )

    if not role_rebalance_rows:
        synthetic = {
            axis: _clip(
                0.25
                + 0.2 * cooperation_gain
                - 0.2 * competition_pressure
                + 0.1 * hybridization_potential
                - 0.1 * interference_index,
                0.0,
                1.0,
            )
            for axis in AXES
        }
        role_rebalance_rows = [
            {
                "clade_id": "clade_1",
                "before_vector": {axis: 0.25 for axis in AXES},
                "after_vector": _normalize_vector(synthetic),
            }
        ]
        aggregate_raw = synthetic.copy()

    aggregate_vector = _normalize_vector(aggregate_raw)
    dominant_axis = max(AXES, key=lambda k: aggregate_vector.get(k, 0.0))

    phase, top_action = _phase_and_action(evolutionary_pressure_index)

    actions = [
        {
            "action": top_action,
            "strength": round(evolutionary_pressure_index, 4),
            "reason": phase,
        },
        {
            "action": "boost_mini_darwin_adaptation" if adaptive_evolution_boost >= 0.45 else "preserve_adaptive_balance",
            "strength": round(adaptive_evolution_boost, 4),
            "reason": "adaptive_evolution_boost",
        },
        {
            "action": "shift_environment_traits" if environment_evolution_shift >= 0.45 else "stabilize_environment_shift",
            "strength": round(environment_evolution_shift, 4),
            "reason": "environment_evolution_shift",
        },
    ]

    output = {
        "timestamp": timestamp,
        "interaction_evolution_phase": phase,
        "evolutionary_pressure_index": round(evolutionary_pressure_index, 4),
        "adaptive_evolution_boost": round(adaptive_evolution_boost, 4),
        "internal_adaptation_shift": round(internal_adaptation_shift, 4),
        "environment_evolution_shift": round(environment_evolution_shift, 4),
        "clade_role_rebalance_vector": {
            "rows": role_rebalance_rows,
            "aggregate_vector": aggregate_vector,
            "dominant_axis": dominant_axis,
        },
        "source": {
            "competition_pressure": round(competition_pressure, 4),
            "cooperation_gain": round(cooperation_gain, 4),
            "interference_index": round(interference_index, 4),
            "hybridization_potential": round(hybridization_potential, 4),
            "specialization_index": round(specialization_index, 4),
            "adaptive_evolution_index": round(adaptive_evolution_index, 4),
            "environment_evolution_index": round(environment_evolution_index, 4),
            "internal_adaptation_index": round(internal_adaptation_index, 4),
            "constraint_pressure": round(constraint_pressure, 4),
            "environment_resilience": round(environment_resilience, 4),
            "clade_divergence_gain": round(clade_divergence_gain, 4),
        },
        "actions": actions,
        "top_action": top_action,
    }

    summary = {
        "interaction_evolution_phase": output["interaction_evolution_phase"],
        "evolutionary_pressure_index": output["evolutionary_pressure_index"],
        "adaptive_evolution_boost": output["adaptive_evolution_boost"],
        "internal_adaptation_shift": output["internal_adaptation_shift"],
        "environment_evolution_shift": output["environment_evolution_shift"],
        "dominant_axis": dominant_axis,
        "top_action": top_action,
    }

    history = {
        "timestamp": timestamp,
        **summary,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Clade Interaction -> Evolution Engine.")
    parser.add_argument("--clade-interaction-json", default="no_stall/research/civilization_clade_interaction.json")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--clade-adaptation-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--mini-darwin-adaptive-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_clade_interaction_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_interaction_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_interaction_evolution_history.jsonl")
    args = parser.parse_args()

    rows = build_output(
        clade_interaction=_read_json(Path(args.clade_interaction_json)),
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
        clade_adaptation=_read_json(Path(args.clade_adaptation_json)),
        mini_darwin_adaptive=_read_json(Path(args.mini_darwin_adaptive_json)),
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
        environment_evolution=_read_json(Path(args.environment_evolution_json)),
        external_constraints=_read_json(Path(args.external_constraints_json)),
    )

    out_path = Path(args.output_json)
    summary_path = Path(args.summary_json)
    history_path = Path(args.history_jsonl)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary_path.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_clade_interaction_evolution_json={out_path}")
    print(f"civilization_clade_interaction_evolution_summary_json={summary_path}")
    print(f"civilization_clade_interaction_evolution_history_jsonl={history_path}")


if __name__ == "__main__":
    main()

