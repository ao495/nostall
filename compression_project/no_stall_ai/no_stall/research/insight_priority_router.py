"""Compute insight priority scores from StarMap, drift, and strength signals."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


STATUS_SCORE = {
    "GROWING": 1.0,
    "STABLE": 0.7,
    "UNLINKED": 0.5,
    "DECLINE": 0.3,
    "RETIRED": 0.1,
}


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def _concept_id(signal: str, constraint: Dict[str, Any]) -> str:
    import hashlib

    s = f"{signal}|{json.dumps(constraint, ensure_ascii=False, sort_keys=True)}"
    return f"insight_concept_{hashlib.sha1(s.encode('utf-8')).hexdigest()[:12]}"


def _build_maps(
    starmap: Dict[str, Any],
    drift_summary: Dict[str, Any],
    strength_rows: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, float], Dict[str, List[float]]]:
    nodes = starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else []
    edges = starmap.get("edges", []) if isinstance(starmap.get("edges"), list) else []
    drift_laws = drift_summary.get("laws", {}) if isinstance(drift_summary.get("laws"), dict) else {}

    node_map: Dict[str, Dict[str, Any]] = {str(n.get("id", "")): n for n in nodes}
    law_map: Dict[str, Dict[str, Any]] = drift_laws

    max_edge_by_concept: Dict[str, float] = {}
    for edge in edges:
        s = str(edge.get("source", ""))
        t = str(edge.get("target", ""))
        w = _safe_float(edge.get("weight"), 0.0)
        if s:
            max_edge_by_concept[s] = max(max_edge_by_concept.get(s, 0.0), w)
        if t:
            max_edge_by_concept[t] = max(max_edge_by_concept.get(t, 0.0), w)

    # concept -> list of growth potential per linked law
    law_growth_map: Dict[str, List[float]] = {}
    for row in strength_rows:
        law_id = str(row.get("law_id", "")).strip()
        trace = row.get("trace", {}) if isinstance(row.get("trace"), dict) else {}
        signal = str(trace.get("signal", "")).strip()
        constraint = trace.get("constraint", {}) if isinstance(trace.get("constraint"), dict) else {}
        if not law_id or not signal:
            continue
        cid = _concept_id(signal, constraint)

        # Inference: initial strength baseline is 0.40 (MEDIUM threshold boundary).
        # Growth potential is positive lift above that baseline plus small adoption bonus.
        strength = _safe_float(row.get("strength"), 0.0)
        law_meta = law_map.get(law_id, {}) if isinstance(law_map.get(law_id), dict) else {}
        adoption = _safe_float(law_meta.get("current_adoption_rate"), 0.0)
        potential = max(0.0, (strength - 0.40)) + 0.20 * _clamp01(adoption)
        law_growth_map.setdefault(cid, []).append(_clamp01(potential))

    return node_map, law_map, max_edge_by_concept, law_growth_map


def _stability_adjustment(concept_status: str) -> float:
    if concept_status == "RETIRED":
        return -0.2
    if concept_status == "DECLINE":
        return -0.1
    return 0.0


def _reason_text(status: str, law_growth: float, novelty: float, stability: float) -> str:
    parts: List[str] = []
    if status in {"GROWING", "STABLE"}:
        parts.append(f"{status} cluster")
    elif status in {"DECLINE", "RETIRED"}:
        parts.append(f"{status} cluster (suppressed)")
    else:
        parts.append("unlinked cluster")

    if law_growth >= 0.6:
        parts.append("linked law shows strong growth potential")
    elif law_growth >= 0.3:
        parts.append("linked law has moderate growth potential")
    else:
        parts.append("linked law growth is limited")

    if novelty >= 0.7:
        parts.append("high novelty")
    elif novelty <= 0.3:
        parts.append("low novelty")

    if stability < 0:
        parts.append("stability penalty applied")
    return ". ".join(parts) + "."


def route_priorities(
    concepts: List[Dict[str, Any]],
    starmap: Dict[str, Any],
    drift_summary: Dict[str, Any],
    strength_rows: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    node_map, _, max_edge_by_concept, law_growth_map = _build_maps(starmap, drift_summary, strength_rows)

    ranked: List[Dict[str, Any]] = []
    cluster_scores_sum: Dict[str, float] = {}
    cluster_counts: Dict[str, int] = {}

    for concept in concepts:
        concept_id = str(concept.get("id", "")).strip()
        if not concept_id:
            continue

        node = node_map.get(concept_id, {})
        concept_status = str(node.get("status", "UNLINKED"))
        cluster_id = str(node.get("cluster_id", "UNLINKED:unknown"))
        cluster_growth = STATUS_SCORE.get(concept_status, STATUS_SCORE["UNLINKED"])

        growth_values = law_growth_map.get(concept_id, [])
        law_growth = sum(growth_values) / len(growth_values) if growth_values else 0.0
        law_growth = _clamp01(law_growth)

        max_similarity = _clamp01(max_edge_by_concept.get(concept_id, 0.0))
        novelty = _clamp01(1.0 - max_similarity)
        stability = _stability_adjustment(concept_status)

        priority = (
            0.40 * cluster_growth
            + 0.30 * law_growth
            + 0.20 * novelty
            + 0.10 * stability
        )
        priority = _clamp01(priority)

        seeds = concept.get("seeds", []) if isinstance(concept.get("seeds"), list) else []
        if not seeds:
            seeds = [{}]

        for idx, seed in enumerate(seeds):
            insight_id = str(seed.get("seed_id", "")).strip()
            if not insight_id:
                insight_id = f"{concept_id}:{idx+1}"
            ranked.append(
                {
                    "insight_id": insight_id,
                    "concept": concept_id,
                    "cluster_id": cluster_id,
                    "signal": str(concept.get("signal", "")),
                    "priority": round(priority, 6),
                    "scores": {
                        "cluster_growth": round(cluster_growth, 6),
                        "law_growth": round(law_growth, 6),
                        "novelty": round(novelty, 6),
                        "stability": round(stability, 6),
                    },
                    "status": concept_status,
                    "reason": _reason_text(concept_status, law_growth, novelty, stability),
                }
            )

        cluster_scores_sum[cluster_id] = cluster_scores_sum.get(cluster_id, 0.0) + priority
        cluster_counts[cluster_id] = cluster_counts.get(cluster_id, 0) + 1

    ranked.sort(key=lambda x: _safe_float(x.get("priority"), 0.0), reverse=True)

    concept_clusters: Dict[str, float] = {}
    for cluster_id, total in cluster_scores_sum.items():
        cnt = max(1, cluster_counts.get(cluster_id, 1))
        concept_clusters[cluster_id] = round(total / cnt, 6)

    aggregate = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "input_counts": {
            "concepts": len(concepts),
            "starmap_nodes": len(starmap.get("nodes", [])) if isinstance(starmap.get("nodes"), list) else 0,
            "strength_rows": len(strength_rows),
        },
        "concept_clusters": dict(sorted(concept_clusters.items(), key=lambda x: x[1], reverse=True)),
        "top_insights": ranked[:20],
    }
    return aggregate, ranked


def main() -> None:
    parser = argparse.ArgumentParser(description="Route insight priorities from research signals.")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-law-strength-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--insight-concepts-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/insight_priority.json")
    parser.add_argument("--output-ranked-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    args = parser.parse_args()

    starmap = _read_json(Path(args.concept_starmap_json))
    drift = _read_json(Path(args.law_drift_summary_json))
    strength_rows = _read_jsonl(Path(args.insight_law_strength_jsonl))
    concepts = _read_jsonl(Path(args.insight_concepts_jsonl))
    aggregate, ranked = route_priorities(concepts, starmap, drift, strength_rows)

    out_json = Path(args.output_json)
    out_jsonl = Path(args.output_ranked_jsonl)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(aggregate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with out_jsonl.open("w", encoding="utf-8") as f:
        for row in ranked:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"insight_priority_json={out_json}")
    print(f"insight_priority_ranked_jsonl={out_jsonl}")
    print(f"count={len(ranked)}")


if __name__ == "__main__":
    main()
