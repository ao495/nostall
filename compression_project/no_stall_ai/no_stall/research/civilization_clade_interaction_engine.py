"""Civilization Clade Interaction Engine (62nd line)."""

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


def _mean(vals: List[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return _clip((dot / (na * nb) + 1.0) / 2.0, 0.0, 1.0)


def build_interaction(
    clade_specialization: Dict[str, Any],
    clade_adaptation: Dict[str, Any],
    env_speciation: Dict[str, Any],
    env_evolution: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    axis_score = clade_specialization.get("specialization_axis_score", {}) if isinstance(clade_specialization.get("specialization_axis_score"), dict) else {}
    clade_profiles = clade_specialization.get("clade_profiles", []) if isinstance(clade_specialization.get("clade_profiles"), list) else []

    clade_divergence_gain = _clip(_safe_float(clade_adaptation.get("clade_divergence_gain"), 0.0), 0.0, 1.0)
    environment_evolution_index = _clip(_safe_float(env_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)
    environment_resilience = _clip(_safe_float(env_evolution.get("multiworld_resilience"), 0.5), 0.0, 1.0)
    lineage_distance = _clip(_safe_float(env_speciation.get("lineage_distance"), 0.0), 0.0, 1.0)
    trait_split_strength = _clip(_safe_float(env_speciation.get("trait_split_strength"), 0.0), 0.0, 1.0)
    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)

    competition_pressure = _clip(
        0.35 * specialization_index
        + 0.25 * clade_divergence_gain
        + 0.20 * environment_evolution_index
        + 0.20 * constraint_pressure,
        0.0,
        1.0,
    )

    cooperation_gain = _clip(
        0.4 * (1.0 - lineage_distance)
        + 0.3 * (1.0 - trait_split_strength)
        + 0.2 * internal_adaptation_index
        + 0.1 * environment_resilience,
        0.0,
        1.0,
    )

    interference_index = _clip(
        0.5 * competition_pressure * (1.0 - cooperation_gain)
        + 0.3 * specialization_index
        + 0.2 * trait_split_strength,
        0.0,
        1.0,
    )

    divergence_score = clade_divergence_gain
    hybridization_potential = _clip(
        0.4 * cooperation_gain
        + 0.3 * (1.0 - divergence_score)
        + 0.3 * environment_evolution_index,
        0.0,
        1.0,
    )

    # clade influence balance (normalized axis dominance)
    axis_keys = ["exploration_drive", "resource_concentration", "defensive_coherence", "mutation_openness"]
    axis_vals = [_clip(_safe_float(axis_score.get(k), 0.0), 0.0, 1.0) for k in axis_keys]
    s = sum(axis_vals)
    if s <= 0:
        axis_norm = [0.25, 0.25, 0.25, 0.25]
    else:
        axis_norm = [v / s for v in axis_vals]
    influence_balance = {k: round(v, 4) for k, v in zip(axis_keys, axis_norm)}
    dominant_axis = axis_keys[max(range(4), key=lambda i: axis_norm[i])]
    influence_imbalance = _clip(max(axis_norm) - min(axis_norm), 0.0, 1.0)

    # pairwise clade interaction matrix
    names = [str(c.get("clade_id", f"clade_{i+1}")) for i, c in enumerate(clade_profiles)]
    vectors: List[List[float]] = []
    for c in clade_profiles:
        sv = c.get("specialization_vector", {}) if isinstance(c.get("specialization_vector"), dict) else {}
        vectors.append([
            _clip(_safe_float(sv.get("exploration_drive"), 0.0), 0.0, 1.0),
            _clip(_safe_float(sv.get("resource_concentration"), 0.0), 0.0, 1.0),
            _clip(_safe_float(sv.get("defensive_coherence"), 0.0), 0.0, 1.0),
            _clip(_safe_float(sv.get("mutation_openness"), 0.0), 0.0, 1.0),
        ])

    if not names:
        names = ["clade_1"]
        vectors = [[axis_norm[0], axis_norm[1], axis_norm[2], axis_norm[3]]]

    matrix: List[List[float]] = []
    for i in range(len(names)):
        row = []
        for j in range(len(names)):
            row.append(round(_cosine(vectors[i], vectors[j]), 4))
        matrix.append(row)

    if competition_pressure < 0.25 and cooperation_gain > 0.5:
        phase = "coexistence"
    elif 0.25 <= competition_pressure < 0.5:
        phase = "light_competition"
    elif competition_pressure >= 0.5 and hybridization_potential < 0.3:
        phase = "strong_competition"
    elif hybridization_potential >= 0.5:
        phase = "hybridization"
    else:
        phase = "mixed_interaction"

    action_map = {
        "coexistence": "reinforce_cooperation",
        "light_competition": "rebalance_clade_roles",
        "strong_competition": "mitigate_competition_pressure",
        "hybridization": "merge_or_hybridize_clades",
        "mixed_interaction": "optimize_interaction_balance",
    }
    top_action = action_map.get(phase, "optimize_interaction_balance")

    actions = [
        {
            "action": top_action,
            "strength": round(_clip(max(competition_pressure, cooperation_gain, hybridization_potential), 0.0, 1.0), 4),
            "reason": phase,
        },
        {
            "action": "stabilize_interference" if interference_index >= 0.35 else "preserve_clade_coherence",
            "strength": round(interference_index, 4),
            "reason": "interference_control",
        },
    ]

    output = {
        "timestamp": ts,
        "interaction_phase": phase,
        "competition_pressure": round(competition_pressure, 4),
        "cooperation_gain": round(cooperation_gain, 4),
        "interference_index": round(interference_index, 4),
        "hybridization_potential": round(hybridization_potential, 4),
        "clade_influence_balance": {
            "axis_distribution": influence_balance,
            "dominant_axis": dominant_axis,
            "imbalance": round(influence_imbalance, 4),
        },
        "clade_interaction_matrix": {
            "labels": names,
            "matrix": matrix,
        },
        "actions": actions,
        "top_action": top_action,
    }

    summary = {
        "interaction_phase": output["interaction_phase"],
        "competition_pressure": output["competition_pressure"],
        "cooperation_gain": output["cooperation_gain"],
        "interference_index": output["interference_index"],
        "hybridization_potential": output["hybridization_potential"],
        "clade_influence_balance": output["clade_influence_balance"]["imbalance"],
        "top_action": top_action,
    }

    history = {
        "timestamp": ts,
        "interaction_phase": output["interaction_phase"],
        "competition_pressure": output["competition_pressure"],
        "cooperation_gain": output["cooperation_gain"],
        "interference_index": output["interference_index"],
        "hybridization_potential": output["hybridization_potential"],
        "clade_influence_balance": output["clade_influence_balance"]["imbalance"],
        "top_action": top_action,
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Clade Interaction Engine.")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--clade-adaptation-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--environment-speciation-json", default="no_stall/research/civilization_environment_speciation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_clade_interaction.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_interaction_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_interaction_history.jsonl")
    args = parser.parse_args()

    rows = build_interaction(
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
        clade_adaptation=_read_json(Path(args.clade_adaptation_json)),
        env_speciation=_read_json(Path(args.environment_speciation_json)),
        env_evolution=_read_json(Path(args.environment_evolution_json)),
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

    print(f"civilization_clade_interaction_json={p_out}")
    print(f"civilization_clade_interaction_summary_json={p_summary}")
    print(f"civilization_clade_interaction_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
