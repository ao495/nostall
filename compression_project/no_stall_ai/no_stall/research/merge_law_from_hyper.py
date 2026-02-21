"""Merge hyper-derived law candidates into law_candidate.next.json safely."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def merge(law_next: Path, hyper_candidates_json: Path, output: Path) -> Dict[str, Any]:
    law = _read_json(law_next) if law_next.exists() else {}
    cands_payload = _read_json(hyper_candidates_json) if hyper_candidates_json.exists() else {}
    incoming = cands_payload.get("hyper_law_candidates", [])
    if not isinstance(incoming, list):
        incoming = []

    causal_rules = law.get("causal_rules", [])
    if not isinstance(causal_rules, list):
        causal_rules = []

    by_sig: Dict[str, Dict[str, Any]] = {}
    by_id: Dict[str, Dict[str, Any]] = {}
    for r in causal_rules:
        if not isinstance(r, dict):
            continue
        rid = str(r.get("id", "")).strip()
        sig = str(r.get("concept_signature", "")).strip()
        if rid:
            by_id[rid] = r
        if sig:
            by_sig[sig] = r

    added = 0
    updated = 0
    for c in incoming:
        if not isinstance(c, dict):
            continue
        rid = str(c.get("id", "")).strip()
        sig = str(c.get("concept_signature", "")).strip()
        target = by_sig.get(sig) or by_id.get(rid)
        if target is None:
            row = {
                "id": rid,
                "active": False,
                "if": str(c.get("if", "")),
                "then": str(c.get("then", "")),
                "confidence": _safe_float(c.get("confidence"), 0.0),
                "evidence_strength": _safe_float(c.get("evidence_strength"), 0.0),
                "impact_score": _safe_float(c.get("impact_score"), 0.0),
                "source": "hyper",
                "concept_signature": sig,
                "triad_ids": c.get("triad_ids", []),
                "hyper_metadata": c.get("metadata", {}),
            }
            causal_rules.append(row)
            if rid:
                by_id[rid] = row
            if sig:
                by_sig[sig] = row
            added += 1
            continue

        target["confidence"] = max(_safe_float(target.get("confidence"), 0.0), _safe_float(c.get("confidence"), 0.0))
        target["evidence_strength"] = max(
            _safe_float(target.get("evidence_strength"), 0.0),
            _safe_float(c.get("evidence_strength"), 0.0),
        )
        target["impact_score"] = max(_safe_float(target.get("impact_score"), 0.0), _safe_float(c.get("impact_score"), 0.0))
        if "source" not in target:
            target["source"] = "hyper"
        meta = target.get("hyper_metadata", {})
        if not isinstance(meta, dict):
            meta = {}
        meta["last_merge_utc"] = _now_utc()
        target["hyper_metadata"] = meta
        updated += 1

    law["causal_rules"] = causal_rules
    _write_json(output, law)
    return {
        "generated_utc": _now_utc(),
        "law_input": str(law_next),
        "candidates_input": str(hyper_candidates_json),
        "output": str(output),
        "incoming_candidates": len(incoming),
        "added": added,
        "updated": updated,
        "total_causal_rules": len(causal_rules),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge hyper-derived law candidates into law_next.")
    parser.add_argument("--law-next", default="no_stall/ab_test/law_candidate.next.json")
    parser.add_argument("--hyper-candidates", default="no_stall/research/hyper_law_candidates.json")
    parser.add_argument("--output", default="no_stall/ab_test/law_candidate.next.json")
    parser.add_argument("--emit-report", default="no_stall/research/hyper_law_merge_report.jsonl")
    parser.add_argument("--event-name", default="hyper_law_merge")
    args = parser.parse_args()

    summary = merge(
        Path(args.law_next),
        Path(args.hyper_candidates),
        Path(args.output),
    )
    if args.emit_report:
        _append_jsonl(Path(args.emit_report), {**summary, "event": args.event_name})
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
