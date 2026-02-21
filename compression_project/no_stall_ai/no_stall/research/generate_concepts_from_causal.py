"""Generate ConceptUnit entries from causal adoption logs and candidates."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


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


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _concept_id(view: str, name: str, summary: str) -> str:
    seed = f"{view}|{name}|{summary}"
    return "cu_" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _mk_unit(
    *,
    name: str,
    summary: str,
    requires: List[str],
    excludes: List[str],
    boundary: str,
    confidence: float,
    source_label: str,
    effect_size: float = 0.0,
    correlation: float = 0.0,
    delta_mean: float = 0.0,
) -> Dict[str, Any]:
    return {
        "id": _concept_id("causal", name, summary),
        "view": "causal",
        "concept": {"name": name, "summary": summary},
        "constraints": {
            "domain": ["causal_adoption", "api_law", "routing"],
            "requires": requires,
            "excludes": excludes,
            "boundary": boundary,
            "links": {
                "domain": [
                    {"from": source_label, "expr": "causal_adoption"},
                    {"from": source_label, "expr": "api_law"},
                    {"from": source_label, "expr": "routing"},
                ],
                "requires": [{"from": source_label, "expr": x} for x in requires],
                "excludes": [{"from": source_label, "expr": x} for x in excludes],
                "boundary": [{"from": source_label, "expr": x.strip()} for x in boundary.split(";") if x.strip()],
            },
        },
        "evidence": {
            "samples": 1,
            "examples": [source_label],
            "metrics": {
                "effect_size": effect_size,
                "correlation": correlation,
                "delta_mean": delta_mean,
            },
        },
        "confidence": max(0.0, min(1.0, confidence)),
        "contradictions": [],
        "constraint_sources": [source_label],
        "source": {"generator": "generate_concepts_from_causal", "timestamp": _now_utc(), "pipeline": "research"},
    }


def generate_from_causal(candidates_json: Path, adoption_report_jsonl: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    candidates = _read_json(candidates_json) or {}
    for c in candidates.get("causal_candidates", []):
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id", "causal_unknown"))
        if_text = str(c.get("if", "")).strip()
        then_text = str(c.get("then", "")).strip()
        src = f"causal_candidate:{cid}"
        out.append(
            _mk_unit(
                name=f"causal_candidate:{cid}",
                summary=f"if {if_text} then {then_text}",
                requires=[if_text] if if_text else [],
                excludes=[],
                boundary="candidate=true",
                confidence=_safe_float(c.get("confidence"), 0.65),
                source_label=src,
                effect_size=_safe_float(c.get("impact_score"), 0.0),
                correlation=_safe_float(c.get("evidence_strength"), 0.0),
            )
        )

    for idx, row in enumerate(_read_jsonl(adoption_report_jsonl)):
        accepted = bool(row.get("accepted", False))
        reasons = [str(x) for x in row.get("reasons", []) if isinstance(x, str)]
        score = _safe_float(row.get("score"), 0.0)
        effect = _safe_float(row.get("causal_effect_score"), 0.0)
        src = f"causal_adoption:{idx}"
        out.append(
            _mk_unit(
                name=f"causal_adoption:{'accepted' if accepted else 'rejected'}:{idx}",
                summary="Accepted causal rule improves routing stability."
                if accepted
                else "Rejected causal rule indicates unstable causal hypothesis.",
                requires=[] if not accepted else [f"improvement_score>={score:.4f}"],
                excludes=reasons if not accepted else [],
                boundary=f"score={score:.4f};effect={effect:.4f}",
                confidence=max(0.0, min(1.0, 0.5 + effect)),
                source_label=src,
                effect_size=effect,
                delta_mean=_safe_float(row.get("cost_new"), 0.0) - _safe_float(row.get("cost_old"), 0.0),
            )
        )
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate concepts from causal artifacts.")
    parser.add_argument("--candidates-json", default="no_stall/research/causal_rule_candidates.json")
    parser.add_argument("--adoption-report-jsonl", default="no_stall/research/causal_adoption_report.jsonl")
    parser.add_argument("--output", default="no_stall/research/generated_from_causal.jsonl")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    rows = generate_from_causal(Path(args.candidates_json), Path(args.adoption_report_jsonl))
    _write_jsonl(Path(args.output), rows)
    summary = {
        "generated_utc": _now_utc(),
        "candidates_json": args.candidates_json,
        "adoption_report_jsonl": args.adoption_report_jsonl,
        "output": args.output,
        "count": len(rows),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
