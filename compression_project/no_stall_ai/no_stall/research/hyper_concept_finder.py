"""Find 3-way aligned concept triads from mix validation outputs."""

from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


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
    c = unit.get("constraints", {})
    return c if isinstance(c, dict) else {}


def _arr(v: Any) -> List[str]:
    if not isinstance(v, list):
        return []
    out: List[str] = []
    for x in v:
        if isinstance(x, str):
            s = x.strip()
            if s:
                out.append(s)
    return out


def _parse_mix(rows: List[Dict[str, Any]]) -> Dict[Tuple[str, str], Dict[str, Any]]:
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in rows:
        a = str(row.get("unit_a", "")).strip()
        b = str(row.get("unit_b", "")).strip()
        if not a or not b:
            continue
        key = tuple(sorted([a, b]))
        out[key] = row
    return out


def _pair_score(mix_map: Dict[Tuple[str, str], Dict[str, Any]], a: str, b: str) -> float:
    key = tuple(sorted([a, b]))
    return _safe_float((mix_map.get(key) or {}).get("mix_score"), 0.0)


def _domain_alignment(units: List[Dict[str, Any]]) -> Tuple[float, List[str]]:
    domains = [set(_arr(_constraints(u).get("domain"))) for u in units]
    if not domains:
        return 0.0, []
    intersection = domains[0]
    union = domains[0].copy()
    for d in domains[1:]:
        intersection &= d
        union |= d
    if not union:
        return 0.5, []
    score = len(intersection) / max(1, len(union))
    return score, sorted(intersection)


