"""Evaluate strength of insight-derived law candidates."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set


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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _normalize(v: float, max_v: float) -> float:
    if max_v <= 0:
        return 0.0
    return max(0.0, min(1.0, v / max_v))


def _label(score: float) -> str:
    if score >= 0.75:
        return "HIGH"
    if score >= 0.40:
        return "MEDIUM"
    return "LOW"


def _constraint_consistency(constraint: Dict[str, Any]) -> float:
    if not constraint:
        return 0.2
    n = len(constraint.keys())
    base = 0.5 + min(0.3, n * 0.05)
    if bool(constraint.get("requires_guard")):
        base += 0.1
    return min(1.0, base)


def _collect_existing_ids(rule_files: List[Path]) -> Set[str]:
    out: Set[str] = set()
    for rf in rule_files:
        row = _read_json(rf)
        rules = row.get("causal_rules", [])
        if not isinstance(rules, list):
            continue
        for r in rules:
            if isinstance(r, dict):
                rid = str(r.get("id", "")).strip()
                if rid:
                    out.add(rid)
    return out


def evaluate(
    candidates: List[Dict[str, Any]],
    existing_ids: Set[str],
) -> List[Dict[str, Any]]:
    densities: List[float] = []
    deltas: List[float] = []
    for lw in candidates:
        md = lw.get("metadata", {}) if isinstance(lw.get("metadata"), dict) else {}
        density = _safe_float(md.get("density"), _safe_float(lw.get("evidence_strength"), 0.0) * 10.0)
        delta = abs(_safe_float(lw.get("expected_delta"), 0.0))
        densities.append(density)
        deltas.append(delta)

    max_density = max(densities) if densities else 1.0
    max_delta = max(deltas) if deltas else 1.0

    out: List[Dict[str, Any]] = []
    for lw in candidates:
        md = lw.get("metadata", {}) if isinstance(lw.get("metadata"), dict) else {}
        density = _safe_float(md.get("density"), _safe_float(lw.get("evidence_strength"), 0.0) * 10.0)
        expected_delta = _safe_float(lw.get("expected_delta"), 0.0)
        constraint = md.get("constraint", {}) if isinstance(md.get("constraint"), dict) else {}
        law_id = str(lw.get("id", "")).strip()

        density_norm = _normalize(density, max_density)
        delta_norm = _normalize(abs(expected_delta), max_delta)
        consistency = _constraint_consistency(constraint)
        novelty = 0.9 if law_id and law_id not in existing_ids else 0.3

        strength = (
            0.4 * density_norm
            + 0.3 * delta_norm
            + 0.2 * consistency
            + 0.1 * novelty
        )
        row = {
            "law_id": law_id,
            "pattern": str(md.get("signal", lw.get("if", ""))),
            "strength": round(strength, 6),
            "label": _label(strength),
            "density": round(density, 6),
            "expected_delta": round(expected_delta, 6),
            "constraint_consistency": round(consistency, 6),
            "novelty": round(novelty, 6),
            "if": lw.get("if", ""),
            "then": lw.get("then", ""),
            "source": lw.get("source", "insight_reverse_flow"),
            "trace": lw.get("metadata", {}),
        }
        out.append(row)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate insight law candidate strength.")
    parser.add_argument("--input-jsonl", default="no_stall/research/insight_law_candidates.jsonl")
    parser.add_argument("--existing-law", action="append", default=[])
    parser.add_argument("--out-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--out-json", default="no_stall/research/insight_law_strength.json")
    args = parser.parse_args()

    input_rows = _read_jsonl(Path(args.input_jsonl))
    default_rule_files = [
        Path("no_stall/ab_test/law_candidate.json"),
        Path("no_stall/ab_test/law_candidate.next.json"),
        Path("no_stall/ab_test/law.json"),
    ]
    extra_rule_files = [Path(x) for x in args.existing_law]
    existing_ids = _collect_existing_ids(default_rule_files + extra_rule_files)

    scored = evaluate(input_rows, existing_ids)
    counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for r in scored:
        counts[r["label"]] = counts.get(r["label"], 0) + 1

    out_jsonl = Path(args.out_jsonl)
    out_json = Path(args.out_json)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    with out_jsonl.open("w", encoding="utf-8") as f:
        for row in scored:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "input_jsonl": args.input_jsonl,
        "count": len(scored),
        "label_counts": counts,
        "top": sorted(scored, key=lambda x: x["strength"], reverse=True)[:10],
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"insight_law_strength_jsonl={out_jsonl}")
    print(f"count={len(scored)}")
    print(f"label_counts={counts}")


if __name__ == "__main__":
    main()
