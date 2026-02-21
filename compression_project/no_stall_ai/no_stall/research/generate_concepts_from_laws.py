"""Generate additional ConceptUnit entries from law JSON files."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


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
    view: str,
    name: str,
    summary: str,
    domain: List[str],
    requires: List[str],
    excludes: List[str],
    boundary: str,
    confidence: float,
    source_label: str,
    samples: int = 1,
) -> Dict[str, Any]:
    src = source_label
    return {
        "id": _concept_id(view, name, summary),
        "view": view,
        "concept": {"name": name, "summary": summary},
        "constraints": {
            "domain": domain,
            "requires": requires,
            "excludes": excludes,
            "boundary": boundary,
            "links": {
                "domain": [{"from": src, "expr": x} for x in domain],
                "requires": [{"from": src, "expr": x} for x in requires],
                "excludes": [{"from": src, "expr": x} for x in excludes],
                "boundary": [{"from": src, "expr": x.strip()} for x in boundary.split(";") if x.strip()],
            },
        },
        "evidence": {
            "samples": max(1, int(samples)),
            "examples": [src],
            "metrics": {"effect_size": 0.0, "correlation": 0.0, "delta_mean": 0.0},
        },
        "confidence": max(0.0, min(1.0, confidence)),
        "contradictions": [],
        "constraint_sources": [src],
        "source": {"generator": "generate_concepts_from_laws", "timestamp": _now_utc(), "pipeline": "ab_test"},
    }


def _iter_law_files(law_dir: Path) -> Iterable[Path]:
    if not law_dir.exists():
        return []
    return sorted([p for p in law_dir.glob("law*.json") if p.is_file()])


def generate_from_laws(law_dir: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for path in _iter_law_files(law_dir):
        payload = _read_json(path)
        if not payload:
            continue
        rule_id = str(payload.get("rule_id", path.stem))
        src = f"law:{path.name}"
        cond = payload.get("conditions", {}) if isinstance(payload.get("conditions"), dict) else {}
        intents = cond.get("intent_type", []) if isinstance(cond.get("intent_type"), list) else []
        density = _safe_float(cond.get("context_density_min"), 0.0)
        difficulty = _safe_float(cond.get("difficulty_max"), 1.0)
        redundancy = _safe_float(cond.get("context_redundancy_min"), 0.0)
        coh_min = _safe_float(cond.get("coherence_min"), 0.0)
        sig_min = _safe_float(cond.get("sigma_min"), 0.0)
        rb = (
            payload.get("fallback", {}).get("rollback_threshold", {})
            if isinstance(payload.get("fallback", {}), dict)
            else {}
        )
        rb_coh = _safe_float(rb.get("coherence"), 0.65)
        rb_sig = _safe_float(rb.get("sigma"), 0.9)

        out.append(
            _mk_unit(
                view="structure",
                name=f"law_density_profile:{rule_id}",
                summary=f"Law {rule_id} prefers dense contexts for internal routing.",
                domain=["api_law", "routing", "density_control"],
                requires=[f"context_density>={density:.3f}"],
                excludes=[],
                boundary=f"density>={density:.3f};coherence>={coh_min:.3f};sigma>={sig_min:.3f}",
                confidence=0.68,
                source_label=src,
            )
        )
        out.append(
            _mk_unit(
                view="structure",
                name=f"law_difficulty_profile:{rule_id}",
                summary=f"Law {rule_id} sets upper bound for semantic difficulty.",
                domain=["api_law", "routing", "difficulty_control"],
                requires=[f"difficulty<={difficulty:.3f}"],
                excludes=[f"redundancy<{redundancy:.3f}"] if redundancy > 0 else [],
                boundary=f"difficulty<={difficulty:.3f};redundancy>={redundancy:.3f}",
                confidence=0.66,
                source_label=src,
            )
        )
        out.append(
            _mk_unit(
                view="causal",
                name=f"law_rollback_guard:{rule_id}",
                summary=f"Rollback guard keeps quality above thresholds for {rule_id}.",
                domain=["api_law", "quality_gate", "causal_adoption"],
                requires=[f"rollback_coherence>={rb_coh:.3f}", f"rollback_sigma>={rb_sig:.3f}"],
                excludes=["quality_drop"],
                boundary=f"rollback_coherence>={rb_coh:.3f};rollback_sigma>={rb_sig:.3f}",
                confidence=0.7,
                source_label=src,
            )
        )
        if intents:
            out.append(
                _mk_unit(
                    view="phenomenon",
                    name=f"law_intent_scope:{rule_id}",
                    summary=f"Law {rule_id} is active for specific intent scope.",
                    domain=["api_law", "intent_scope"],
                    requires=[f"intent:{x}" for x in intents if isinstance(x, str)],
                    excludes=[],
                    boundary=f"intent_count={len(intents)}",
                    confidence=0.62,
                    source_label=src,
                )
            )
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate concepts from law JSON files.")
    parser.add_argument("--law-dir", default="no_stall/ab_test")
    parser.add_argument("--output", default="no_stall/research/generated_from_laws.jsonl")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    rows = generate_from_laws(Path(args.law_dir))
    _write_jsonl(Path(args.output), rows)
    summary = {
        "generated_utc": _now_utc(),
        "law_dir": args.law_dir,
        "output": args.output,
        "count": len(rows),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