def _requirements_conflict(units: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    req_all = [set(_arr(_constraints(u).get("requires"))) for u in units]
    ex_all = [set(_arr(_constraints(u).get("excludes"))) for u in units]
    conflicts: List[str] = []
    for i in range(len(units)):
        for j in range(len(units)):
            if i == j:
                continue
            conflicts.extend(sorted(req_all[i] & ex_all[j]))
    uniq = sorted(set(conflicts))
    return (len(uniq) > 0), uniq


def _boundary_conflict(units: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    # Reuse simple token conflict check: exact token that appears as both include/exclude style.
    # Boundaries are free text in current schema, so exact symbolic solving is intentionally light.
    boundaries = [str(_constraints(u).get("boundary", "")).strip() for u in units]
    active = [b for b in boundaries if b]
    if len(active) < 2:
        return False, []
    # Heuristic conflict: contradictory direct clauses like "x>=a" and "x<=b" with impossible a>b.
    # Keep this lightweight; deep solver can be added later.
    # For now flag explicit "conflict:" markers or impossible tags.
    bad = [b for b in active if "conflict" in b.lower() or "impossible" in b.lower()]
    return (len(bad) > 0), bad


def _causal_alignment(mix_rows: List[Dict[str, Any]]) -> Tuple[float, bool]:
    # Use pair-level causal component from mix validator.
    causal_vals = []
    reversed_hit = False
    for r in mix_rows:
        c = r.get("components", {})
        if isinstance(c, dict):
            causal_vals.append(_safe_float(c.get("causal"), 0.5))
        causal = r.get("alignment", {}).get("causal", {})
        if isinstance(causal, dict) and str(causal.get("alignment", "")) == "reversed":
            reversed_hit = True
    if not causal_vals:
        return 0.5, reversed_hit
    return sum(causal_vals) / len(causal_vals), reversed_hit


def _evidence_strength(units: List[Dict[str, Any]]) -> float:
    samples = []
    for u in units:
        ev = u.get("evidence", {})
        s = _safe_float((ev if isinstance(ev, dict) else {}).get("samples"), 0.0)
        samples.append(max(0.0, s))
    if not samples:
        return 0.0
    return min(1.0, math.log2(1 + sum(samples)) / 8.0)


def _history_sets(units: List[Dict[str, Any]]) -> List[set[str]]:
    return [set(_arr(u.get("constraint_sources"))) for u in units]


def _history_alignment(units: List[Dict[str, Any]]) -> Tuple[float, List[str], float]:
    hs = _history_sets(units)
    if len(hs) < 3:
        return 0.0, [], 0.0
    common = hs[0] & hs[1] & hs[2]
    pair_vals: List[float] = []
    for i, j in [(0, 1), (1, 2), (0, 2)]:
        a, b = hs[i], hs[j]
        if not a and not b:
            pair_vals.append(0.5)
        elif not a or not b:
            pair_vals.append(0.2)
        else:
            pair_vals.append(len(a & b) / max(1.0, math.sqrt(len(a) * len(b))))
    return sum(pair_vals) / len(pair_vals), sorted(common), len(common) / max(1, min(len(h) for h in hs if h))


def _link_overlap_from_mix(mix_rows: List[Dict[str, Any]]) -> float:
    vals: List[float] = []
    for r in mix_rows:
        components = r.get("components", {})
        if isinstance(components, dict):
            vals.append(_safe_float(components.get("link"), 0.5))
    if not vals:
        return 0.5
    return sum(vals) / len(vals)


def _geo_mean(vals: List[float]) -> float:
    vals = [max(1e-12, min(1.0, v)) for v in vals]
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def _sigmoid(x: float) -> float:
    x = max(-60.0, min(60.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def _apply_provenance_boost(
    raw_boost: float,
    *,
    mode: str,
    provenance_cap: float,
    sigmoid_k: float,
    sigmoid_mid: float,
) -> Tuple[float, float]:
    if mode == "sigmoid":
        # Normalize around midpoint; output in (0,1), then scale to a practical multiplier band.
        sig = _sigmoid(sigmoid_k * (raw_boost - sigmoid_mid))
        adjusted = 0.55 + (0.40 * sig)
        return adjusted, sig
    if mode == "hybrid":
        sig = _sigmoid(sigmoid_k * (raw_boost - sigmoid_mid))
        adjusted = min(max(0.0, provenance_cap), 0.55 + (0.40 * sig))
        return adjusted, sig
    # cap mode
    adjusted = min(max(0.0, provenance_cap), raw_boost)
    return adjusted, -1.0


def _triad_penalty(
    req_conflict: bool,
    bnd_conflict: bool,
    causal_reversed: bool,
    strict: str,
) -> Tuple[float, List[str]]:
    reasons: List[str] = []
    penalty = 1.0
    if strict == "strict":
        c_pen = 0.25
        b_pen = 0.45
    elif strict == "relaxed":
        c_pen = 0.75
        b_pen = 0.85
    else:
        c_pen = 0.5
        b_pen = 0.7

    if req_conflict:
        penalty *= 0.01
        reasons.append("requires_excludes_conflict")
    if bnd_conflict:
        penalty *= b_pen
        reasons.append("boundary_conflict")
    if causal_reversed:
        penalty *= c_pen
        reasons.append("causal_direction_reversed")
    return penalty, reasons


def find_hyper(
    units: List[Dict[str, Any]],
    mix_map: Dict[Tuple[str, str], Dict[str, Any]],
    min_mix_score: float,
    strictness: str,
    history_alpha: float,
    link_beta: float,
    provenance_cap: float,
    provenance_mode: str,
    prov_sigmoid_k: float,
    prov_sigmoid_mid: float,
) -> List[Dict[str, Any]]:
    by_id = {str(u.get("id", "")): u for u in units if str(u.get("id", "")).strip()}
    ids = sorted(by_id.keys())
    results: List[Dict[str, Any]] = []

    for a, b, c in combinations(ids, 3):
        s_ab = _pair_score(mix_map, a, b)
        s_bc = _pair_score(mix_map, b, c)
        s_ac = _pair_score(mix_map, a, c)
        if min(s_ab, s_bc, s_ac) < min_mix_score:
            continue

        row_ab = mix_map.get(tuple(sorted([a, b])), {})
        row_bc = mix_map.get(tuple(sorted([b, c])), {})
        row_ac = mix_map.get(tuple(sorted([a, c])), {})
        mix_rows = [row_ab, row_bc, row_ac]

        tri_units = [by_id[a], by_id[b], by_id[c]]
        domain_score, intersection_domain = _domain_alignment(tri_units)
        req_conflict, req_points = _requirements_conflict(tri_units)
        bnd_conflict, bnd_points = _boundary_conflict(tri_units)
        causal_score, causal_reversed = _causal_alignment(mix_rows)
        evidence_strength = _evidence_strength(tri_units)
        history_pair_avg, common_sources, common_ratio = _history_alignment(tri_units)
        link_avg = _link_overlap_from_mix(mix_rows)

        penalty, reasons = _triad_penalty(req_conflict, bnd_conflict, causal_reversed, strictness)
        base = _geo_mean([s_ab, s_bc, s_ac])
        raw_boost = (1.0 + (history_alpha * history_pair_avg) + (0.15 * common_ratio)) * (
            1.0 + (link_beta * link_avg)
        )
        provenance_boost, prov_sigmoid = _apply_provenance_boost(
            raw_boost,
            mode=provenance_mode,
            provenance_cap=provenance_cap,
            sigmoid_k=prov_sigmoid_k,
            sigmoid_mid=prov_sigmoid_mid,
        )
        hyper_score = base * penalty * provenance_boost

        conflicts = []
        if req_points:
            conflicts.extend(req_points)
        if bnd_points:
            conflicts.extend(bnd_points)
        conflicts.extend(reasons)

        results.append(
            {
                "triad": [a, b, c],
                "hyper_score": round(hyper_score, 6),
                "pair_scores": {
                    "ab": round(s_ab, 6),
                    "bc": round(s_bc, 6),
                    "ac": round(s_ac, 6),
                },
                "intersection_domain": intersection_domain,
                "alignment": {
                    "domain": round(domain_score, 6),
                    "boundary": 0.0 if bnd_conflict else 1.0,
                    "causal": round(causal_score, 6),
                    "history_pair_avg": round(history_pair_avg, 6),
                    "link_avg": round(link_avg, 6),
                },
                "evidence_strength": round(evidence_strength, 6),
                "penalty_factor": round(penalty, 6),
                "provenance_boost": round(provenance_boost, 6),
                "raw_provenance_boost": round(raw_boost, 6),
                "sigmoid_provenance": round(prov_sigmoid, 6) if prov_sigmoid >= 0 else None,
                "common_constraint_sources": common_sources,
                "conflicting_points": sorted(set(conflicts)),
            }
        )

    return sorted(results, key=lambda x: x["hyper_score"], reverse=True)


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Find hyper concepts by 3-way alignment from mix results.")
    parser.add_argument("--units", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--mix", default="no_stall/research/concept_mix_results.jsonl")
    parser.add_argument("--output-jsonl", default="no_stall/research/hyper_concepts.jsonl")
    parser.add_argument("--summary-out", default="no_stall/research/hyper_summary.json")
    parser.add_argument("--min-mix-score", type=float, default=0.6)
    parser.add_argument(
        "--penalty-mode",
        choices=["standard", "strict", "relaxed"],
        default="standard",
        help="Penalty strength for causal/boundary conflicts.",
    )
    parser.add_argument("--top-k", type=int, default=100, help="Keep top-K hyper concepts in output.")
    parser.add_argument("--history-alpha", type=float, default=0.18, help="History alignment influence.")
    parser.add_argument("--link-beta", type=float, default=0.08, help="Constraint-link influence.")
    parser.add_argument(
        "--provenance-cap",
        type=float,
        default=0.8,
        help="Upper cap for provenance boost factor.",
    )
    parser.add_argument(
        "--provenance-mode",
        choices=["sigmoid", "cap", "hybrid"],
        default="sigmoid",
        help="How to transform provenance boost.",
    )
    parser.add_argument(
        "--prov-sigmoid-k",
        type=float,
        default=8.0,
        help="Sigmoid steepness for provenance boost.",
    )
    parser.add_argument(
        "--prov-sigmoid-mid",
        type=float,
        default=1.12,
        help="Sigmoid midpoint for provenance boost.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    units = _read_jsonl(Path(args.units))
    mix_rows = _read_jsonl(Path(args.mix))
    mix_map = _parse_mix(mix_rows)

    hyper = find_hyper(
        units=units,
        mix_map=mix_map,
        min_mix_score=float(args.min_mix_score),
        strictness=args.penalty_mode,
        history_alpha=float(args.history_alpha),
        link_beta=float(args.link_beta),
        provenance_cap=float(args.provenance_cap),
        provenance_mode=str(args.provenance_mode),
        prov_sigmoid_k=float(args.prov_sigmoid_k),
        prov_sigmoid_mid=float(args.prov_sigmoid_mid),
    )
    top = hyper[: max(1, int(args.top_k))] if hyper else []
    _write_jsonl(Path(args.output_jsonl), top)

    summary = {
        "units_file": args.units,
        "mix_file": args.mix,
        "total_units": len(units),
        "total_mix_pairs": len(mix_rows),
        "candidate_hyper_count": len(hyper),
        "emitted_hyper_count": len(top),
        "min_mix_score": float(args.min_mix_score),
        "penalty_mode": args.penalty_mode,
        "history_alpha": float(args.history_alpha),
        "link_beta": float(args.link_beta),
        "provenance_cap": float(args.provenance_cap),
        "provenance_mode": str(args.provenance_mode),
        "prov_sigmoid_k": float(args.prov_sigmoid_k),
        "prov_sigmoid_mid": float(args.prov_sigmoid_mid),
        "top_k": int(args.top_k),
        "top_hyper": top[:10],
    }
    _write_json(Path(args.summary_out), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
