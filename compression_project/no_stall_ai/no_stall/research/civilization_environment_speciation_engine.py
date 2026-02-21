"""Civilization Environment Speciation Engine (59th line)."""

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


def _trait_distance(a: Dict[str, Any], b: Dict[str, Any]) -> float:
    keys = sorted(set(a.keys()) | set(b.keys()))
    if not keys:
        return 0.0
    diffs = [abs(_safe_float(a.get(k), 0.0) - _safe_float(b.get(k), 0.0)) for k in keys]
    return _clip(_mean(diffs), 0.0, 1.0)


def build_speciation(
    env_evolution: Dict[str, Any],
    env_branching: Dict[str, Any],
    multi_env: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    phase58 = str(env_evolution.get("environment_evolution_phase", ""))
    eei = _clip(_safe_float(env_evolution.get("environment_evolution_index"), 0.0), 0.0, 1.0)
    speciation_score58 = _clip(_safe_float(env_evolution.get("environment_speciation_score"), 0.0), 0.0, 1.0)
    extinction_risk = _clip(_safe_float(env_evolution.get("environment_extinction_risk"), 0.0), 0.0, 1.0)
    resilience = _clip(_safe_float(env_evolution.get("multiworld_resilience"), 0.0), 0.0, 1.0)

    branch_index = _clip(_safe_float(env_branching.get("environment_branching_index"), 0.0), 0.0, 1.0)
    trajectory_divergence = _clip(_safe_float(env_branching.get("trajectory_divergence"), 0.0), 0.0, 1.0)
    env_diff = _clip(_safe_float(multi_env.get("environment_differentiation_index"), 0.0), 0.0, 1.0)

    rows = env_evolution.get("environment_rows", []) if isinstance(env_evolution.get("environment_rows"), list) else []
    if not rows:
        rows = env_branching.get("environment_branch_rows", []) if isinstance(env_branching.get("environment_branch_rows"), list) else []

    n = len(rows)
    names = [str(r.get("environment", f"env_{i+1}")) for i, r in enumerate(rows)]

    # Build pairwise lineage distances
    pairwise: List[Dict[str, Any]] = []
    distances: List[float] = []
    for i in range(n):
        for j in range(i + 1, n):
            ai = rows[i].get("evolved_traits", rows[i].get("constraint_profile", {}))
            bj = rows[j].get("evolved_traits", rows[j].get("constraint_profile", {}))
            if not isinstance(ai, dict):
                ai = {}
            if not isinstance(bj, dict):
                bj = {}
            d = _trait_distance(ai, bj)
            pairwise.append({"a": names[i], "b": names[j], "distance": round(d, 4)})
            distances.append(d)

    lineage_distance = _clip(_mean(distances), 0.0, 1.0)

    # clade assignment (simple threshold clustering)
    threshold = 0.12 + 0.35 * speciation_score58 + 0.15 * trajectory_divergence
    threshold = _clip(threshold, 0.10, 0.55)

    assigned = [-1] * n
    clades: List[Dict[str, Any]] = []

    def _distance_idx(i: int, j: int) -> float:
        a = rows[i].get("evolved_traits", rows[i].get("constraint_profile", {}))
        b = rows[j].get("evolved_traits", rows[j].get("constraint_profile", {}))
        return _trait_distance(a if isinstance(a, dict) else {}, b if isinstance(b, dict) else {})

    clade_id = 0
    for i in range(n):
        if assigned[i] != -1:
            continue
        assigned[i] = clade_id
        members = [i]
        for j in range(i + 1, n):
            if assigned[j] != -1:
                continue
            if _distance_idx(i, j) <= threshold:
                assigned[j] = clade_id
                members.append(j)

        m_names = [names[k] for k in members]
        risks = [_clip(_safe_float(rows[k].get("extinction_risk"), extinction_risk), 0.0, 1.0) for k in members]
        specs = [_clip(_safe_float(rows[k].get("speciation_score"), speciation_score58), 0.0, 1.0) for k in members]
        clades.append(
            {
                "clade_id": f"clade_{clade_id+1}",
                "members": m_names,
                "member_count": len(members),
                "avg_speciation": round(_mean(specs), 4),
                "avg_extinction_risk": round(_mean(risks), 4),
            }
        )
        clade_id += 1

    clade_count = len(clades)

    trait_split_strength = _clip(
        0.40 * lineage_distance + 0.25 * speciation_score58 + 0.20 * trajectory_divergence + 0.15 * branch_index,
        0.0,
        1.0,
    )

    speciation_index = _clip(
        0.30 * eei
        + 0.22 * trait_split_strength
        + 0.16 * lineage_distance
        + 0.14 * trajectory_divergence
        + 0.10 * (clade_count / max(1, n))
        + 0.08 * (1.0 - extinction_risk),
        0.0,
        1.0,
    )

    phase = "speciation_seed"
    if speciation_index >= 0.30:
        phase = "incipient_speciation"
    if speciation_index >= 0.48 and clade_count >= 2:
        phase = "distinct_clades"
    if speciation_index >= 0.62 and resilience >= 0.60:
        phase = "stabilized_clades"

    actions: List[Dict[str, Any]] = []
    if phase == "speciation_seed":
        actions = [
            {"action": "increase_trait_pressure", "strength": round(_clip(0.35 + (0.20 - env_diff), 0.0, 1.0), 4), "reason": "low_trait_split"},
            {"action": "amplify_divergent_traits", "strength": round(trait_split_strength, 4), "reason": "seed_speciation"},
        ]
    elif phase == "incipient_speciation":
        actions = [
            {"action": "separate_clades", "strength": round(speciation_index, 4), "reason": "branching_progress"},
            {"action": "preserve_lineage_distance", "strength": round(lineage_distance, 4), "reason": "avoid_early_merge"},
        ]
    elif phase == "distinct_clades":
        actions = [
            {"action": "stabilize_clade_boundaries", "strength": round(resilience, 4), "reason": "multi_clade_state"},
            {"action": "merge_nearby_clades", "strength": round(_clip(1.0 - lineage_distance, 0.0, 1.0), 4), "reason": "prevent_fragmentation"},
        ]
    else:
        actions = [
            {"action": "maintain_speciation_balance", "strength": round(speciation_index, 4), "reason": "stable_clade_ecology"},
            {"action": "monitor_extinction_pressure", "strength": round(extinction_risk, 4), "reason": "long_term_guard"},
        ]

    output = {
        "timestamp": ts,
        "environment_speciation_phase": phase,
        "phase_58_context": phase58,
        "speciation_index": round(speciation_index, 4),
        "trait_split_strength": round(trait_split_strength, 4),
        "lineage_distance": round(lineage_distance, 4),
        "environment_clade_count": clade_count,
        "clades": clades,
        "pairwise_lineage_distance": pairwise,
        "threshold": round(threshold, 4),
        "actions": actions,
    }

    summary = {
        "environment_speciation_phase": phase,
        "speciation_index": output["speciation_index"],
        "trait_split_strength": output["trait_split_strength"],
        "lineage_distance": output["lineage_distance"],
        "environment_clade_count": clade_count,
        "top_action": actions[0]["action"] if actions else "",
    }

    history = {
        "timestamp": ts,
        "environment_speciation_phase": phase,
        "speciation_index": output["speciation_index"],
        "trait_split_strength": output["trait_split_strength"],
        "lineage_distance": output["lineage_distance"],
        "environment_clade_count": clade_count,
        "top_action": summary["top_action"],
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Environment Speciation Engine.")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--environment-branching-json", default="no_stall/research/civilization_environment_branching.json")
    parser.add_argument("--multi-environment-json", default="no_stall/research/civilization_multi_environment.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_environment_speciation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_speciation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_speciation_history.jsonl")
    args = parser.parse_args()

    rows = build_speciation(
        env_evolution=_read_json(Path(args.environment_evolution_json)),
        env_branching=_read_json(Path(args.environment_branching_json)),
        multi_env=_read_json(Path(args.multi_environment_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_environment_speciation_json={p_out}")
    print(f"civilization_environment_speciation_summary_json={p_summary}")
    print(f"civilization_environment_speciation_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
