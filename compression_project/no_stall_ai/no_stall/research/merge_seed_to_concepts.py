"""Merge insight seeds into concept records and concept_units."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _cluster_key(seed: Dict[str, Any]) -> str:
    signal = str(seed.get("signal", "unknown_signal"))
    constraint = seed.get("constraint") or {}
    key = f"{signal}|{json.dumps(constraint, ensure_ascii=False, sort_keys=True)}"
    return key


def _concept_id(signal: str, constraint: Dict[str, Any]) -> str:
    s = f"{signal}|{json.dumps(constraint, ensure_ascii=False, sort_keys=True)}"
    return f"insight_concept_{hashlib.sha1(s.encode('utf-8')).hexdigest()[:12]}"


def _to_view(category: str) -> str:
    if category in {"risk_flags", "trend_down"}:
        return "causal"
    if category in {"emerging_patterns", "trend_up"}:
        return "structure"
    return "phenomenon"


def merge_to_concepts(seeds: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for seed in seeds:
        key = _cluster_key(seed)
        buckets.setdefault(key, []).append(seed)

    concepts: List[Dict[str, Any]] = []
    for _, group in buckets.items():
        first = group[0]
        signal = str(first.get("signal", "unknown_signal"))
        constraint = first.get("constraint") or {}
        category = str(first.get("category", "trend_up"))
        deltas = [_safe_float(s.get("delta"), 0.0) for s in group]
        avg_delta = sum(deltas) / len(deltas) if deltas else 0.0

        concept = {
            "id": _concept_id(signal, constraint),
            "signal": signal,
            "constraint": constraint,
            "density": len(group),
            "avg_delta": round(avg_delta, 6),
            "category": category,
            "view": _to_view(category),
            "source": "insight_reverse_flow",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "seeds": group[:5],
        }
        concepts.append(concept)
    return concepts


def _to_concept_unit(c: Dict[str, Any]) -> Dict[str, Any]:
    signal = str(c.get("signal", "unknown_signal"))
    constraint = c.get("constraint") or {}
    density = int(c.get("density", 0))
    avg_delta = _safe_float(c.get("avg_delta"), 0.0)
    cid = str(c.get("id"))
    view = str(c.get("view", "structure"))

    requires: List[str] = []
    excludes: List[str] = []
    boundary_parts: List[str] = []
    for k, v in constraint.items():
        if v is None:
            continue
        if isinstance(v, bool):
            expr = f"{k}={str(v).lower()}"
        else:
            expr = f"{k}={v}"
        requires.append(expr)
        boundary_parts.append(expr)

    if avg_delta < 0:
        excludes.append("negative_delta_pressure")

    links = {
        "domain": [{"from": "insight:reverse_flow", "expr": "insight"}],
        "requires": [{"from": "insight:reverse_flow", "expr": x} for x in requires],
        "excludes": [{"from": "insight:reverse_flow", "expr": x} for x in excludes],
        "boundary": [{"from": "insight:reverse_flow", "expr": x} for x in boundary_parts],
    }

    confidence = min(0.90, 0.45 + 0.05 * density + min(0.20, abs(avg_delta)))
    return {
        "id": f"cu_{hashlib.sha1(cid.encode('utf-8')).hexdigest()[:16]}",
        "view": view,
        "concept": {
            "name": f"insight:{signal}",
            "summary": f"Insight-derived concept for {signal}",
        },
        "constraints": {
            "domain": ["insight_feedback", "research_core"],
            "requires": requires,
            "excludes": excludes,
            "boundary": ";".join(boundary_parts),
            "links": links,
        },
        "evidence": {
            "samples": density,
            "examples": [f"insight_seed:{cid}"],
            "metrics": {"effect_size": abs(avg_delta), "correlation": 0.0, "delta_mean": avg_delta},
        },
        "confidence": round(confidence, 6),
        "contradictions": [],
        "constraint_sources": ["insight:reverse_flow"],
        "source": {
            "generator": "merge_seed_to_concepts",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "pipeline": "insight_feedback",
        },
    }


def _append_unique_units(path: Path, new_units: List[Dict[str, Any]]) -> Tuple[int, int]:
    existing = _read_jsonl(path)
    existing_ids = {str(x.get("id")) for x in existing}
    append_count = 0
    skip_count = 0

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for u in new_units:
            uid = str(u.get("id"))
            if uid in existing_ids:
                skip_count += 1
                continue
            f.write(json.dumps(u, ensure_ascii=False) + "\n")
            append_count += 1
            existing_ids.add(uid)
    return append_count, skip_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge insight seeds into concepts.")
    parser.add_argument("--seed-jsonl", default="no_stall/research/seed_candidates.jsonl")
    parser.add_argument("--out-concepts-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--concept-units-jsonl", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--out-summary-json", default="no_stall/research/insight_concepts_summary.json")
    args = parser.parse_args()

    seeds = _read_jsonl(Path(args.seed_jsonl))
    concepts = merge_to_concepts(seeds)
    concept_units = [_to_concept_unit(c) for c in concepts]

    out_concepts = Path(args.out_concepts_jsonl)
    out_concepts.parent.mkdir(parents=True, exist_ok=True)
    with out_concepts.open("w", encoding="utf-8") as f:
        for c in concepts:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    appended, skipped = _append_unique_units(Path(args.concept_units_jsonl), concept_units)
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed_count": len(seeds),
        "concept_count": len(concepts),
        "concept_unit_count": len(concept_units),
        "concept_units_appended": appended,
        "concept_units_skipped_existing": skipped,
        "out_concepts_jsonl": str(out_concepts),
        "concept_units_jsonl": args.concept_units_jsonl,
    }
    Path(args.out_summary_json).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"insight_concepts_jsonl={out_concepts}")
    print(f"concept_units_appended={appended}")


if __name__ == "__main__":
    main()
