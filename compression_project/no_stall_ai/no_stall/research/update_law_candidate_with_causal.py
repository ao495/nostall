"""Merge causal rule candidates into law_candidate.next.json without breaking existing conditions."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def merge_causal_rules(
    law_next: Path,
    candidates_json: Path,
    output: Path,
    max_rules: int,
) -> Dict[str, Any]:
    law = _load_json(law_next)
    candidate_payload = _load_json(candidates_json)
    incoming = candidate_payload.get("causal_candidates", [])
    if not isinstance(incoming, list):
        incoming = []

    existing = law.get("causal_rules", [])
    if not isinstance(existing, list):
        existing = []
    existing_ids = {str(r.get("id")) for r in existing if isinstance(r, dict)}

    added: List[Dict[str, Any]] = []
    for cand in incoming:
        if not isinstance(cand, dict):
            continue
        cid = str(cand.get("id", "")).strip()
        if not cid or cid in existing_ids:
            continue
        rule = {
            "id": cid,
            "active": False,
            "if": cand.get("if", ""),
            "then": cand.get("then", ""),
            "confidence": float(cand.get("confidence", 0.0)),
            "evidence_strength": float(cand.get("evidence_strength", 0.0)),
            "impact_score": float(cand.get("impact_score", 0.0)),
            "source_timestamp": cand.get("source_timestamp", ""),
        }
        added.append(rule)
        existing_ids.add(cid)
        if len(added) >= max_rules:
            break

    merged = existing + added
    law["causal_rules"] = merged
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(law, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "law_input": str(law_next),
        "candidates_input": str(candidates_json),
        "output": str(output),
        "existing_count": len(existing),
        "added_count": len(added),
        "total_count": len(merged),
        "added_ids": [r["id"] for r in added],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge causal candidates into law candidate (non-destructive).")
    parser.add_argument("--law-next", default="no_stall/ab_test/law_candidate.next.json")
    parser.add_argument("--candidates", default="no_stall/research/causal_rule_candidates.json")
    parser.add_argument("--output", default="no_stall/ab_test/law_candidate.next.json")
    parser.add_argument("--max-rules", type=int, default=10)
    parser.add_argument("--emit-report", default="no_stall/research/causal_adoption_report.jsonl")
    args = parser.parse_args()

    summary = merge_causal_rules(
        law_next=Path(args.law_next),
        candidates_json=Path(args.candidates),
        output=Path(args.output),
        max_rules=max(1, int(args.max_rules)),
    )
    _append_jsonl(Path(args.emit_report), {**summary, "event": "candidate_merge"})
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
