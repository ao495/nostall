"""Civilization Environment Branching & Evolution Engine (57th line)."""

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


def _branch_templates() -> List[Dict[str, Any]]:
    return [
        {
            "name": "arid_resource_stress",
            "delta": {"resource": 0.28, "noise": 0.08, "communication": 0.04, "physical": 0.10, "social": 0.03, "cognitive": 0.02},
        },
        {
            "name": "signal_turbulence",
            "delta": {"resource": 0.04, "noise": 0.26, "communication": 0.14, "physical": 0.05, "social": 0.07, "cognitive": 0.06},
        },
        {
            "name": "cooperative_low_noise",
            "delta": {"resource": -0.05, "noise": -0.12, "communication": -0.08, "physical": -0.03, "social": -0.07, "cognitive": -0.02},
        },
        {
            "name": "high_latency_fragmented",
            "delta": {"resource": 0.08, "noise": 0.10, "communication": 0.30, "physical": 0.04, "social": 0.05, "cognitive": 0.06},
        },
    ]


def _apply(base: Dict[str, float], delta: Dict[str, float]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for k, v in base.items():
        out[k] = round(_clip(v + _safe_float(delta.get(k), 0.0), 0.0, 1.0), 4)
    return out


def build_environment_branching(
    multi_env: Dict[str, Any],
    adaptive: Dict[str, Any],
    external_constraints: Dict[str, Any],
    parallel_core: Dict[str, Any],
    max_branches: int,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    base_constraints = external_constraints.get("constraint_profile", {}) if isinstance(external_constraints.get("constraint_profile"), dict) else {}
    if not base_constraints:
        base_constraints = {"physical": 0.42, "resource": 0.58, "communication": 0.47, "cognitive": 0.39, "social": 0.36, "noise": 0.31}

    aei = _clip(_safe_float(adaptive.get("adaptive_evolution_index"), 0.5), 0.0, 1.0)
    sync = _clip(_safe_float(adaptive.get("ecosystem_sync_score"), 0.5), 0.0, 1.0)
    multi_stability = _clip(_safe_float(multi_env.get("multi_environment_stability"), 0.5), 0.0, 1.0)
    base_diff = _clip(_safe_float(multi_env.get("environment_differentiation_index"), 0.0), 0.0, 1.0)

    civs = parallel_core.get("civilizations", []) if isinstance(parallel_core.get("civilizations"), list) else []
    civ_ids = [str(c.get("id", f"civ_{i+1}")) for i, c in enumerate(civs)]
    if not civ_ids:
        civ_ids = ["civilization_A"]

    templates = _branch_templates()[: max(2, min(max_branches, 4))]
    branch_rows: List[Dict[str, Any]] = []
    civ_scores: Dict[str, Dict[str, float]] = {}
    selected_env: Dict[str, str] = {}

    for i, t in enumerate(templates):
        # amplify branch deltas when current environment differentiation is too low
        amplify = 1.0 + _clip(0.35 - base_diff, 0.0, 0.35) * 1.8
        scaled_delta = {k: _safe_float(v) * amplify for k, v in t["delta"].items()}
        profile = _apply(base_constraints, scaled_delta)
        pressure = _clip(sum(profile.values()) / max(1, len(profile)), 0.0, 1.0)

        env_scores: Dict[str, float] = {}
        for c in civs:
            cid = str(c.get("id", "unknown"))
            c_field = _clip(_safe_float(c.get("field_strength"), 0.5), 0.0, 1.0)
            c_tension = _clip(_safe_float(c.get("tension_norm"), 0.5), 0.0, 1.0)
            c_feedback = _clip(_safe_float(c.get("feedback_confidence"), 0.5), 0.0, 1.0)
            c_mini = _clip(_safe_float(c.get("mini_coherence"), 0.5), 0.0, 1.0)

            score = _clip(
                0.22 * aei
                + 0.18 * sync
                + 0.16 * c_feedback
                + 0.14 * c_mini
                + 0.12 * c_field
                + 0.08 * (1.0 - c_tension)
                - 0.22 * pressure
                + 0.08 * (i / max(1, len(templates) - 1)),
                0.0,
                1.0,
            )
            env_scores[cid] = round(score, 4)
        civ_scores[t["name"]] = env_scores

        vals = list(env_scores.values()) if env_scores else [0.0]
        branch_rows.append(
            {
                "environment": t["name"],
                "constraint_profile": profile,
                "constraint_pressure": round(pressure, 4),
                "avg_fitness": round(sum(vals) / max(1, len(vals)), 4),
                "fitness_spread": round(max(vals) - min(vals), 4),
                "best_civilization": max(env_scores, key=env_scores.get) if env_scores else "",
            }
        )

    # best environment per civilization
    for cid in civ_ids:
        best_name = ""
        best_score = -1.0
        for env_name, scores in civ_scores.items():
            sc = _safe_float(scores.get(cid), 0.0)
            if sc > best_score:
                best_score = sc
                best_name = env_name
        selected_env[cid] = best_name

    spreads = [r["fitness_spread"] for r in branch_rows] if branch_rows else [0.0]
    env_branching_index = _clip(sum(spreads) / max(1, len(spreads)), 0.0, 1.0)
    trajectory_divergence = _clip(
        0.45 * env_branching_index
        + 0.25 * (1.0 - base_diff)
        + 0.15 * (1.0 - multi_stability)
        + 0.15 * (1.0 - sync),
        0.0,
        1.0,
    )
    branch_stability = _clip(0.45 * multi_stability + 0.30 * sync + 0.25 * (1.0 - trajectory_divergence), 0.0, 1.0)

    phase = "branching_bootstrap"
    if env_branching_index > 0.12 and branch_stability > 0.55:
        phase = "trajectory_split"
    elif branch_stability < 0.45:
        phase = "stability_guard"

    actions: List[Dict[str, Any]] = []
    if phase == "branching_bootstrap":
        actions = [
            {"action": "amplify_environment_delta", "strength": round(_clip(0.4 - base_diff, 0.0, 1.0), 4), "reason": "low_environment_differentiation"},
            {"action": "assign_civilization_specialization", "strength": round(env_branching_index, 4), "reason": "trajectory_init"},
        ]
    elif phase == "trajectory_split":
        actions = [
            {"action": "preserve_split_trajectories", "strength": round(trajectory_divergence, 4), "reason": "healthy_divergence"},
            {"action": "cross_environment_knowledge_transfer", "strength": round(branch_stability, 4), "reason": "stable_exchange"},
        ]
    else:
        actions = [
            {"action": "limit_branching_intensity", "strength": round(1.0 - branch_stability, 4), "reason": "stability_recovery"},
            {"action": "temporarily_reduce_pressure_variance", "strength": round(trajectory_divergence, 4), "reason": "guard_mode"},
        ]

    output = {
        "timestamp": ts,
        "environment_branching_phase": phase,
        "branch_count": len(branch_rows),
        "environment_branch_rows": branch_rows,
        "civilization_scores_by_branch": civ_scores,
        "civilization_best_environment": selected_env,
        "environment_branching_index": round(env_branching_index, 4),
        "trajectory_divergence": round(trajectory_divergence, 4),
        "branch_stability": round(branch_stability, 4),
        "actions": actions,
    }
    summary = {
        "environment_branching_phase": phase,
        "branch_count": output["branch_count"],
        "environment_branching_index": output["environment_branching_index"],
        "trajectory_divergence": output["trajectory_divergence"],
        "branch_stability": output["branch_stability"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "environment_branching_phase": phase,
        "environment_branching_index": output["environment_branching_index"],
        "trajectory_divergence": output["trajectory_divergence"],
        "branch_stability": output["branch_stability"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Environment Branching & Evolution Engine.")
    parser.add_argument("--multi-environment-json", default="no_stall/research/civilization_multi_environment.json")
    parser.add_argument("--adaptive-evolution-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--parallel-core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--max-branches", type=int, default=4)
    parser.add_argument("--output-json", default="no_stall/research/civilization_environment_branching.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_branching_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_branching_history.jsonl")
    args = parser.parse_args()

    rows = build_environment_branching(
        multi_env=_read_json(Path(args.multi_environment_json)),
        adaptive=_read_json(Path(args.adaptive_evolution_json)),
        external_constraints=_read_json(Path(args.external_constraints_json)),
        parallel_core=_read_json(Path(args.parallel_core_json)),
        max_branches=args.max_branches,
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_environment_branching_json={p_out}")
    print(f"civilization_environment_branching_summary_json={p_summary}")
    print(f"civilization_environment_branching_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
