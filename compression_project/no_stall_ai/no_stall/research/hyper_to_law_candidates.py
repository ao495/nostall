"""Convert top hyper concepts into causal-style law candidates."""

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


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _candidate_id(signature: str) -> str:
    return "hyperlaw_" + hashlib.sha1(signature.encode("utf-8")).hexdigest()[:12]


def _build_if_expr(row: Dict[str, Any]) -> str:
    align = row.get("alignment", {}) if isinstance(row.get("alignment"), dict) else {}
    domain = row.get("intersection_domain", [])
    if not isinstance(domain, list):
        domain = []
    d_score = _safe_float(align.get("domain"), 0.0)
    c_score = _safe_float(align.get("causal"), 0.0)
    b_score = _safe_float(align.get("boundary"), 0.0)
    reqs = [
        f"domain_overlap={','.join(str(x) for x in domain)}" if domain else "domain_overlap=none",
        f"align_domain>={d_score:.3f}",
        f"align_causal>={c_score:.3f}",
        f"align_boundary>={b_score:.3f}",
    ]
    return " AND ".join(reqs)


def _build_then_expr(row: Dict[str, Any]) -> str:
    score = _safe_float(row.get("hyper_score"), 0.0)
    alignment = row.get("alignment", {}) if isinstance(row.get("alignment"), dict) else {}
    causal = _safe_float(alignment.get("causal"), 0.0)
    if score >= 0.62 and causal >= 0.6:
        return "prefer_internal"
    if score >= 0.56:
        return "prefer_internal_with_guard"
    return "external_guard"


def convert(
    hyper_jsonl: Path,
    *,
    min_hyper_score: float,
    top_k: int,
) -> Dict[str, Any]:
    rows = sorted(
        _read_jsonl(hyper_jsonl),
        key=lambda x: _safe_float(x.get("hyper_score"), 0.0),
        reverse=True,
    )
    selected = [r for r in rows if _safe_float(r.get("hyper_score"), 0.0) >= min_hyper_score][: max(1, top_k)]
    candidates = []
    for row in selected:
        triad = row.get("triad", [])
        if not isinstance(triad, list) or len(triad) != 3:
            continue
        signature = "|".join(sorted(str(x) for x in triad))
        cid = _candidate_id(signature)
        conf = _safe_float(row.get("hyper_score"), 0.0)
        candidates.append(
            {
                "id": cid,
                "concept_signature": signature,
                "triad_ids": [str(x) for x in triad],
                "if": _build_if_expr(row),
                "then": _build_then_expr(row),
                "confidence": round(conf, 6),
                "evidence_strength": round(_safe_float(row.get("evidence_strength"), conf), 6),
                "impact_score": round(_safe_float(row.get("hyper_score"), 0.0), 6),
                "source": "hyper",
                "active": False,
                "metadata": {
                    "hyper_score": _safe_float(row.get("hyper_score"), 0.0),
                    "pair_scores": row.get("pair_scores", {}),
                    "common_constraint_sources": row.get("common_constraint_sources", []),
                },
            }
        )
    return {
        "generated_utc": _now_utc(),
        "source_hyper_jsonl": str(hyper_jsonl),
        "min_hyper_score": min_hyper_score,
        "top_k": top_k,
        "candidate_count": len(candidates),
        "hyper_law_candidates": candidates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert hyper concepts to law candidates.")
    parser.add_argument("--hyper-jsonl", default="no_stall/research/hyper_concepts.jsonl")
    parser.add_argument("--min-hyper-score", type=float, default=0.58)
    parser.add_argument("--top-k", type=int, default=25)
    parser.add_argument("--output", default="no_stall/research/hyper_law_candidates.json")
    args = parser.parse_args()

    payload = convert(
        Path(args.hyper_jsonl),
        min_hyper_score=float(args.min_hyper_score),
        top_k=max(1, int(args.top_k)),
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(out), "candidate_count": payload["candidate_count"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
