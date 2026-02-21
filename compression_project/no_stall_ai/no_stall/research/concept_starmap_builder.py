"""Build Concept StarMap graph from insight concepts and law drift state."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


COLOR_BY_STATUS = {
    "GROWING": "#52ff78",
    "STABLE": "#c0f25a",
    "DECLINE": "#ffb347",
    "RETIRED": "#ff6b6b",
    "UNLINKED": "#8899aa",
}

STATUS_PRIORITY = {
    "GROWING": 4,
    "STABLE": 3,
    "DECLINE": 2,
    "RETIRED": 1,
    "UNLINKED": 0,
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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _tokenize(text: str) -> List[str]:
    parts = [p.strip().lower() for p in text.replace("、", " ").replace(",", " ").split()]
    return [p for p in parts if p]


def _concept_id(signal: str, constraint: Dict[str, Any]) -> str:
    s = f"{signal}|{json.dumps(constraint, ensure_ascii=False, sort_keys=True)}"
    return f"insight_concept_{hashlib.sha1(s.encode('utf-8')).hexdigest()[:12]}"


def _signal_similarity(a: str, b: str) -> float:
    a = (a or "").strip().lower()
    b = (b or "").strip().lower()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a) or a.endswith(b) or b.endswith(a):
        return 0.6
    ta = set(_tokenize(a))
    tb = set(_tokenize(b))
    if not ta or not tb:
        return 0.0
    overlap = len(ta & tb) / max(len(ta), len(tb))
    if overlap > 0:
        return max(0.3, overlap)
    return 0.0


def _constraint_similarity(c1: Dict[str, Any], c2: Dict[str, Any]) -> float:
    if not c1 and not c2:
        return 1.0
    keys = set(c1.keys()) | set(c2.keys())
    if not keys:
        return 0.0
    matches = 0.0
    for k in keys:
        v1 = c1.get(k, None)
        v2 = c2.get(k, None)
        if v1 == v2:
            matches += 1.0
    return matches / len(keys)


def _delta_similarity(d1: float, d2: float) -> float:
    return max(0.0, 1.0 - abs(d1 - d2))


def _best_status(statuses: List[str]) -> str:
    if not statuses:
        return "UNLINKED"
    best = "UNLINKED"
    for s in statuses:
        s2 = s if s in STATUS_PRIORITY else "UNLINKED"
        if STATUS_PRIORITY[s2] > STATUS_PRIORITY[best]:
            best = s2
    return best


def _cluster_id(status: str, category: str) -> str:
    return f"{status}:{category or 'unknown'}"


def build_starmap(
    concepts: List[Dict[str, Any]],
    drift_summary: Dict[str, Any],
    strength_rows: List[Dict[str, Any]],
    edge_threshold: float,
) -> Dict[str, Any]:
    drift_laws = drift_summary.get("laws", {}) if isinstance(drift_summary.get("laws"), dict) else {}

    concept_laws: Dict[str, List[str]] = {}
    for row in strength_rows:
        law_id = str(row.get("law_id", "")).strip()
        trace = row.get("trace", {}) if isinstance(row.get("trace"), dict) else {}
        signal = str(trace.get("signal", "")).strip()
        constraint = trace.get("constraint", {}) if isinstance(trace.get("constraint"), dict) else {}
        if not law_id or not signal:
            continue
        cid = _concept_id(signal, constraint)
        concept_laws.setdefault(cid, []).append(law_id)

    nodes: List[Dict[str, Any]] = []
    for c in concepts:
        cid = str(c.get("id", "")).strip()
        if not cid:
            continue
        linked = sorted(set(concept_laws.get(cid, [])))
        linked_statuses: List[str] = []
        for law_id in linked:
            law = drift_laws.get(law_id, {})
            linked_statuses.append(str(law.get("current_status", "UNLINKED")))
        status = _best_status(linked_statuses)
        color = COLOR_BY_STATUS.get(status, COLOR_BY_STATUS["UNLINKED"])
        nodes.append(
            {
                "id": cid,
                "signal": str(c.get("signal", "")),
                "constraint": c.get("constraint", {}) if isinstance(c.get("constraint"), dict) else {},
                "density": int(_safe_float(c.get("density"), 0.0)),
                "avg_delta": round(_safe_float(c.get("avg_delta"), 0.0), 6),
                "category": str(c.get("category", "")),
                "view": str(c.get("view", "")),
                "laws_linked": linked,
                "status": status,
                "color": color,
                "cluster_id": _cluster_id(status, str(c.get("category", ""))),
            }
        )

    edges: List[Dict[str, Any]] = []
    sim_sum = 0.0
    sim_count = 0
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a = nodes[i]
            b = nodes[j]
            s_sig = _signal_similarity(str(a.get("signal", "")), str(b.get("signal", "")))
            s_con = _constraint_similarity(
                a.get("constraint", {}) if isinstance(a.get("constraint"), dict) else {},
                b.get("constraint", {}) if isinstance(b.get("constraint"), dict) else {},
            )
            s_del = _delta_similarity(_safe_float(a.get("avg_delta"), 0.0), _safe_float(b.get("avg_delta"), 0.0))
            sim = 0.5 * s_sig + 0.3 * s_con + 0.2 * s_del
            sim_sum += sim
            sim_count += 1
            if sim >= edge_threshold:
                edges.append(
                    {
                        "source": a["id"],
                        "target": b["id"],
                        "weight": round(sim, 6),
                        "signal_similarity": round(s_sig, 6),
                        "constraint_similarity": round(s_con, 6),
                        "delta_similarity": round(s_del, 6),
                    }
                )

    status_counts = {"GROWING": 0, "STABLE": 0, "DECLINE": 0, "RETIRED": 0, "UNLINKED": 0}
    for n in nodes:
        status = str(n.get("status", "UNLINKED"))
        status_counts[status] = status_counts.get(status, 0) + 1

    cluster_counts: Dict[str, int] = {}
    for n in nodes:
        key = str(n.get("cluster_id", "UNLINKED:unknown"))
        cluster_counts[key] = cluster_counts.get(key, 0) + 1

    avg_similarity = sim_sum / sim_count if sim_count > 0 else 0.0
    return {
        "nodes": nodes,
        "edges": edges,
        "meta": {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "concept_count": len(nodes),
            "edge_count": len(edges),
            "edge_threshold": edge_threshold,
            "avg_similarity": round(avg_similarity, 6),
            "status_counts": status_counts,
            "cluster_counts": cluster_counts,
        },
    }


def _write_graph_csv(path: Path, edges: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "target", "weight", "signal_similarity", "constraint_similarity", "delta_similarity"])
        for e in edges:
            writer.writerow(
                [
                    e.get("source", ""),
                    e.get("target", ""),
                    e.get("weight", 0.0),
                    e.get("signal_similarity", 0.0),
                    e.get("constraint_similarity", 0.0),
                    e.get("delta_similarity", 0.0),
                ]
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Concept StarMap graph data.")
    parser.add_argument("--concept-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--law-drift-summary", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--strength-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--output-graph-csv", default="no_stall/research/concept_starmap_graph.csv")
    parser.add_argument("--edge-threshold", type=float, default=0.45)
    args = parser.parse_args()

    concepts = _read_jsonl(Path(args.concept_jsonl))
    drift_summary = _read_json(Path(args.law_drift_summary))
    strength_rows = _read_jsonl(Path(args.strength_jsonl))
    starmap = build_starmap(concepts, drift_summary, strength_rows, float(args.edge_threshold))

    out_json = Path(args.output_json)
    out_csv = Path(args.output_graph_csv)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(starmap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_graph_csv(out_csv, starmap.get("edges", []))

    print(f"concept_starmap_json={out_json}")
    print(f"concept_starmap_graph_csv={out_csv}")
    print(f"concept_count={starmap.get('meta', {}).get('concept_count', 0)}")
    print(f"edge_count={starmap.get('meta', {}).get('edge_count', 0)}")


if __name__ == "__main__":
    main()
