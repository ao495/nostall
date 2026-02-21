"""Normalize insight law candidates for merge pipeline compatibility."""

from __future__ import annotations

import argparse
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


def normalize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: List[Dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        row = {
            "id": str(item.get("id", "")).strip(),
            "concept_signature": str(item.get("concept_signature", "")).strip(),
            "triad_ids": item.get("triad_ids", []),
            "if": str(item.get("if", "")),
            "then": str(item.get("then", "")),
            "confidence": _safe_float(item.get("confidence"), 0.0),
            "evidence_strength": _safe_float(item.get("evidence_strength"), 0.0),
            "impact_score": _safe_float(item.get("impact_score"), 0.0),
            "source": "insight",
            "active": False,
            "metadata": item.get("metadata", {}),
        }
        out.append(row)
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": "no_stall/research/insight_law_candidates.jsonl",
        "candidate_count": len(out),
        "hyper_law_candidates": out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize insight laws for merge pipeline.")
    parser.add_argument("--input-jsonl", default="no_stall/research/insight_law_candidates.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/insight_law_candidates.normalized.json")
    args = parser.parse_args()

    payload = normalize(_read_jsonl(Path(args.input_jsonl)))
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"output={out}")
    print(f"candidate_count={payload['candidate_count']}")


if __name__ == "__main__":
    main()
