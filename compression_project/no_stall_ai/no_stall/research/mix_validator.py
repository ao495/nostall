"""Evaluate pairwise compatibility of ConceptUnit entries."""

from __future__ import annotations

import argparse
import json
import math
import re
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Tuple


DEFAULT_WEIGHTS = {
    "domain": 1.0,
    "requires": 1.2,
    "excludes": 1.2,
    "boundary": 0.8,
    "causal": 1.5,
    "grounding": 0.7,
    "confidence": 0.9,
    "history": 0.1,
    "link": 0.05,
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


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


def _constraints(unit: Dict[str, Any]) -> Dict[str, Any]:
    return unit.get("constraints", {}) if isinstance(unit.get("constraints"), dict) else {}


def _arr_str(v: Any) -> List[str]:
    if not isinstance(v, list):
        return []
    out: List[str] = []
    for x in v:
        if isinstance(x, str):
            s = x.strip()
            if s:
                out.append(s)
    return out


def evaluate_domain(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    da = set(_arr_str(_constraints(unit_a).get("domain")))
    db = set(_arr_str(_constraints(unit_b).get("domain")))
    if not da and not db:
        return 0.5, {"intersection": [], "union_size": 0}
    if not da or not db:
        return 0.4, {"intersection": [], "union_size": len(da | db)}
    inter = da & db
    union = da | db
    score = len(inter) / max(1, len(union))
    return score, {"intersection": sorted(inter), "union_size": len(union)}


def evaluate_requirements(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    req_a = set(_arr_str(_constraints(unit_a).get("requires")))
    req_b = set(_arr_str(_constraints(unit_b).get("requires")))
    ex_a = set(_arr_str(_constraints(unit_a).get("excludes")))
    ex_b = set(_arr_str(_constraints(unit_b).get("excludes")))

    contradictions = sorted((req_a & ex_b) | (req_b & ex_a))
    if contradictions:
        return 0.0, {"contradictions": contradictions}
    if not req_a and not req_b:
        return 0.7, {"contradictions": []}
    overlap = len(req_a & req_b)
    denom = max(1, len(req_a | req_b))
    return 0.6 + (0.4 * overlap / denom), {"contradictions": []}


def evaluate_excludes(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    ex_a = set(_arr_str(_constraints(unit_a).get("excludes")))
    ex_b = set(_arr_str(_constraints(unit_b).get("excludes")))
    req_a = set(_arr_str(_constraints(unit_a).get("requires")))
    req_b = set(_arr_str(_constraints(unit_b).get("requires")))
    contradictions = sorted((ex_a & req_b) | (ex_b & req_a))
    if contradictions:
        return 0.0, {"contradictions": contradictions}
    if not ex_a and not ex_b:
        return 0.8, {"contradictions": []}
    overlap = len(ex_a & ex_b)
    denom = max(1, len(ex_a | ex_b))
    return 0.6 + (0.4 * overlap / denom), {"contradictions": []}


BOUNDARY_RE = re.compile(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*(<=|>=|<|>|=)\s*(-?\d+(?:\.\d+)?)")


def _parse_boundary(boundary: str) -> Dict[str, Dict[str, float]]:
    parsed: Dict[str, Dict[str, float]] = {}
    for key, op, raw_v in BOUNDARY_RE.findall(boundary or ""):
        val = _safe_float(raw_v, 0.0)
        bucket = parsed.setdefault(key, {})
        if op in (">=", ">"):
            current = bucket.get("min")
            bucket["min"] = val if current is None else max(current, val)
        elif op in ("<=", "<"):
            current = bucket.get("max")
            bucket["max"] = val if current is None else min(current, val)
        else:
            bucket["min"] = val
            bucket["max"] = val
    return parsed


def evaluate_boundary(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    ba = _parse_boundary(str(_constraints(unit_a).get("boundary", "")))
    bb = _parse_boundary(str(_constraints(unit_b).get("boundary", "")))
    if not ba and not bb:
        return 0.6, {"conflicts": [], "intersection": {}}

    conflicts: List[str] = []
    intersection: Dict[str, Dict[str, float]] = {}
    keys = set(ba.keys()) | set(bb.keys())
    for k in keys:
        amin, amax = ba.get(k, {}).get("min"), ba.get(k, {}).get("max")
        bmin, bmax = bb.get(k, {}).get("min"), bb.get(k, {}).get("max")
        lo_vals = [x for x in [amin, bmin] if x is not None]
        hi_vals = [x for x in [amax, bmax] if x is not None]
        lo = max(lo_vals) if lo_vals else None
        hi = min(hi_vals) if hi_vals else None
        if lo is not None and hi is not None and lo > hi:
            conflicts.append(k)
            continue
        intersection[k] = {}
        if lo is not None:
            intersection[k]["min"] = lo
        if hi is not None:
            intersection[k]["max"] = hi
    if conflicts:
        return 0.0, {"conflicts": conflicts, "intersection": intersection}
    coverage = len(intersection) / max(1, len(keys))
    return 0.5 + (0.5 * coverage), {"conflicts": [], "intersection": intersection}


def _causal_polarity(text: str) -> int:
    t = text.lower()
    pos = any(k in t for k in ["increase", "improve", "decrease rollback", "stabil"])
    neg = any(k in t for k in ["decrease quality", "regress", "unstable", "increase rollback"])
    if pos and not neg:
        return 1
    if neg and not pos:
        return -1
    return 0


def evaluate_causal(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    if unit_a.get("view") != "causal" and unit_b.get("view") != "causal":
        return 0.5, {"alignment": "neutral"}
    sa = unit_a.get("concept", {}).get("summary", "")
    sb = unit_b.get("concept", {}).get("summary", "")
    pa = _causal_polarity(str(sa))
    pb = _causal_polarity(str(sb))
    if pa == 0 or pb == 0:
        return 0.5, {"alignment": "unknown"}
    if pa == pb:
        return 1.0, {"alignment": "aligned"}
    return 0.0, {"alignment": "reversed"}


def evaluate_grounding(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    va = unit_a.get("view")
    vb = unit_b.get("view")
    s_a = int(_safe_float(unit_a.get("evidence", {}).get("samples"), 0.0))
    s_b = int(_safe_float(unit_b.get("evidence", {}).get("samples"), 0.0))
    base = min(1.0, math.log2(1 + max(0, s_a) + max(0, s_b)) / 6.0)
    if "phenomenon" in {va, vb}:
        return 0.6 + 0.4 * base, {"phenomenon_grounded": True}
    return 0.4 + 0.6 * base, {"phenomenon_grounded": False}


def evaluate_confidence(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    ca = max(0.0, min(1.0, _safe_float(unit_a.get("confidence"), 0.0)))
    cb = max(0.0, min(1.0, _safe_float(unit_b.get("confidence"), 0.0)))
    return math.sqrt(ca * cb), {"confidence_a": ca, "confidence_b": cb}


def evaluate_history_alignment(unit_a: Dict[str, Any], unit_b: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    src_a = set(_arr_str(unit_a.get("constraint_sources")))
    src_b = set(_arr_str(unit_b.get("constraint_sources")))
    if not src_a and not src_b:
        return 0.5, {"overlap": [], "source_a": 0, "source_b": 0}
    if not src_a or not src_b:
        return 0.2, {"overlap": [], "source_a": len(src_a), "source_b": len(src_b)}
    inter = src_a & src_b
    score = len(inter) / max(1.0, math.sqrt(len(src_a) * len(src_b)))
    return score, {"overlap": sorted(inter), "source_a": len(src_a), "source_b": len(src_b)}


def _arr_any(v: Any) -> List[Any]:
    if not isinstance(v, list):
        return []
    return list(v)


def _extract_link_from(link_obj: Any) -> str:
    if isinstance(link_obj, dict):
        return str(link_obj.get("from", "")).strip()
    return ""


def evaluate_constraint_link_consistency(
    unit_a: Dict[str, Any], unit_b: Dict[str, Any]
) -> Tuple[float, Dict[str, Any]]:
    links_a = _constraints(unit_a).get("links", {})
    links_b = _constraints(unit_b).get("links", {})
    if not isinstance(links_a, dict):
        links_a = {}
    if not isinstance(links_b, dict):
        links_b = {}
    buckets = ["domain", "requires", "excludes", "boundary"]
    per_bucket: Dict[str, float] = {}
    overlap_map: Dict[str, List[str]] = {}
    for bucket in buckets:
        la = set(_extract_link_from(x) for x in _arr_any(links_a.get(bucket)))
        lb = set(_extract_link_from(x) for x in _arr_any(links_b.get(bucket)))
        la.discard("")
        lb.discard("")
        if not la and not lb:
            per_bucket[bucket] = 0.6
            overlap_map[bucket] = []
            continue
        if not la or not lb:
            per_bucket[bucket] = 0.2
            overlap_map[bucket] = []
            continue
        inter = la & lb
        score = len(inter) / max(1, len(la | lb))
        per_bucket[bucket] = score
        overlap_map[bucket] = sorted(inter)
    avg_score = sum(per_bucket.values()) / max(1, len(per_bucket))
    return avg_score, {"per_bucket": per_bucket, "overlap": overlap_map}

def mix_score(parts: Dict[str, float], weights: Dict[str, float]) -> float:
    total_w = sum(weights.values())
    if total_w <= 0:
        return 0.0
    acc = 0.0
    for k, w in weights.items():
        acc += w * max(0.0, min(1.0, parts.get(k, 0.0)))
    return acc / total_w


def validate_pair(unit_a: Dict[str, Any], unit_b: Dict[str, Any], weights: Dict[str, float]) -> Dict[str, Any]:
    domain_s, domain_i = evaluate_domain(unit_a, unit_b)
    req_s, req_i = evaluate_requirements(unit_a, unit_b)
    ex_s, ex_i = evaluate_excludes(unit_a, unit_b)
    bnd_s, bnd_i = evaluate_boundary(unit_a, unit_b)
    causal_s, causal_i = evaluate_causal(unit_a, unit_b)
    grd_s, grd_i = evaluate_grounding(unit_a, unit_b)
    conf_s, conf_i = evaluate_confidence(unit_a, unit_b)
    hist_s, hist_i = evaluate_history_alignment(unit_a, unit_b)
    link_s, link_i = evaluate_constraint_link_consistency(unit_a, unit_b)

    parts = {
        "domain": domain_s,
        "requires": req_s,
        "excludes": ex_s,
        "boundary": bnd_s,
        "causal": causal_s,
        "grounding": grd_s,
        "confidence": conf_s,
        "history": hist_s,
        "link": link_s,
    }
    contradictions: List[str] = []
    contradictions.extend(req_i.get("contradictions", []))
    contradictions.extend(ex_i.get("contradictions", []))
    contradictions.extend(bnd_i.get("conflicts", []))
    if causal_i.get("alignment") == "reversed":
        contradictions.append("causal_direction_reversed")
    contradictions = sorted(set(contradictions))

    return {
        "unit_a": unit_a.get("id", ""),
        "unit_b": unit_b.get("id", ""),
        "mix_score": round(mix_score(parts, weights), 6),
        "intersection_domain": domain_i.get("intersection", []),
        "contradictions": contradictions,
        "alignment": {
            "domain": domain_i,
            "requirements": req_i,
            "excludes": ex_i,
            "boundary": bnd_i,
            "causal": causal_i,
            "grounding": grd_i,
            "confidence": conf_i,
            "history": hist_i,
            "link": link_i,
        },
        "components": {k: round(v, 6) for k, v in parts.items()},
    }


def validate_all_pairs(units: List[Dict[str, Any]], weights: Dict[str, float]) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for unit_a, unit_b in combinations(units, 2):
        results.append(validate_pair(unit_a, unit_b, weights))
    return sorted(results, key=lambda x: (x["mix_score"], -len(x["contradictions"])), reverse=True)


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate 2-way compatibility between ConceptUnit pairs.")
    parser.add_argument("--input", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--output-jsonl", default="no_stall/research/concept_mix_results.jsonl")
    parser.add_argument("--summary-out", default="no_stall/research/concept_mix_summary.json")
    parser.add_argument("--min-score", type=float, default=0.0, help="Filter threshold for result output")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    units = _read_jsonl(Path(args.input))
    results = validate_all_pairs(units, DEFAULT_WEIGHTS)
    filtered = [r for r in results if r.get("mix_score", 0.0) >= float(args.min_score)]
    _write_jsonl(Path(args.output_jsonl), filtered)

    contradiction_count = sum(1 for r in filtered if r.get("contradictions"))
    summary = {
        "input": args.input,
        "total_units": len(units),
        "total_pairs": max(0, (len(units) * (len(units) - 1)) // 2),
        "emitted_pairs": len(filtered),
        "min_score": float(args.min_score),
        "avg_mix_score": round(sum(r["mix_score"] for r in filtered) / max(1, len(filtered)), 6),
        "contradiction_pairs": contradiction_count,
        "top_pairs": filtered[:10],
        "weights": DEFAULT_WEIGHTS,
    }
    _write_json(Path(args.summary_out), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
