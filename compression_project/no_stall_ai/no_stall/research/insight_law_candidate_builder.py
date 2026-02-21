"""Build law candidates from insight-derived concepts."""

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


def build_law_candidate(concept: Dict[str, Any]) -> Dict[str, Any]:
    signal = str(concept.get("signal", "unknown_signal"))
    density = int(concept.get("density", 0))
    avg_delta = _safe_float(concept.get("avg_delta"), 0.0)
    cid = str(concept.get("id", ""))
    constraint = concept.get("constraint") or {}
    category = str(concept.get("category", "trend_up"))

    # Keep confidence conservative for safe integration
    confidence = min(0.70, 0.35 + 0.04 * density + min(0.10, abs(avg_delta)))
    impact = max(0.0, min(1.0, 0.50 + avg_delta))

    condition_parts = [f"{k}={v}" for k, v in sorted(constraint.items())]
    if_condition = " AND ".join(condition_parts) if condition_parts else "insight_signal_present"
    if category in {"risk_flags", "trend_down"}:
        then_action = "tighten_guardrails"
    else:
        then_action = "prefer_internal_with_guard"

    law_id_seed = f"{signal}|{cid}|{category}"
    law_id = f"inslaw_{hashlib.sha1(law_id_seed.encode('utf-8')).hexdigest()[:12]}"

    return {
        "id": law_id,
        "concept_signature": cid,
        "if": if_condition,
        "then": then_action,
        "confidence": round(confidence, 6),
        "evidence_strength": round(min(1.0, density / 10.0), 6),
        "impact_score": round(impact, 6),
        "expected_delta": round(avg_delta, 6),
        "source": "insight_reverse_flow",
        "metadata": {
            "signal": signal,
            "category": category,
            "density": density,
            "constraint": constraint,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight-based law candidates.")
    parser.add_argument("--concept-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--out-json", default="no_stall/research/insight_law_candidates.json")
    parser.add_argument("--out-jsonl", default="no_stall/research/insight_law_candidates.jsonl")
    parser.add_argument("--out-summary-json", default="no_stall/research/insight_law_candidates_summary.json")
    args = parser.parse_args()

    concepts = _read_jsonl(Path(args.concept_jsonl))
    candidates = [build_law_candidate(c) for c in concepts]

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_concept_jsonl": args.concept_jsonl,
        "candidate_count": len(candidates),
        "insight_law_candidates": candidates,
    }
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_jsonl = Path(args.out_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("w", encoding="utf-8") as f:
        for c in candidates:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    summary = {
        "generated_utc": payload["generated_utc"],
        "candidate_count": len(candidates),
        "out_json": str(out_json),
        "out_jsonl": str(out_jsonl),
    }
    Path(args.out_summary_json).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"insight_law_candidates_json={out_json}")
    print(f"insight_law_candidates_count={len(candidates)}")


if __name__ == "__main__":
    main()
