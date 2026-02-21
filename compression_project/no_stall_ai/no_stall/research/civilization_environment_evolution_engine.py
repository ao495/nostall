"""Civilization Environment Evolution Engine (58th line)."""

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


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _evolutionize_constraints(profile: Dict[str, Any], amp: float, idx: int) -> Dict[str, float]:
    keys = ["physical", "resource", "communication", "cognitive", "social", "noise"]
    shifts = {
        "physical": 0.02,
        "resource": 0.04,
        "communication": 0.03,
        "cognitive": 0.02,
        "social": 0.015,
        "noise": 0.05,
    }
    # deterministic environment-specific phase offsets
    polarity = 1.0 if idx % 2 == 0 else -1.0
    out: Dict[str, float] = {}
    for k in keys:
        base = _clip(_safe_float(profile.get(k), 0.4), 0.0, 1.0)
        extra = shifts[k] * amp * polarity
        # noise and communication get stronger modulation
        if k in ("noise", "communication"):
            extra *= 1.35
        out[k] = round(_clip(base + extra, 0.0, 1.0), 4)
    return out


def build_environment_evolution(
    multi_env: Dict[str, Any],
    env_branching: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    mini_darwin_adaptive: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    env_rows = multi_env.get("environment_rows", []) if isinstance(multi_env.get("environment_rows"), list) else []
    if not env_rows:
        env_rows = env_branching.get("environment_branch_rows", []) if isinstance(env_branching.get("environment_branch_rows"), list) else []

    env_count = len(env_rows)
    base_diff = _clip(_safe_float(multi_env.get("environment_differentiation_index"), 0.0), 0.0, 1.0)
    multi_stability = _clip(_safe_float(multi_env.get("multi_environment_stability"), 0.5), 0.0, 1.0)

    branch_index = _clip(_safe_float(env_branching.get("environment_branching_index"), 0.0), 0.0, 1.0)
    traj_divergence = _clip(_safe_float(env_branching.get("trajectory_divergence"), 0.0), 0.0, 1.0)
    branch_stability = _clip(_safe_float(env_branching.get("branch_stability"), multi_stability), 0.0, 1.0)

    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.5), 0.0, 1.0)
    constraint_resilience = _clip(_safe_float(external_constraints.get("constraint_resilience"), 0.5), 0.0, 1.0)

    iai = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.5), 0.0, 1.0)
    aei = _clip(_safe_float(mini_darwin_adaptive.get("adaptive_evolution_index"), 0.5), 0.0, 1.0)
    eco_sync = _clip(_safe_float(mini_darwin_adaptive.get("ecosystem_sync_score"), 0.5), 0.0, 1.0)
    selection_pressure = _clip(_safe_float(mini_darwin_adaptive.get("darwin_selection_pressure"), 1.0), 0.0, 2.0)

    delta_amplification = _clip(0.18 + max(0.0, 0.08 - base_diff) * 2.2 + branch_index * 1.1, 0.08, 0.72)

    evolved_envs: List[Dict[str, Any]] = []
    speciation_scores: List[float] = []
    extinction_risks: List[float] = []
    vector_magnitudes: List[float] = []

    for i, row in enumerate(env_rows):
        name = str(row.get("environment", row.get("name", f"env_{i+1}")))
        profile = row.get("constraint_profile", {}) if isinstance(row.get("constraint_profile"), dict) else {}
        evolved_traits = _evolutionize_constraints(profile, delta_amplification, i)

        pressure = _clip(_safe_float(row.get("constraint_pressure"), _mean(list(evolved_traits.values()))), 0.0, 1.0)
        fitness = _clip(_safe_float(row.get("avg_civilization_fitness", row.get("avg_fitness", 0.5))), 0.0, 1.0)
        spread = _clip(_safe_float(row.get("fitness_spread"), 0.0), 0.0, 1.0)

        vec_signal = _clip(0.40 * aei + 0.25 * eco_sync + 0.20 * fitness - 0.25 * pressure, -1.0, 1.0)
        vec_constraint = _clip(0.45 * constraint_pressure - 0.20 * constraint_resilience + 0.20 * spread + 0.15 * delta_amplification, -1.0, 1.0)
        vec_delta = _clip(0.35 * traj_divergence + 0.25 * branch_index + 0.20 * (selection_pressure / 2.0) + 0.20 * (1.0 - multi_stability), -1.0, 1.0)
        vec_mag = _clip((abs(vec_signal) + abs(vec_constraint) + abs(vec_delta)) / 3.0, 0.0, 1.0)

        speciation = _clip(0.40 * vec_mag + 0.30 * spread + 0.20 * delta_amplification + 0.10 * (1.0 - pressure), 0.0, 1.0)
        extinction = _clip(0.40 * pressure + 0.25 * (1.0 - fitness) + 0.20 * (1.0 - constraint_resilience) + 0.15 * (1.0 - iai), 0.0, 1.0)

        evolved_envs.append(
            {
                "environment": name,
                "evolved_traits": evolved_traits,
                "constraint_pressure": round(pressure, 4),
                "avg_civilization_fitness": round(fitness, 4),
                "evolution_vector": {
                    "signal": round(vec_signal, 4),
                    "constraint": round(vec_constraint, 4),
                    "delta": round(vec_delta, 4),
                },
                "environment_attractor_strength": round(
                    _clip(0.40 * eco_sync + 0.30 * branch_stability + 0.30 * (1.0 - pressure), 0.0, 1.0), 4
                ),
                "speciation_score": round(speciation, 4),
                "extinction_risk": round(extinction, 4),
            }
        )

        speciation_scores.append(speciation)
        extinction_risks.append(extinction)
        vector_magnitudes.append(vec_mag)

    speciation_score = _clip(_mean(speciation_scores), 0.0, 1.0)
    extinction_risk = _clip(_mean(extinction_risks), 0.0, 1.0)
    evolution_energy = _clip(_mean(vector_magnitudes), 0.0, 1.0)

    environment_evolution_index = _clip(
        0.22 * delta_amplification
        + 0.18 * traj_divergence
        + 0.15 * branch_index
        + 0.15 * aei
        + 0.10 * iai
        + 0.10 * eco_sync
        + 0.10 * (1.0 - extinction_risk),
        0.0,
        1.0,
    )
    multiworld_resilience = _clip(
        0.35 * branch_stability + 0.25 * constraint_resilience + 0.20 * iai + 0.20 * (1.0 - extinction_risk),
        0.0,
        1.0,
    )

    phase = "co_evolution_stabilize"
    if delta_amplification >= 0.30 and speciation_score < 0.40:
        phase = "delta_amplification"
    elif speciation_score >= 0.40 and extinction_risk < 0.45:
        phase = "speciation_growth"
    elif extinction_risk >= 0.45:
        phase = "resilience_guard"

    actions: List[Dict[str, Any]]
    if phase == "delta_amplification":
        actions = [
            {"action": "amplify_environment_delta", "strength": round(delta_amplification, 4), "reason": "low_environment_differentiation"},
            {"action": "seed_trait_variations", "strength": round(1.0 - base_diff, 4), "reason": "bootstrap_branching"},
        ]
    elif phase == "speciation_growth":
        actions = [
            {"action": "promote_environment_speciation", "strength": round(speciation_score, 4), "reason": "divergence_maturing"},
            {"action": "protect_high_fitness_branches", "strength": round(multiworld_resilience, 4), "reason": "selection_efficiency"},
        ]
    elif phase == "resilience_guard":
        actions = [
            {"action": "reduce_extinction_pressure", "strength": round(extinction_risk, 4), "reason": "high_environment_risk"},
            {"action": "stabilize_constraint_gradients", "strength": round(constraint_pressure, 4), "reason": "external_pressure_guard"},
        ]
    else:
        actions = [
            {"action": "maintain_coevolution_balance", "strength": round(multiworld_resilience, 4), "reason": "balanced_evolutionary_state"},
            {"action": "monitor_environment_phylogeny", "strength": round(environment_evolution_index, 4), "reason": "continuous_learning"},
        ]

    output = {
        "timestamp": ts,
        "environment_evolution_phase": phase,
        "environment_count": env_count,
        "delta_amplification": round(delta_amplification, 4),
        "environment_evolution_index": round(environment_evolution_index, 4),
        "environment_speciation_score": round(speciation_score, 4),
        "environment_extinction_risk": round(extinction_risk, 4),
        "multiworld_resilience": round(multiworld_resilience, 4),
        "evolution_energy": round(evolution_energy, 4),
        "selection_pressure": round(selection_pressure, 4),
        "environment_rows": evolved_envs,
        "actions": actions,
    }

    summary = {
        "environment_evolution_phase": phase,
        "environment_count": env_count,
        "environment_evolution_index": output["environment_evolution_index"],
        "environment_speciation_score": output["environment_speciation_score"],
        "environment_extinction_risk": output["environment_extinction_risk"],
        "multiworld_resilience": output["multiworld_resilience"],
        "top_action": actions[0]["action"] if actions else "",
    }

    history = {
        "timestamp": ts,
        "environment_evolution_phase": phase,
        "environment_evolution_index": output["environment_evolution_index"],
        "environment_speciation_score": output["environment_speciation_score"],
        "environment_extinction_risk": output["environment_extinction_risk"],
        "multiworld_resilience": output["multiworld_resilience"],
        "top_action": summary["top_action"],
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Environment Evolution Engine.")
    parser.add_argument("--multi-environment-json", default="no_stall/research/civilization_multi_environment.json")
    parser.add_argument("--environment-branching-json", default="no_stall/research/civilization_environment_branching.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--mini-darwin-adaptive-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_evolution_history.jsonl")
    args = parser.parse_args()

    rows = build_environment_evolution(
        multi_env=_read_json(Path(args.multi_environment_json)),
        env_branching=_read_json(Path(args.environment_branching_json)),
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
        mini_darwin_adaptive=_read_json(Path(args.mini_darwin_adaptive_json)),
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

    print(f"civilization_environment_evolution_json={p_out}")
    print(f"civilization_environment_evolution_summary_json={p_summary}")
    print(f"civilization_environment_evolution_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
