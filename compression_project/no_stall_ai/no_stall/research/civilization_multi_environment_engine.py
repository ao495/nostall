"""Civilization Multi-Environment Simulation Engine (56th line)."""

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


def _environments() -> List[Dict[str, Any]]:
    return [
        {
            "name": "resource_scarcity",
            "delta": {"resource": 0.22, "communication": 0.08, "noise": 0.04, "physical": 0.10, "social": 0.06, "cognitive": 0.03},
        },
        {
            "name": "communication_delay",
            "delta": {"resource": 0.03, "communication": 0.24, "noise": 0.09, "physical": 0.05, "social": 0.07, "cognitive": 0.06},
        },
        {
            "name": "high_noise_flux",
            "delta": {"resource": 0.05, "communication": 0.08, "noise": 0.28, "physical": 0.04, "social": 0.05, "cognitive": 0.07},
        },
        {
            "name": "balanced_baseline",
            "delta": {"resource": -0.06, "communication": -0.05, "noise": -0.07, "physical": -0.04, "social": -0.03, "cognitive": -0.02},
        },
    ]


def _apply_constraints(base: Dict[str, float], delta: Dict[str, float]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for k, v in base.items():
        out[k] = round(_clip(v + _safe_float(delta.get(k), 0.0), 0.0, 1.0), 4)
    return out


def build_multi_environment(
    adaptive: Dict[str, Any],
    external_constraints: Dict[str, Any],
    parallel_core: Dict[str, Any],
    diversity: Dict[str, Any],
    max_envs: int,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    base_constraints = external_constraints.get("constraint_profile", {}) if isinstance(external_constraints.get("constraint_profile"), dict) else {}
    if not base_constraints:
        base_constraints = {"physical": 0.42, "resource": 0.58, "communication": 0.47, "cognitive": 0.39, "social": 0.36, "noise": 0.31}

    aei = _clip(_safe_float(adaptive.get("adaptive_evolution_index"), 0.5), 0.0, 1.0)
    eco_sync = _clip(_safe_float(adaptive.get("ecosystem_sync_score"), 0.5), 0.0, 1.0)
    div = _clip(_safe_float(diversity.get("divergence_score"), 0.0), 0.0, 1.0)
    interaction = _clip(_safe_float(diversity.get("interaction_strength"), 0.0), 0.0, 1.0)
    civs = parallel_core.get("civilizations", []) if isinstance(parallel_core.get("civilizations"), list) else []

    scenarios = _environments()[: max(1, min(max_envs, 4))]
    env_rows: List[Dict[str, Any]] = []
    civ_scores_by_env: Dict[str, Dict[str, float]] = {}

    for s in scenarios:
        constraints = _apply_constraints(base_constraints, s["delta"])
        pressure = _clip(sum(constraints.values()) / max(1, len(constraints)), 0.0, 1.0)

        env_civ_scores: Dict[str, float] = {}
        for civ in civs:
            c_field = _clip(_safe_float(civ.get("field_strength"), 0.5), 0.0, 1.0)
            c_tension = _clip(_safe_float(civ.get("tension_norm"), 0.5), 0.0, 1.0)
            c_feedback = _clip(_safe_float(civ.get("feedback_confidence"), 0.5), 0.0, 1.0)
            c_mini = _clip(_safe_float(civ.get("mini_coherence"), 0.5), 0.0, 1.0)

            score = _clip(
                0.30 * aei
                + 0.20 * eco_sync
                + 0.15 * c_feedback
                + 0.15 * c_mini
                + 0.10 * (1.0 - c_tension)
                + 0.10 * c_field
                - 0.20 * pressure
                + 0.08 * div
                - 0.06 * interaction,
                0.0,
                1.0,
            )
            env_civ_scores[str(civ.get("id", "unknown"))] = round(score, 4)

        civ_scores_by_env[s["name"]] = env_civ_scores
        scores = list(env_civ_scores.values()) if env_civ_scores else [0.0]
        env_rows.append(
            {
                "environment": s["name"],
                "constraint_profile": constraints,
                "constraint_pressure": round(pressure, 4),
                "avg_civilization_fitness": round(sum(scores) / max(1, len(scores)), 4),
                "best_civilization": max(env_civ_scores, key=env_civ_scores.get) if env_civ_scores else "",
                "worst_civilization": min(env_civ_scores, key=env_civ_scores.get) if env_civ_scores else "",
                "fitness_spread": round(max(scores) - min(scores), 4),
            }
        )

    spreads = [row["fitness_spread"] for row in env_rows] if env_rows else [0.0]
    env_differentiation_index = _clip(sum(spreads) / max(1, len(spreads)), 0.0, 1.0)
    avg_env_pressure = _clip(sum(row["constraint_pressure"] for row in env_rows) / max(1, len(env_rows)), 0.0, 1.0)
    multi_env_stability = _clip(0.45 * eco_sync + 0.25 * aei + 0.15 * (1.0 - avg_env_pressure) + 0.15 * (1.0 - env_differentiation_index), 0.0, 1.0)

    if env_differentiation_index > 0.25 and multi_env_stability > 0.55:
        phase = "diverse_stable"
    elif multi_env_stability < 0.45:
        phase = "stress_response"
    else:
        phase = "adaptive_balancing"

    actions: List[Dict[str, Any]] = []
    if phase == "stress_response":
        actions = [
            {"action": "lower_environmental_intensity", "strength": round(avg_env_pressure, 4), "reason": "stability_drop"},
            {"action": "boost_internal_resilience_loops", "strength": round(1.0 - multi_env_stability, 4), "reason": "protect_multi_env_cycle"},
        ]
    elif phase == "diverse_stable":
        actions = [
            {"action": "preserve_environmental_diversity", "strength": round(env_differentiation_index, 4), "reason": "healthy_differentiation"},
            {"action": "selective_cross_environment_transfer", "strength": round(multi_env_stability, 4), "reason": "knowledge_reuse"},
        ]
    else:
        actions = [
            {"action": "maintain_adaptive_environment_balance", "strength": round(multi_env_stability, 4), "reason": "balanced_multi_env_state"}
        ]

    output = {
        "timestamp": ts,
        "multi_environment_phase": phase,
        "environment_count": len(env_rows),
        "environment_rows": env_rows,
        "civilization_scores_by_environment": civ_scores_by_env,
        "environment_differentiation_index": round(env_differentiation_index, 4),
        "multi_environment_stability": round(multi_env_stability, 4),
        "average_environment_pressure": round(avg_env_pressure, 4),
        "actions": actions,
    }
    summary = {
        "multi_environment_phase": phase,
        "environment_count": output["environment_count"],
        "environment_differentiation_index": output["environment_differentiation_index"],
        "multi_environment_stability": output["multi_environment_stability"],
        "average_environment_pressure": output["average_environment_pressure"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "multi_environment_phase": phase,
        "environment_differentiation_index": output["environment_differentiation_index"],
        "multi_environment_stability": output["multi_environment_stability"],
        "average_environment_pressure": output["average_environment_pressure"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Multi-Environment Simulation Engine.")
    parser.add_argument("--adaptive-evolution-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--parallel-core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--diversity-coherence-json", default="no_stall/research/civilization_diversity_coherence.json")
    parser.add_argument("--max-environments", type=int, default=4)
    parser.add_argument("--output-json", default="no_stall/research/civilization_multi_environment.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_multi_environment_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multi_environment_history.jsonl")
    args = parser.parse_args()

    rows = build_multi_environment(
        adaptive=_read_json(Path(args.adaptive_evolution_json)),
        external_constraints=_read_json(Path(args.external_constraints_json)),
        parallel_core=_read_json(Path(args.parallel_core_json)),
        diversity=_read_json(Path(args.diversity_coherence_json)),
        max_envs=args.max_environments,
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_multi_environment_json={p_out}")
    print(f"civilization_multi_environment_summary_json={p_summary}")
    print(f"civilization_multi_environment_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
