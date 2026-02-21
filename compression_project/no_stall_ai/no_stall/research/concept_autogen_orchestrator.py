"""Orchestrate Concept Unit auto-generation (3 -> 2 -> 4) and golden-triad injection."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    # Allow direct execution: python no_stall/research/concept_autogen_orchestrator.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.research.generate_concepts_from_causal import generate_from_causal
from no_stall.research.generate_concepts_from_dynamic import generate_dynamic
from no_stall.research.generate_concepts_from_laws import generate_from_laws


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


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


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _concept_id(view: str, name: str, summary: str) -> str:
    seed = f"{view}|{name}|{summary}"
    return "cu_" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _golden_triad() -> List[Dict[str, Any]]:
    src = "golden_triad:v1"
    base_links = {
        "domain": [{"from": src, "expr": "api_law"}, {"from": src, "expr": "causal_adoption"}],
        "requires": [],
        "excludes": [],
        "boundary": [],
    }
    items = [
        {
            "view": "causal",
            "name": "golden:drift_stability",
            "summary": "Low drift improves law stability and lowers rollback risk.",
            "requires": ["drift<=0.150", "context_density>=0.600"],
            "boundary": "drift<=0.150;context_density>=0.600",
            "confidence": 0.86,
        },
        {
            "view": "causal",
            "name": "golden:sigma_guard",
            "summary": "Stable sigma reduces correction pressure and quality regressions.",
            "requires": ["sigma>=0.850", "drift<=0.180"],
            "boundary": "sigma>=0.850;drift<=0.180",
            "confidence": 0.84,
        },
        {
            "view": "structure",
            "name": "golden:density_bridge",
            "summary": "Tight drift and stable sigma increase exploration density.",
            "requires": ["context_density>=0.620", "sigma>=0.850", "drift<=0.180"],
            "boundary": "context_density>=0.620;sigma>=0.850;drift<=0.180",
            "confidence": 0.82,
        },
    ]
    rows: List[Dict[str, Any]] = []
    for x in items:
        requires = x["requires"]
        links = {
            "domain": base_links["domain"],
            "requires": [{"from": src, "expr": r} for r in requires],
            "excludes": [],
            "boundary": [{"from": src, "expr": b.strip()} for b in x["boundary"].split(";") if b.strip()],
        }
        rows.append(
            {
                "id": _concept_id(x["view"], x["name"], x["summary"]),
                "view": x["view"],
                "concept": {"name": x["name"], "summary": x["summary"]},
                "constraints": {
                    "domain": ["api_law", "causal_adoption", "research_core"],
                    "requires": requires,
                    "excludes": [],
                    "boundary": x["boundary"],
                    "links": links,
                },
                "evidence": {
                    "samples": 3,
                    "examples": [src],
                    "metrics": {"effect_size": 0.8, "correlation": 0.78, "delta_mean": 0.12},
                },
                "confidence": x["confidence"],
                "contradictions": [],
                "constraint_sources": [src, "law:law_candidate.json"],
                "source": {
                    "generator": "concept_autogen_orchestrator",
                    "timestamp": _now_utc(),
                    "pipeline": "manual_seed",
                },
            }
        )
    return rows


def _dedupe(units: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for u in units:
        uid = str(u.get("id", "")).strip()
        if not uid:
            continue
        if uid not in by_id:
            by_id[uid] = u
            continue
        old = by_id[uid]
        winner = u if _safe_float(u.get("confidence"), 0.0) >= _safe_float(old.get("confidence"), 0.0) else old
        loser = old if winner is u else u

        ev_w = winner.get("evidence", {}) if isinstance(winner.get("evidence"), dict) else {}
        ev_l = loser.get("evidence", {}) if isinstance(loser.get("evidence"), dict) else {}
        ev_w["samples"] = int(_safe_float(ev_w.get("samples"), 0.0)) + int(_safe_float(ev_l.get("samples"), 0.0))
        examples = list(dict.fromkeys([*(ev_w.get("examples", []) or []), *(ev_l.get("examples", []) or [])]))
        ev_w["examples"] = examples[:30]
        winner["evidence"] = ev_w

        srcs = list(dict.fromkeys([*(winner.get("constraint_sources", []) or []), *(loser.get("constraint_sources", []) or [])]))
        winner["constraint_sources"] = srcs
        by_id[uid] = winner
    return sorted(by_id.values(), key=lambda x: (x.get("view", ""), x.get("id", "")))


def _run_script(script_path: Path) -> None:
    subprocess.run([sys.executable, str(script_path)], check=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-generate concept units and seed golden triad.")
    parser.add_argument("--refresh-base", action="store_true", help="Run concept_mapper.py before generation.")
    parser.add_argument("--law-dir", default="no_stall/ab_test")
    parser.add_argument("--candidates-json", default="no_stall/research/causal_rule_candidates.json")
    parser.add_argument("--adoption-report-jsonl", default="no_stall/research/causal_adoption_report.jsonl")
    parser.add_argument("--math-jsonl", default="no_stall/mini_math/mini_math_results.jsonl")
    parser.add_argument("--behavior-jsonl", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--persona-jsonl", default="no_stall/mini_behavior/persona_history.jsonl")
    parser.add_argument("--base-units", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--output", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--summary-out", default="no_stall/research/concept_autogen_summary.json")
    parser.add_argument("--inject-golden-triad", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.refresh_base:
        _run_script(Path("no_stall/research/concept_mapper.py"))

    base = _read_jsonl(Path(args.base_units))
    gen_law = generate_from_laws(Path(args.law_dir))
    gen_causal = generate_from_causal(Path(args.candidates_json), Path(args.adoption_report_jsonl))
    gen_dynamic = generate_dynamic(Path(args.math_jsonl), Path(args.behavior_jsonl), Path(args.persona_jsonl))
    seeded = _golden_triad() if args.inject_golden_triad else []

    merged = _dedupe([*base, *gen_law, *gen_causal, *gen_dynamic, *seeded])
    _write_jsonl(Path(args.output), merged)

    by_view = {"structure": 0, "causal": 0, "phenomenon": 0}
    for row in merged:
        v = str(row.get("view", ""))
        if v in by_view:
            by_view[v] += 1

    summary = {
        "generated_utc": _now_utc(),
        "refresh_base": bool(args.refresh_base),
        "inject_golden_triad": bool(args.inject_golden_triad),
        "counts": {
            "base": len(base),
            "from_laws": len(gen_law),
            "from_causal": len(gen_causal),
            "from_dynamic": len(gen_dynamic),
            "seeded": len(seeded),
            "merged_total": len(merged),
        },
        "by_view": by_view,
        "output": args.output,
    }
    _write_json(Path(args.summary_out), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
