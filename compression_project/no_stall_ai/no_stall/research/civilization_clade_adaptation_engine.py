"""Civilization Clade-Level Adaptation Engine (60th line)."""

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


def build_clade_adaptation(
    speciation: Dict[str, Any],
    env_evolution: Dict[str, Any],
    mini_darwin_adaptive: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
    external_constraints: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    speciation_index = _clip(_safe_float(speciation.get("speciation_index"), 0.0), 0.0, 1.0)
    trait_split_strength = _clip(_safe_float(speciation.get("trait_split_strength"), 0.0), 0.0, 1.0)
    lineage_distance = _clip(_safe_float(speciation.get("lineage_distance"), 0.0), 0.0, 1.0)
    clades = speciation.get("clades", []) if isinstance(speciation.get("clades"), list) else []

    env_evolution_index = _clip(_safe_float(env_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)
    env_extinction_risk = _clip(_safe_float(env_evolution.get("environment_extinction_risk"), 0.0), 0.0, 1.0)

    adaptive_evolution_index = _clip(_safe_float(mini_darwin_adaptive.get("adaptive_evolution_index"), 0.0), 0.0, 1.0)
    ecosystem_sync_score = _clip(_safe_float(mini_darwin_adaptive.get("ecosystem_sync_score"), 0.0), 0.0, 1.0)
    darwin_pressure = _clip(_safe_float(mini_darwin_adaptive.get("darwin_selection_pressure"), 1.0), 0.0, 2.0)

    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    constraint_pressure = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)

    clade_adaptation_index = _clip(
        0.30 * speciation_index
        + 0.20 * trait_split_strength
        + 0.20 * adaptive_evolution_index
        + 0.15 * internal_adaptation_index
        + 0.15 * (1.0 - constraint_pressure),
        0.0,
        1.0,
    )

    clade_divergence_gain = _clip(
        0.4 * lineage_distance + 0.3 * trait_split_strength + 0.3 * env_evolution_index,
        0.0,
        1.0,
    )

    rows = env_evolution.get("environment_rows", []) if isinstance(env_evolution.get("environment_rows"), list) else []
    env_map = {str(r.get("environment", "")): r for r in rows if isinstance(r, dict)}

    clade_rows: List[Dict[str, Any]] = []
    phase = "clade_bootstrap"
    if clade_adaptation_index >= 0.35:
        phase = "clade_differentiation"
    if clade_adaptation_index >= 0.52 and clade_divergence_gain >= 0.30:
        phase = "clade_specialization"
    if clade_adaptation_index >= 0.68 and ecosystem_sync_score >= 0.70:
        phase = "clade_stabilization"

    for i, c in enumerate(clades):
        if not isinstance(c, dict):
            continue
        members = c.get("members", []) if isinstance(c.get("members"), list) else []
        member_pressures: List[float] = []
        member_fitness: List[float] = []

        for m in members:
            row = env_map.get(str(m), {})
            member_pressures.append(_clip(_safe_float(row.get("constraint_pressure"), constraint_pressure), 0.0, 1.0))
            member_fitness.append(_clip(_safe_float(row.get("avg_civilization_fitness"), 0.5), 0.0, 1.0))

        p_mean = _mean(member_pressures)
        f_mean = _mean(member_fitness)
        c_spec = _clip(_safe_float(c.get("avg_speciation"), speciation_index), 0.0, 1.0)
        c_ext = _clip(_safe_float(c.get("avg_extinction_risk"), env_extinction_risk), 0.0, 1.0)

        explore_bias = _clip(0.40 * c_spec + 0.25 * clade_divergence_gain + 0.15 * adaptive_evolution_index - 0.15 * p_mean, 0.0, 1.0)
        stabilize_bias = _clip(0.35 * (1.0 - c_ext) + 0.25 * internal_adaptation_index + 0.20 * ecosystem_sync_score + 0.20 * (1.0 - p_mean), 0.0, 1.0)
        resource_bias = _clip(0.45 * (1.0 - p_mean) + 0.30 * f_mean + 0.15 * (1.0 - constraint_pressure) + 0.10 * (darwin_pressure / 2.0), 0.0, 1.0)
        mutation_bias = _clip(0.35 * c_spec + 0.25 * (darwin_pressure / 2.0) + 0.20 * clade_divergence_gain + 0.20 * (1.0 - ecosystem_sync_score), 0.0, 1.0)

        clade_rows.append(
            {
                "clade_id": str(c.get("clade_id", f"clade_{i+1}")),
                "member_count": int(_safe_float(c.get("member_count"), len(members))),
                "members": members,
                "profile": {
                    "avg_speciation": round(c_spec, 4),
                    "avg_extinction_risk": round(c_ext, 4),
                    "avg_pressure": round(p_mean, 4),
                    "avg_fitness": round(f_mean, 4),
                },
                "policy_bias": {
                    "explore_bias": round(explore_bias, 4),
                    "stabilize_bias": round(stabilize_bias, 4),
                    "resource_bias": round(resource_bias, 4),
                    "mutation_bias": round(mutation_bias, 4),
                },
            }
        )

    action_pool = {
        "clade_bootstrap": [
            {"action": "amplify_clade_traits", "strength": round(_clip(0.35 + trait_split_strength, 0.0, 1.0), 4), "reason": "low_clade_divergence"},
            {"action": "split_policy_vectors", "strength": round(clade_divergence_gain, 4), "reason": "initialize_clade_profiles"},
        ],
        "clade_differentiation": [
            {"action": "split_policy_vectors", "strength": round(clade_adaptation_index, 4), "reason": "clade_identity_forming"},
            {"action": "rebalance_clade_pressure", "strength": round(constraint_pressure, 4), "reason": "pressure_equalization"},
        ],
        "clade_specialization": [
            {"action": "enforce_clade_specialization", "strength": round(clade_divergence_gain, 4), "reason": "distinctive_trajectory_growth"},
            {"action": "target_mini_darwin_bias_per_clade", "strength": round(adaptive_evolution_index, 4), "reason": "guided_speciation"},
        ],
        "clade_stabilization": [
            {"action": "stabilize_clade_boundaries", "strength": round(ecosystem_sync_score, 4), "reason": "high_coherence_control"},
            {"action": "maintain_balanced_clade_policies", "strength": round(clade_adaptation_index, 4), "reason": "steady_state"},
        ],
    }
    actions = action_pool.get(phase, action_pool["clade_bootstrap"])

    output = {
        "timestamp": ts,
        "clade_adaptation_phase": phase,
        "clade_adaptation_index": round(clade_adaptation_index, 4),
        "clade_divergence_gain": round(clade_divergence_gain, 4),
        "source_speciation_index": round(speciation_index, 4),
        "source_environment_evolution_index": round(env_evolution_index, 4),
        "clade_count": len(clade_rows),
        "clades": clade_rows,
        "actions": actions,
    }

    summary = {
        "clade_adaptation_phase": phase,
        "clade_adaptation_index": output["clade_adaptation_index"],
        "clade_divergence_gain": output["clade_divergence_gain"],
        "clade_count": output["clade_count"],
        "top_action": actions[0]["action"] if actions else "",
    }

    history = {
        "timestamp": ts,
        "clade_adaptation_phase": phase,
        "clade_adaptation_index": output["clade_adaptation_index"],
        "clade_divergence_gain": output["clade_divergence_gain"],
        "clade_count": output["clade_count"],
        "top_action": summary["top_action"],
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Clade-Level Adaptation Engine.")
    parser.add_argument("--environment-speciation-json", default="no_stall/research/civilization_environment_speciation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--mini-darwin-adaptive-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_adaptation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_adaptation_history.jsonl")
    args = parser.parse_args()

    rows = build_clade_adaptation(
        speciation=_read_json(Path(args.environment_speciation_json)),
        env_evolution=_read_json(Path(args.environment_evolution_json)),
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

    print(f"civilization_clade_adaptation_json={p_out}")
    print(f"civilization_clade_adaptation_summary_json={p_summary}")
    print(f"civilization_clade_adaptation_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
