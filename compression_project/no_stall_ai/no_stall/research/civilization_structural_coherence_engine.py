"""Civilization Structural-Coherence engine (45th line)."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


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


def _cluster_harmony(nodes: List[Dict[str, Any]]) -> float:
    clusters: Dict[str, int] = {}
    for n in nodes:
        c = str(n.get("cluster", "unknown"))
        clusters[c] = clusters.get(c, 0) + 1
    if len(clusters) <= 1:
        return 1.0
    vals = list(clusters.values())
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    cv = math.sqrt(var) / max(mean, 1e-9)
    return _clip(1.0 - cv, 0.0, 1.0)


def _redundancy_score(nodes: List[Dict[str, Any]]) -> float:
    if not nodes:
        return 0.0
    seen: Dict[Tuple[str, str], int] = {}
    for n in nodes:
        key = (str(n.get("type", "")), str(n.get("cluster", "")))
        seen[key] = seen.get(key, 0) + 1
    redundant = sum(max(0, c - 2) for c in seen.values())
    return _clip(redundant / max(1, len(nodes)), 0.0, 1.0)


def _entropy_score(edges: List[Dict[str, Any]]) -> float:
    w = [_safe_float(e.get("weight"), _safe_float(e.get("causality"), 0.0)) for e in edges if isinstance(e, dict)]
    w = [x for x in w if x > 0]
    if not w:
        return 0.0
    total = sum(w)
    probs = [x / total for x in w]
    h = -sum(p * math.log(p + 1e-12) for p in probs)
    h_norm = h / max(math.log(len(probs) + 1e-12), 1e-9)
    return _clip(h_norm, 0.0, 1.0)


def _causal_alignment(meta_causality: Dict[str, Any], navigation: Dict[str, Any]) -> float:
    top_edges = meta_causality.get("top_edges", []) if isinstance(meta_causality.get("top_edges"), list) else []
    top = top_edges[0] if top_edges and isinstance(top_edges[0], dict) else {}
    corr = abs(_safe_float(top.get("evidence", {}).get("corr"), 0.0))
    nav = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    nav_strength = (
        abs(_safe_float(nav.get("signal"), 0.0))
        + abs(_safe_float(nav.get("constraint"), 0.0))
        + abs(_safe_float(nav.get("delta"), 0.0))
    ) / 3.0
    return _clip(0.7 * corr + 0.3 * (1.0 - nav_strength), 0.0, 1.0)


def _coherence_phase(idx: float) -> str:
    if idx < 0.35:
        return "Normalize"
    if idx < 0.65:
        return "Rebalance"
    return "Rewire"


def _chaos_level(fracture_score: float, entropy_score: float) -> str:
    if fracture_score > 0.55 or entropy_score > 0.60:
        return "High"
    if fracture_score > 0.35:
        return "Medium"
    return "Low"


def build_structural_coherence(
    structural_evolution: Dict[str, Any],
    structural_intelligence: Dict[str, Any],
    lattice: Dict[str, Any],
    meta_causality: Dict[str, Any],
    navigation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    weak_points = structural_intelligence.get("weak_points", [])
    if not isinstance(weak_points, list):
        weak_points = []
    weak_points_count = len(weak_points)

    nodes = lattice.get("nodes", []) if isinstance(lattice.get("nodes"), list) else []
    edges = lattice.get("edges", []) if isinstance(lattice.get("edges"), list) else []

    # metrics
    fracture_score = _clip(weak_points_count * 0.16, 0.0, 1.0)
    cluster_harmony = _cluster_harmony(nodes)
    entropy_score = _entropy_score(edges)
    redundancy_score = _redundancy_score(nodes)
    causal_alignment = _causal_alignment(meta_causality, navigation)

    coherence_index = _clip(
        0.30 * (1.0 - fracture_score)
        + 0.25 * cluster_harmony
        + 0.20 * (1.0 - entropy_score)
        + 0.15 * (1.0 - redundancy_score)
        + 0.10 * causal_alignment,
        0.0,
        1.0,
    )
    chaos_level = _chaos_level(fracture_score, entropy_score)
    coherence_phase = _coherence_phase(coherence_index)

    # action generation
    actions: List[Dict[str, Any]] = []
    if coherence_phase == "Normalize":
        actions.extend(
            [
                {"action": "patch_fractures", "target": "weak_regions", "strength": round(_clip(fracture_score, 0.0, 1.0), 4), "reason": "fracture_score_high"},
                {"action": "reduce_entropy", "target": "causal_graph", "strength": round(_clip(entropy_score, 0.0, 1.0), 4), "reason": "entropy_score_high"},
                {"action": "collapse_dead_clusters", "target": "isolated_clusters", "strength": round(_clip(1.0 - cluster_harmony, 0.0, 1.0), 4), "reason": "harmony_low"},
                {"action": "harmonize_sparse_regions", "target": "sparse_nodes", "strength": round(_clip(0.6 * fracture_score + 0.4 * (1.0 - cluster_harmony), 0.0, 1.0), 4), "reason": "sparse_imbalance"},
            ]
        )
    elif coherence_phase == "Rebalance":
        actions.extend(
            [
                {"action": "rebalance_weight_distribution", "target": "cluster_weights", "strength": round(_clip(1.0 - cluster_harmony, 0.0, 1.0), 4), "reason": "weight_imbalance"},
                {"action": "shift_causal_center", "target": "causal_core", "strength": round(_clip(1.0 - causal_alignment, 0.0, 1.0), 4), "reason": "causal_mismatch"},
                {"action": "redistribute_navigation_axes", "target": "signal_constraint_delta", "strength": round(_clip(entropy_score, 0.0, 1.0), 4), "reason": "axis_skew"},
            ]
        )
    else:  # Rewire
        actions.extend(
            [
                {"action": "rewire_isolated_nodes", "target": "isolates", "strength": round(_clip(fracture_score * 0.8, 0.0, 1.0), 4), "reason": "isolated_nodes"},
                {"action": "merge_parallel_branches", "target": "redundant_paths", "strength": round(_clip(redundancy_score, 0.0, 1.0), 4), "reason": "redundancy_detected"},
                {"action": "optimize_cluster_transitions", "target": "cluster_edges", "strength": round(_clip(1.0 - cluster_harmony, 0.0, 1.0), 4), "reason": "transition_cost_high"},
            ]
        )

    # sort and top actions
    actions.sort(key=lambda x: _safe_float(x.get("strength"), 0.0), reverse=True)
    top_actions = actions[:5]

    output = {
        "timestamp": ts,
        "coherence_index": round(coherence_index, 4),
        "fracture_score": round(fracture_score, 4),
        "redundancy_score": round(redundancy_score, 4),
        "entropy_score": round(entropy_score, 4),
        "cluster_harmony": round(cluster_harmony, 4),
        "causal_alignment": round(causal_alignment, 4),
        "chaos_level": chaos_level,
        "coherence_phase": coherence_phase,
        "actions": actions,
    }

    actions_out = {
        "timestamp": ts,
        "coherence_phase": coherence_phase,
        "top_actions": top_actions,
        "action_count": len(actions),
        "source_evolution_phase": str(structural_evolution.get("evolution_phase", "")),
    }

    summary = {
        "coherence_index": output["coherence_index"],
        "chaos_level": chaos_level,
        "coherence_phase": coherence_phase,
        "top_action": top_actions[0]["action"] if top_actions else "",
        "fracture_score": output["fracture_score"],
        "entropy_score": output["entropy_score"],
        "cluster_harmony": output["cluster_harmony"],
    }
    history_row = {
        "timestamp": ts,
        "coherence_index": output["coherence_index"],
        "chaos_level": chaos_level,
        "coherence_phase": coherence_phase,
        "top_action": summary["top_action"],
    }
    return {"output": output, "actions": actions_out, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Structural-Coherence engine.")
    parser.add_argument("--civilization-structural-evolution-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--civilization-structural-intelligence-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--output-actions-json", default="no_stall/research/civilization_structural_coherence_actions.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_structural_coherence_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_structural_coherence_history.jsonl")
    args = parser.parse_args()

    rows = build_structural_coherence(
        structural_evolution=_read_json(Path(args.civilization_structural_evolution_json)),
        structural_intelligence=_read_json(Path(args.civilization_structural_intelligence_json)),
        lattice=_read_json(Path(args.civilization_lattice_json)),
        meta_causality=_read_json(Path(args.civilization_meta_causality_json)),
        navigation=_read_json(Path(args.civilization_navigation_json)),
    )

    p_out = Path(args.output_json)
    p_actions = Path(args.output_actions_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_actions.write_text(json.dumps(rows["actions"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_structural_coherence_json={p_out}")
    print(f"civilization_structural_coherence_actions_json={p_actions}")
    print(f"civilization_structural_coherence_summary_json={p_summary}")
    print(f"civilization_structural_coherence_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
