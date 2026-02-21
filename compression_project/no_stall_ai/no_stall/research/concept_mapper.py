"""Map existing NoStall artifacts into unified ConceptUnit JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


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


def _iter_law_files(paths: Iterable[Path]) -> Iterable[Path]:
    for path in paths:
        if path.is_file() and path.suffix.lower() == ".json":
            yield path


def _concept_id(view: str, name: str, summary: str) -> str:
    seed = f"{view}|{name}|{summary}"
    return "cu_" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mk_unit(
    *,
    view: str,
    name: str,
    summary: str,
    domain: List[str],
    requires: List[str] | None = None,
    excludes: List[str] | None = None,
    boundary: str = "",
    samples: int = 1,
    examples: List[str] | None = None,
    effect_size: float = 0.0,
    correlation: float = 0.0,
    delta_mean: float = 0.0,
    confidence: float = 0.5,
    contradictions: List[str] | None = None,
    constraint_sources: List[str] | None = None,
    constraint_links: Dict[str, List[Dict[str, str]]] | None = None,
    generator: str = "",
    timestamp: str = "",
    pipeline: str = "",
) -> Dict[str, Any]:
    summary_text = summary.strip() if summary else name
    unit = {
        "id": _concept_id(view, name, summary_text),
        "view": view,
        "concept": {
            "name": name,
            "summary": summary_text,
        },
        "constraints": {
            "domain": domain,
            "requires": requires or [],
            "excludes": excludes or [],
            "boundary": boundary,
            "links": constraint_links
            or {
                "domain": [],
                "requires": [],
                "excludes": [],
                "boundary": [],
            },
        },
        "evidence": {
            "samples": max(0, int(samples)),
            "examples": examples or [],
            "metrics": {
                "effect_size": effect_size,
                "correlation": correlation,
                "delta_mean": delta_mean,
            },
        },
        "confidence": max(0.0, min(1.0, confidence)),
        "contradictions": contradictions or [],
        "constraint_sources": constraint_sources or [],
        "source": {
            "generator": generator or "unknown",
            "timestamp": timestamp or _now_utc(),
            "pipeline": pipeline,
        },
    }
    return unit


def map_law_files(law_files: Iterable[Path]) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    for path in law_files:
        law = _read_json(path)
        if not law:
            continue
        rule_id = str(law.get("rule_id", path.stem))
        conditions = law.get("conditions", {}) if isinstance(law.get("conditions"), dict) else {}
        intents = conditions.get("intent_type", []) if isinstance(conditions.get("intent_type"), list) else []
        requires = [f"intent:{x}" for x in intents if isinstance(x, str)]
        boundary = (
            f"density>={_safe_float(conditions.get('context_density_min'), 0.0):.3f}; "
            f"difficulty<={_safe_float(conditions.get('difficulty_max'), 1.0):.3f}; "
            f"redundancy>={_safe_float(conditions.get('context_redundancy_min'), 0.0):.3f}"
        )
        src = f"law:{path.name}"
        req_links = [{"from": src, "expr": x} for x in requires]
        bnd_links = [{"from": src, "expr": x.strip()} for x in boundary.split(";") if x.strip()]
        units.append(
            _mk_unit(
                view="structure",
                name=f"routing_policy:{rule_id}",
                summary=f"Routing law derived from {path.name}",
                domain=["api_law", "routing"],
                requires=requires,
                boundary=boundary,
                constraint_sources=[src],
                constraint_links={
                    "domain": [{"from": src, "expr": "api_law"}, {"from": src, "expr": "routing"}],
                    "requires": req_links,
                    "excludes": [],
                    "boundary": bnd_links,
                },
                samples=1,
                examples=[path.name],
                confidence=0.65,
                generator="concept_mapper",
                pipeline="ab_test",
            )
        )

        causal_rules = law.get("causal_rules", [])
        if isinstance(causal_rules, list):
            for cr in causal_rules:
                if not isinstance(cr, dict):
                    continue
                cid = str(cr.get("id", "causal_unknown"))
                if_text = str(cr.get("if", "")).strip()
                then_text = str(cr.get("then", "")).strip()
                if not if_text and not then_text:
                    continue
                units.append(
                    _mk_unit(
                        view="causal",
                        name=f"causal_rule:{cid}",
                        summary=f"if {if_text} then {then_text}",
                        domain=["api_law", "causal_adoption"],
                        requires=[if_text] if if_text else [],
                        boundary="active=true",
                        constraint_sources=[f"law:{path.name}", f"causal_rule:{cid}"],
                        constraint_links={
                            "domain": [
                                {"from": f"law:{path.name}", "expr": "api_law"},
                                {"from": f"law:{path.name}", "expr": "causal_adoption"},
                            ],
                            "requires": (
                                [{"from": f"causal_rule:{cid}", "expr": if_text}] if if_text else []
                            ),
                            "excludes": [],
                            "boundary": [{"from": f"causal_rule:{cid}", "expr": "active=true"}],
                        },
                        samples=1,
                        examples=[cid],
                        effect_size=_safe_float(cr.get("impact_score"), 0.0),
                        confidence=_safe_float(cr.get("confidence"), 0.6),
                        generator="concept_mapper",
                        pipeline="ab_test",
                    )
                )
    return units


def _infer_view(row: Dict[str, Any]) -> str:
    view = str(row.get("view", "")).strip().lower()
    if view in {"structure", "causal", "phenomenon"}:
        return view
    if isinstance(row.get("causal_model"), dict):
        return "causal"
    if isinstance(row.get("structure"), dict):
        return "structure"
    return "phenomenon"


def map_concept_pool(path: Path) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    for row in _read_jsonl(path):
        view = _infer_view(row)
        name = str(
            row.get("essence")
            or (row.get("concept", {}) if isinstance(row.get("concept"), dict) else {}).get("name")
            or f"concept:{view}"
        )
        summary = str(
            (row.get("concept", {}) if isinstance(row.get("concept"), dict) else {}).get("summary")
            or row.get("essence")
            or f"{view} concept from concept_pool"
        )
        contradictions = row.get("contradictions", [])
        if not isinstance(contradictions, list):
            contradictions = []

        support = {}
        if isinstance(row.get("causal_model"), dict):
            support = row["causal_model"].get("support", {})
        samples = int(_safe_float(support.get("samples"), 0.0))
        if samples <= 0:
            examples_list = row.get("grounded_examples", [])
            samples = len(examples_list) if isinstance(examples_list, list) else 1

        units.append(
            _mk_unit(
                view=view,
                name=name,
                summary=summary,
                domain=["concept_digger"],
                constraint_sources=["concept_digger:concept_pool"],
                constraint_links={
                    "domain": [{"from": "concept_pool", "expr": "concept_digger"}],
                    "requires": [],
                    "excludes": [],
                    "boundary": [],
                },
                requires=[],
                excludes=[],
                boundary="",
                samples=samples,
                examples=[str(row.get("timestamp", ""))] if row.get("timestamp") else [],
                effect_size=_safe_float(
                    (row.get("evaluation", {}) if isinstance(row.get("evaluation"), dict) else {}).get(
                        "quality_score"
                    ),
                    0.0,
                ),
                correlation=_safe_float(support.get("correlation_match"), 0.0),
                delta_mean=_safe_float(row.get("delta_mean"), 0.0),
                confidence=_safe_float(row.get("confidence"), 0.5),
                contradictions=[str(x) for x in contradictions],
                generator="concept_digger",
                timestamp=str(row.get("timestamp", "")),
                pipeline="concept_digger",
            )
        )
    return units


def map_causal_adoption(path: Path) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    for row in _read_jsonl(path):
        if bool(row.get("accepted", False)):
            name = "causal_adoption:accepted"
            summary = "Causal candidate passed auto-accept gate."
            confidence = max(0.5, _safe_float(row.get("causal_effect_score"), 0.0))
        else:
            name = "causal_adoption:rejected"
            summary = "Causal candidate rejected by gate."
            confidence = min(0.5, max(0.0, _safe_float(row.get("causal_effect_score"), 0.0)))

        units.append(
            _mk_unit(
                view="causal",
                name=name,
                summary=summary,
                domain=["causal_adoption", "api_law"],
                requires=[],
                excludes=[str(x) for x in row.get("reasons", []) if isinstance(x, str)],
                boundary=f"score={_safe_float(row.get('score'), 0.0):.4f}",
                constraint_sources=["research:causal_adoption_report"],
                constraint_links={
                    "domain": [
                        {"from": "causal_adoption_report", "expr": "causal_adoption"},
                        {"from": "causal_adoption_report", "expr": "api_law"},
                    ],
                    "requires": [],
                    "excludes": [
                        {"from": "causal_adoption_report", "expr": str(x)}
                        for x in row.get("reasons", [])
                        if isinstance(x, str)
                    ],
                    "boundary": [
                        {
                            "from": "causal_adoption_report",
                            "expr": f"score={_safe_float(row.get('score'), 0.0):.4f}",
                        }
                    ],
                },
                samples=1,
                examples=[str(row.get("timestamp", ""))],
                effect_size=_safe_float(row.get("causal_effect_score"), 0.0),
                delta_mean=_safe_float(row.get("cost_new"), 0.0) - _safe_float(row.get("cost_old"), 0.0),
                confidence=confidence,
                generator="auto_accept_law",
                timestamp=str(row.get("timestamp", "")),
                pipeline="research",
            )
        )
    return units


def map_mini_math(path: Path) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    for row in _read_jsonl(path):
        growth = str(row.get("growth_pattern", "unknown"))
        mono = str(row.get("monotonicity", "unknown"))
        depth = int(_safe_float(row.get("exploration_depth"), 0.0))
        units.append(
            _mk_unit(
                view="phenomenon",
                name=f"mini_math:{growth}",
                summary=f"Math pattern observed: growth={growth}, monotonicity={mono}",
                domain=["mini_math", "exploration"],
                boundary=f"depth={depth}",
                constraint_sources=["mini_math:results"],
                constraint_links={
                    "domain": [
                        {"from": "mini_math_results", "expr": "mini_math"},
                        {"from": "mini_math_results", "expr": "exploration"},
                    ],
                    "requires": [],
                    "excludes": [],
                    "boundary": [{"from": "mini_math_results", "expr": f"depth={depth}"}],
                },
                samples=1,
                examples=[str(row.get("timestamp", ""))],
                effect_size=1.0 if bool(row.get("halt_like", False)) else 0.0,
                delta_mean=float(depth),
                confidence=0.55,
                generator="mini_math",
                timestamp=str(row.get("timestamp", "")),
                pipeline="mini_math",
            )
        )
    return units


def map_mini_behavior(path: Path) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    for row in _read_jsonl(path):
        latency = _safe_float(row.get("latency"), 0.0)
        retry = int(_safe_float(row.get("retry_count"), 0.0))
        variability = _safe_float(row.get("outcome_variability"), 0.0)
        mini_id = str(row.get("mini_id", "unknown"))
        units.append(
            _mk_unit(
                view="phenomenon",
                name=f"mini_behavior:{mini_id}",
                summary=f"Behavior profile observed for {mini_id}",
                domain=["mini_behavior"],
                boundary=f"latency={latency:.4f};retry={retry}",
                constraint_sources=["mini_behavior:log"],
                constraint_links={
                    "domain": [{"from": "mini_behavior_log", "expr": "mini_behavior"}],
                    "requires": [],
                    "excludes": [],
                    "boundary": [
                        {"from": "mini_behavior_log", "expr": f"latency={latency:.4f}"},
                        {"from": "mini_behavior_log", "expr": f"retry={retry}"},
                    ],
                },
                samples=1,
                examples=[str(row.get("timestamp", ""))],
                effect_size=max(0.0, 1.0 - variability),
                delta_mean=latency,
                confidence=max(0.0, min(1.0, 1.0 - variability)),
                generator="mini_behavior",
                timestamp=str(row.get("timestamp", "")),
                pipeline="mini_behavior",
            )
        )
    return units


def dedupe_and_merge(units: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for unit in units:
        uid = str(unit.get("id", "")).strip()
        if not uid:
            continue
        if uid not in by_id:
            by_id[uid] = unit
            continue
        old = by_id[uid]
        new_conf = _safe_float(unit.get("confidence"), 0.0)
        old_conf = _safe_float(old.get("confidence"), 0.0)
        winner = unit if new_conf >= old_conf else old
        loser = old if winner is unit else unit

        # Merge evidence samples/examples.
        winner_samples = int(_safe_float(winner.get("evidence", {}).get("samples"), 0.0))
        loser_samples = int(_safe_float(loser.get("evidence", {}).get("samples"), 0.0))
        winner["evidence"]["samples"] = winner_samples + loser_samples
        winner_examples = winner.get("evidence", {}).get("examples", [])
        loser_examples = loser.get("evidence", {}).get("examples", [])
        merged_examples = list(dict.fromkeys([*(winner_examples or []), *(loser_examples or [])]))
        winner["evidence"]["examples"] = merged_examples[:20]
        by_id[uid] = winner
    return sorted(by_id.values(), key=lambda x: (x.get("view", ""), x.get("id", "")))


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Map NoStall artifacts into ConceptUnit JSONL.")
    parser.add_argument("--law-dir", default="no_stall/ab_test", help="Directory containing law*.json files")
    parser.add_argument("--concept-pool", default="no_stall/concept_digger/concept_pool.jsonl")
    parser.add_argument("--causal-adoption", default="no_stall/research/causal_adoption_report.jsonl")
    parser.add_argument("--mini-math", default="no_stall/mini_math/mini_math_results.jsonl")
    parser.add_argument("--mini-behavior", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--output", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--summary-out", default="no_stall/research/concept_units_summary.json")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    law_dir = Path(args.law_dir)
    law_files = sorted(law_dir.glob("law*.json")) if law_dir.exists() else []

    all_units: List[Dict[str, Any]] = []
    all_units.extend(map_law_files(_iter_law_files(law_files)))
    all_units.extend(map_concept_pool(Path(args.concept_pool)))
    all_units.extend(map_causal_adoption(Path(args.causal_adoption)))
    all_units.extend(map_mini_math(Path(args.mini_math)))
    all_units.extend(map_mini_behavior(Path(args.mini_behavior)))

    merged = dedupe_and_merge(all_units)
    write_jsonl(Path(args.output), merged)

    by_view = {"structure": 0, "causal": 0, "phenomenon": 0}
    for row in merged:
        view = str(row.get("view", ""))
        if view in by_view:
            by_view[view] += 1

    summary = {
        "generated_utc": _now_utc(),
        "output": args.output,
        "total_units": len(merged),
        "by_view": by_view,
        "sources": {
            "law_files": len(list(_iter_law_files(law_files))),
            "concept_pool": Path(args.concept_pool).exists(),
            "causal_adoption": Path(args.causal_adoption).exists(),
            "mini_math": Path(args.mini_math).exists(),
            "mini_behavior": Path(args.mini_behavior).exists(),
        },
    }
    summary_path = Path(args.summary_out)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
