"""Build Civilization Lattice structure (27th line)."""

from __future__ import annotations

import argparse
import csv
import json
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


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def _status_factor(status: str) -> float:
    s = str(status).upper()
    if s == "GROWING":
        return 1.0
    if s == "STABLE":
        return 0.7
    if s == "UNLINKED":
        return 0.5
    if s == "DECLINE":
        return 0.3
    if s == "RETIRED":
        return 0.1
    return 0.4


def _similarity(concept: Dict[str, Any], law: Dict[str, Any]) -> float:
    c_cat = str(concept.get("category", "")).strip()
    trace = law.get("trace", {}) if isinstance(law.get("trace"), dict) else {}
    l_cat = str(trace.get("category", "")).strip()
    c_signal = str(concept.get("signal", "")).strip()
    l_pattern = str(law.get("pattern", "")).strip()
    score = 0.0
    if c_cat and l_cat and c_cat == l_cat:
        score += 0.6
    if c_signal and l_pattern and c_signal == l_pattern:
        score += 0.4
    return _clamp01(score if score > 0 else (0.2 if c_signal and l_pattern and (c_signal in l_pattern or l_pattern in c_signal) else 0.0))


def _top_priority_map(priority_summary: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    rows = priority_summary.get("top_insights", [])
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        concept_id = str(row.get("concept", "")).strip()
        if not concept_id:
            continue
        p = _safe_float(row.get("priority"), 0.0)
        out[concept_id] = max(out.get(concept_id, 0.0), p)
    return out


def build_lattice(
    starmap: Dict[str, Any],
    starmap_summary: Dict[str, Any],
    drift_summary: Dict[str, Any],
    strength_rows: List[Dict[str, Any]],
    priority_summary: Dict[str, Any],
    steering: Dict[str, Any],
    flow_profile: Dict[str, Any],
    ci_data: Dict[str, Any],
) -> Dict[str, Any]:
    concept_nodes_src = starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else []
    concept_nodes_src = [x for x in concept_nodes_src if isinstance(x, dict)]
    law_drift_map = drift_summary.get("laws", {}) if isinstance(drift_summary.get("laws"), dict) else {}
    strength_by_law: Dict[str, Dict[str, Any]] = {}
    for row in strength_rows:
        lid = str(row.get("law_id", "")).strip()
        if lid:
            strength_by_law[lid] = row

    direction = steering.get("direction", {}) if isinstance(steering.get("direction"), dict) else {}
    signal_out = _safe_float(direction.get("signal_out"), _safe_float(direction.get("signal"), 0.0))
    constraint_out = _safe_float(direction.get("constraint_out"), _safe_float(direction.get("constraint"), 0.0))
    delta_out = _safe_float(direction.get("delta_out"), _safe_float(direction.get("delta"), 0.0))

    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    flow_priority = _safe_float(ratio.get("priority"), 0.0)
    flow_novelty = _safe_float(ratio.get("novelty"), 0.0)
    flow_repair = _safe_float(ratio.get("repair"), 0.0)

    top_priority = _top_priority_map(priority_summary)
    avg_priority = _safe_float(priority_summary.get("avg_priority"), 0.0)
    status_counts_meta = (
        starmap_summary.get("status_counts", {})
        if isinstance(starmap_summary.get("status_counts"), dict)
        else {}
    )
    total_concepts = max(1.0, sum(_safe_float(v, 0.0) for v in status_counts_meta.values()))
    decline_ratio = _safe_float(starmap_summary.get("decline_ratio"), -1.0)
    if decline_ratio < 0:
        decline_ratio = (
            _safe_float(status_counts_meta.get("DECLINE"), 0.0) + _safe_float(status_counts_meta.get("RETIRED"), 0.0)
        ) / total_concepts

    status_counts_law = (
        drift_summary.get("status_counts", {})
        if isinstance(drift_summary.get("status_counts"), dict)
        else {}
    )
    total_laws = max(1.0, sum(_safe_float(v, 0.0) for v in status_counts_law.values()))
    growing_law_ratio = _safe_float(status_counts_law.get("GROWING"), 0.0) / total_laws

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    edge_keys = set()

    # Concept nodes and preliminary relation map
    concept_by_id: Dict[str, Dict[str, Any]] = {}
    for c in concept_nodes_src:
        cid = str(c.get("id", "")).strip()
        if not cid:
            continue
        status = str(c.get("status", "UNLINKED"))
        cluster_factor = _status_factor(status)
        density = _safe_float(c.get("density"), 1.0)
        strength = _clamp01((density / 5.0 + _safe_float(c.get("avg_delta"), 0.0) + 0.5) / 2.0)
        local_w = _clamp01(strength * cluster_factor)
        node = {
            "id": cid,
            "type": "concept",
            "cluster": status.lower(),
            "strength": round(strength, 4),
            "connections": list(c.get("laws_linked", [])) if isinstance(c.get("laws_linked"), list) else [],
            "weights": {
                "signal": round(signal_out * strength, 4),
                "constraint": round(constraint_out * cluster_factor, 4),
                "delta": round(delta_out * cluster_factor, 4),
            },
            "flow": {
                "priority": round(flow_priority * local_w, 4),
                "novelty": round(flow_novelty * local_w, 4),
                "repair": round(flow_repair * local_w, 4),
            },
            "density": round(density, 4),
            "category": str(c.get("category", "")),
            "avg_delta": round(_safe_float(c.get("avg_delta"), 0.0), 4),
        }
        nodes.append(node)
        concept_by_id[cid] = c

    # Law nodes
    for law_id, law in law_drift_map.items():
        if not isinstance(law, dict):
            continue
        lid = str(law.get("law_id", "")).strip() or str(law_id).strip()
        if not lid:
            continue
        drift_status = str(law.get("current_status", "DECLINE"))
        adoption = _safe_float(law.get("current_adoption_rate"), 0.0)
        strength = _safe_float(law.get("current_strength"), 0.0)
        cluster_factor = _status_factor(drift_status)
        local_w = _clamp01(max(strength, 0.1) * cluster_factor)
        node = {
            "id": lid,
            "type": "law",
            "drift": drift_status,
            "adoption_rate": round(adoption, 4),
            "delta_gain": round(_safe_float(law.get("peak_strength"), strength) - strength, 4),
            "strength": round(strength, 4),
            "weights": {
                "signal": round(signal_out * strength, 4),
                "constraint": round(constraint_out * adoption, 4),
                "delta": round(delta_out * cluster_factor, 4),
            },
            "flow": {
                "priority": round(flow_priority * local_w, 4),
                "novelty": round(flow_novelty * local_w, 4),
                "repair": round(flow_repair * local_w, 4),
            },
            "connections": [],
        }
        nodes.append(node)

    # Edges concept -> law
    for c in concept_nodes_src:
        cid = str(c.get("id", "")).strip()
        if not cid:
            continue
        linked = c.get("laws_linked", [])
        if not isinstance(linked, list):
            continue
        for lid in linked:
            law_id = str(lid).strip()
            if not law_id:
                continue
            strength_row = strength_by_law.get(law_id, {})
            similarity = _similarity(c, strength_row)
            strength_gain = max(0.0, _safe_float(strength_row.get("strength"), _safe_float(strength_row.get("current_strength"), 0.0)) - 0.5)
            priority_linkage = _safe_float(top_priority.get(cid), avg_priority)
            weight = _clamp01(0.5 * similarity + 0.3 * strength_gain + 0.2 * priority_linkage)
            key = (cid, law_id)
            if key in edge_keys:
                continue
            edge_keys.add(key)
            edges.append(
                {
                    "source": cid,
                    "target": law_id,
                    "relation": "supports",
                    "weight": round(weight, 4),
                    "similarity": round(similarity, 4),
                    "strength_gain": round(strength_gain, 4),
                    "priority_linkage": round(priority_linkage, 4),
                }
            )

    # Merge starmap concept-concept edges
    for e in starmap.get("edges", []) if isinstance(starmap.get("edges"), list) else []:
        if not isinstance(e, dict):
            continue
        s = str(e.get("source", "")).strip()
        t = str(e.get("target", "")).strip()
        if not s or not t:
            continue
        key = (s, t)
        if key in edge_keys:
            continue
        edge_keys.add(key)
        edges.append(
            {
                "source": s,
                "target": t,
                "relation": "similar",
                "weight": round(_safe_float(e.get("weight"), 0.0), 4),
            }
        )

    # Degree map for critical node analysis
    degree: Dict[str, int] = {}
    for e in edges:
        degree[e["source"]] = degree.get(e["source"], 0) + 1
        degree[e["target"]] = degree.get(e["target"], 0) + 1

    low_adoption_count = 0
    for n in nodes:
        if n.get("type") == "law" and _safe_float(n.get("adoption_rate"), 0.0) < 0.25:
            low_adoption_count += 1
    low_adoption_ratio = low_adoption_count / max(1.0, total_laws)
    tension = _clamp01(decline_ratio + low_adoption_ratio)

    edge_avg = sum(_safe_float(e.get("weight"), 0.0) for e in edges) / max(1.0, len(edges))
    cohesion = _clamp01(edge_avg * max(0.1, growing_law_ratio))

    stability_score = _safe_float(
        ci_data.get("metrics", {}).get("stability") if isinstance(ci_data.get("metrics"), dict) else None,
        0.6 * constraint_out + 0.4 * (1.0 - delta_out),
    )
    cluster_diversity = _safe_float(
        starmap_summary.get("cluster_diversity"),
        _clamp01(len([k for k, v in status_counts_meta.items() if _safe_float(v, 0.0) > 0]) / 5.0),
    )
    entropy = _clamp01(cluster_diversity * (1.0 - _clamp01(stability_score)))

    if nodes:
        center_signal = sum(_safe_float(n.get("weights", {}).get("signal"), 0.0) for n in nodes) / len(nodes)
        center_constraint = sum(_safe_float(n.get("weights", {}).get("constraint"), 0.0) for n in nodes) / len(nodes)
        center_delta = sum(_safe_float(n.get("weights", {}).get("delta"), 0.0) for n in nodes) / len(nodes)
    else:
        center_signal = center_constraint = center_delta = 0.0

    critical_nodes: List[str] = []
    for n in nodes:
        nid = str(n.get("id", ""))
        n_strength = _safe_float(n.get("strength"), 0.0)
        n_repair = _safe_float(n.get("flow", {}).get("repair"), 0.0)
        node_deg = degree.get(nid, 0)
        is_decline_law = n.get("type") == "law" and str(n.get("drift", "")).upper() == "DECLINE"
        if (n_strength < 0.4 and n_repair > 0.5) or node_deg == 0 or is_decline_law:
            critical_nodes.append(nid)
    critical_nodes = critical_nodes[:20]

    return {
        "nodes": nodes,
        "edges": edges,
        "lattice_metrics": {
            "tension": round(tension, 4),
            "entropy": round(entropy, 4),
            "cohesion": round(cohesion, 4),
            "critical_nodes": critical_nodes,
            "center_of_mass": {
                "signal": round(center_signal, 4),
                "constraint": round(center_constraint, 4),
                "delta": round(center_delta, 4),
            },
            "counts": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "concept_count": sum(1 for n in nodes if n.get("type") == "concept"),
                "law_count": sum(1 for n in nodes if n.get("type") == "law"),
            },
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _write_graph_csv(path: Path, edges: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "relation", "weight"])
        for e in edges:
            w.writerow(
                [
                    str(e.get("source", "")),
                    str(e.get("target", "")),
                    str(e.get("relation", "")),
                    f"{_safe_float(e.get('weight'), 0.0):.4f}",
                ]
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Lattice.")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--concept-starmap-summary-json", default="no_stall/research/concept_starmap_summary.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-law-strength-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--insight-priority-summary-json", default="no_stall/research/insight_priority_summary.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--output-graph-csv", default="no_stall/research/civilization_lattice_graph.csv")
    args = parser.parse_args()

    starmap = _read_json(Path(args.concept_starmap_json))
    starmap_summary = _read_json(Path(args.concept_starmap_summary_json))
    drift_summary = _read_json(Path(args.law_drift_summary_json))
    strength_rows = _read_jsonl(Path(args.insight_law_strength_jsonl))
    priority_summary = _read_json(Path(args.insight_priority_summary_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    ci_data = _read_json(Path(args.civilization_index_json))

    lattice = build_lattice(
        starmap=starmap,
        starmap_summary=starmap_summary,
        drift_summary=drift_summary,
        strength_rows=strength_rows,
        priority_summary=priority_summary,
        steering=steering,
        flow_profile=flow_profile,
        ci_data=ci_data,
    )

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(lattice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_graph_csv(Path(args.output_graph_csv), lattice.get("edges", []))

    print(f"civilization_lattice_json={out_json}")
    print(f"civilization_lattice_node_count={len(lattice.get('nodes', []))}")
    print(f"civilization_lattice_edge_count={len(lattice.get('edges', []))}")


if __name__ == "__main__":
    main()
