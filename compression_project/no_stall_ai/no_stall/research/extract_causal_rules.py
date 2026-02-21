"""Extract high-confidence causal rule candidates from Concept-Digger pool."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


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


def _mk_id(if_text: str, then_text: str) -> str:
    digest = hashlib.sha1(f"{if_text}|{then_text}".encode("utf-8")).hexdigest()[:10]
    return f"causal_{digest}"


def extract_candidates(
    concept_pool: Path,
    confidence_min: float,
    evidence_min: float,
    impact_min: float,
) -> Dict[str, Any]:
    rows = _read_jsonl(concept_pool)
    out: List[Dict[str, Any]] = []
    for row in rows:
        confidence = _safe_float(row.get("confidence"), 0.0)
        evaluation = row.get("evaluation", {}) if isinstance(row.get("evaluation"), dict) else {}
        impact = _safe_float(evaluation.get("quality_score"), 0.0)
        evidence = 0.0
        causal_model = row.get("causal_model", {}) if isinstance(row.get("causal_model"), dict) else {}
        support = causal_model.get("support", {}) if isinstance(causal_model.get("support"), dict) else {}
        if isinstance(support.get("samples"), (int, float)):
            evidence = min(1.0, float(support.get("samples")) / 100.0)
        evidence = max(evidence, _safe_float(support.get("correlation_match"), 0.0))

        if confidence < confidence_min or evidence < evidence_min or impact < impact_min:
            continue

        relations = causal_model.get("causal_relations", [])
        if not isinstance(relations, list):
            continue
        for rel in relations:
            if not isinstance(rel, dict):
                continue
            if_text = str(rel.get("if", "")).strip()
            then_text = str(rel.get("then", "")).strip()
            rel_conf = _safe_float(rel.get("confidence"), confidence)
            if not if_text or not then_text:
                continue
            out.append(
                {
                    "id": _mk_id(if_text, then_text),
                    "if": if_text,
                    "then": then_text,
                    "confidence": round(rel_conf, 6),
                    "evidence_strength": round(evidence, 6),
                    "impact_score": round(impact, 6),
                    "active": False,
                    "source_timestamp": row.get("timestamp", ""),
                }
            )

    # Deduplicate by id with max confidence
    by_id: Dict[str, Dict[str, Any]] = {}
    for c in out:
        cid = c["id"]
        if cid not in by_id or c["confidence"] > by_id[cid]["confidence"]:
            by_id[cid] = c

    candidates = sorted(by_id.values(), key=lambda x: (x["impact_score"], x["confidence"]), reverse=True)
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": str(concept_pool),
        "thresholds": {
            "confidence_min": confidence_min,
            "evidence_min": evidence_min,
            "impact_min": impact_min,
        },
        "candidate_count": len(candidates),
        "causal_candidates": candidates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract causal rule candidates from concept pool.")
    parser.add_argument("--concept-pool", default="no_stall/concept_digger/concept_pool.jsonl")
    parser.add_argument("--confidence-min", type=float, default=0.75)
    parser.add_argument("--evidence-min", type=float, default=0.6)
    parser.add_argument("--impact-min", type=float, default=0.7)
    parser.add_argument("--output", default="no_stall/research/causal_rule_candidates.json")
    args = parser.parse_args()

    report = extract_candidates(
        concept_pool=Path(args.concept_pool),
        confidence_min=float(args.confidence_min),
        evidence_min=float(args.evidence_min),
        impact_min=float(args.impact_min),
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"causal_candidates={out}")
    print(f"candidate_count={report['candidate_count']}")


if __name__ == "__main__":
    main()
