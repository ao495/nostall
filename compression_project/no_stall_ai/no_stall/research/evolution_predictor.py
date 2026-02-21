"""Read-only predictor for law lineage survival and longevity."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _sigmoid(x: float) -> float:
    # Numerically stable enough for small-scale predictor inputs.
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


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
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _normalize(value: float, max_value: float) -> float:
    if max_value <= 0:
        return 0.0
    return max(0.0, min(1.0, value / max_value))


def _collect_tree(tree_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    if tree_path.suffix.lower() == ".json":
        payload = _read_json(tree_path)
        nodes = payload.get("nodes", [])
        edges = payload.get("edges", [])
        events = payload.get("events", [])
        if not isinstance(nodes, list):
            nodes = []
        if not isinstance(edges, list):
            edges = []
        if not isinstance(events, list):
            events = []
        return nodes, edges, events

    # JSONL fallback: treat all rows as events and infer minimal law nodes.
    events = _read_jsonl(tree_path)
    law_ids: set[str] = set()
    for e in events:
        if str(e.get("event", "")) == "hyper_law_candidate":
            lid = str(e.get("law_id", ""))
            if lid:
                law_ids.add(lid)
    nodes = [{"id": lid, "label": lid, "kind": "law_hyper", "state": "candidate"} for lid in sorted(law_ids)]
    return nodes, [], events


def _related_birth_time(node_id: str, events: List[Dict[str, Any]]) -> datetime | None:
    candidates: List[datetime] = []
    for e in events:
        ev = str(e.get("event", ""))
        ts = _parse_iso(e.get("timestamp"))
        if ts is None:
            continue
        if ev == "hyper_law_candidate" and str(e.get("law_id", "")) == node_id:
            candidates.append(ts)
        if ev == "law_retire":
            law_file = str(e.get("law_file", ""))
            if law_file and node_id.endswith(Path(law_file).stem):
                candidates.append(ts)
    if candidates:
        return min(candidates)
    return None


def _related_retire_count(node_id: str, events: List[Dict[str, Any]]) -> int:
    count = 0
    for e in events:
        if str(e.get("event", "")) != "law_retire":
            continue
        law_file = str(e.get("law_file", ""))
        if not law_file:
            continue
        stem = Path(law_file).stem
        if node_id.endswith(stem) or node_id.endswith(Path(law_file).name):
            count += 1
    return count


def _descendant_count(node_id: str, edges: List[Dict[str, Any]]) -> int:
    # For this phase we use immediate graph degree as a stable proxy.
    out_count = 0
    in_count = 0
    for e in edges:
        if str(e.get("source", "")) == node_id:
            out_count += 1
        if str(e.get("target", "")) == node_id:
            in_count += 1
    return out_count + in_count


def _growth_rate(descendants: int, age_days: float) -> float:
    if age_days <= 0.0:
        return 0.0
    return descendants / age_days


def _extract_global_maturity(lifecycle_payload: Dict[str, Any]) -> Tuple[float, float]:
    maturity = lifecycle_payload.get("maturity", {}) if isinstance(lifecycle_payload.get("maturity"), dict) else {}
    maturity_score = _safe_float(maturity.get("maturity_score"), 0.0)
    regression_rate = _safe_float(maturity.get("regression_rate"), 0.0)
    return maturity_score, regression_rate


def predict(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    lifecycle_payload: Dict[str, Any],
    w1: float,
    w2: float,
    w3: float,
    w4: float,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    now = datetime.now(timezone.utc)
    maturity_score, regression_rate = _extract_global_maturity(lifecycle_payload)
    law_nodes = [n for n in nodes if str(n.get("kind", "")).startswith("law")]
    if not law_nodes:
        law_nodes = nodes

    raw: List[Dict[str, Any]] = []
    ages: List[float] = []
    descendants_list: List[int] = []
    longevity_list: List[float] = []

    # First pass: extract lineage primitives.
    for node in law_nodes:
        node_id = str(node.get("id", ""))
        if not node_id:
            continue
        birth = _related_birth_time(node_id, events)
        age_days = max(0.0, (now - birth).total_seconds() / 86400.0) if birth else 0.0
        descendants = _descendant_count(node_id, edges)
        retire_count = _related_retire_count(node_id, events)
        g_rate = _growth_rate(descendants, age_days)
        mean_lifespan = age_days if age_days > 0.0 else 1.0
        longevity = mean_lifespan * (1.0 + g_rate)
        raw.append(
            {
                "node_id": node_id,
                "label": str(node.get("label", node_id)),
                "kind": str(node.get("kind", "")),
                "state": str(node.get("state", "")),
                "age_days": age_days,
                "branching_factor": descendants,
                "retire_count": retire_count,
                "growth_rate": g_rate,
                "lineage_longevity_raw": longevity,
            }
        )
        ages.append(age_days)
        descendants_list.append(descendants)
        longevity_list.append(longevity)

    max_age = max(ages) if ages else 0.0
    max_desc = float(max(descendants_list)) if descendants_list else 0.0
    max_longevity = max(longevity_list) if longevity_list else 0.0

    # Second pass: normalize and score.
    scored: List[Dict[str, Any]] = []
    for row in raw:
        age_norm = _normalize(_safe_float(row.get("age_days"), 0.0), max_age)
        branch_norm = _normalize(_safe_float(row.get("branching_factor"), 0.0), max_desc)
        longevity_norm = _normalize(_safe_float(row.get("lineage_longevity_raw"), 0.0), max_longevity)
        retire_rate = _normalize(_safe_float(row.get("retire_count"), 0.0), 5.0)

        survival_logit = (
            (w1 * age_norm)
            + (w2 * branch_norm)
            + (w3 * maturity_score)
            - (w4 * regression_rate)
            - (0.2 * retire_rate)
        )
        survival_probability = _sigmoid(survival_logit)
        lineage_score = (0.5 * survival_probability) + (0.5 * longevity_norm)

        scored.append(
            {
                "timestamp": _iso_now(),
                "node_id": row["node_id"],
                "label": row["label"],
                "kind": row["kind"],
                "state": row["state"],
                "age_days": round(_safe_float(row.get("age_days"), 0.0), 6),
                "branching_factor": int(_safe_float(row.get("branching_factor"), 0.0)),
                "retire_count": int(_safe_float(row.get("retire_count"), 0.0)),
                "growth_rate": round(_safe_float(row.get("growth_rate"), 0.0), 6),
                "lineage_longevity": round(_safe_float(row.get("lineage_longevity_raw"), 0.0), 6),
                "survival_probability": round(survival_probability, 6),
                "lineage_score": round(lineage_score, 6),
                "features": {
                    "age_norm": round(age_norm, 6),
                    "branching_norm": round(branch_norm, 6),
                    "longevity_norm": round(longevity_norm, 6),
                    "maturity_score": round(maturity_score, 6),
                    "regression_rate": round(regression_rate, 6),
                },
            }
        )

    scored.sort(key=lambda x: _safe_float(x.get("lineage_score"), 0.0), reverse=True)
    summary = {
        "generated_utc": _iso_now(),
        "input_counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "events": len(events),
            "law_nodes": len(raw),
        },
        "weights": {"w1_age": w1, "w2_branching": w2, "w3_maturity": w3, "w4_regression": w4},
        "global_context": {
            "maturity_score": round(maturity_score, 6),
            "regression_rate": round(regression_rate, 6),
        },
        "top_lineages": scored[:10],
    }
    return summary, scored


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute read-only lineage predictor scores.")
    parser.add_argument("--tree", default="no_stall/research/evolution_tree_summary.json")
    parser.add_argument("--units", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--lifecycle", default="no_stall/research/law_lifecycle_data.json")
    parser.add_argument("--out-jsonl", default="no_stall/research/evolution_predictor_scores.jsonl")
    parser.add_argument("--summary", default="no_stall/research/evolution_predictor_summary.json")
    parser.add_argument("--w1", type=float, default=0.3)
    parser.add_argument("--w2", type=float, default=0.3)
    parser.add_argument("--w3", type=float, default=0.3)
    parser.add_argument("--w4", type=float, default=0.2)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    tree_path = Path(args.tree)
    units_path = Path(args.units)
    lifecycle_path = Path(args.lifecycle)
    # units are loaded for forward compatibility; current predictor uses tree/lifecycle only.
    _ = _read_jsonl(units_path)
    lifecycle_payload = _read_json(lifecycle_path)
    nodes, edges, events = _collect_tree(tree_path)
    summary, scored = predict(
        nodes=nodes,
        edges=edges,
        events=events,
        lifecycle_payload=lifecycle_payload,
        w1=float(args.w1),
        w2=float(args.w2),
        w3=float(args.w3),
        w4=float(args.w4),
    )

    out_summary = Path(args.summary)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_jsonl = Path(args.out_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("a", encoding="utf-8") as f:
        for row in scored:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"predictor_summary={out_summary}")
    print(f"predictor_scores={out_jsonl}")
    print(f"law_nodes_scored={len(scored)}")


if __name__ == "__main__":
    main()
