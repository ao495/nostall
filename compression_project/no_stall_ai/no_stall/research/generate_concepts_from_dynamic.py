"""Generate ConceptUnit entries from dynamic logs (math/behavior/persona)."""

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


def _safe_int(v: Any, d: int = 0) -> int:
    try:
        if v is None:
            return d
        return int(v)
    except (TypeError, ValueError):
        return d


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    view: str,
    name: str,
    summary: str,
    domain: List[str],
    boundary: str,
    source_label: str,
    confidence: float,
    effect: float = 0.0,
    delta: float = 0.0,
    requires: List[str] | None = None,
) -> Dict[str, Any]:
    req = requires or []
    return {
        "id": _concept_id(view, name, summary),
        "view": view,
        "concept": {"name": name, "summary": summary},
        "constraints": {
            "domain": domain,
            "requires": req,
            "excludes": [],
            "boundary": boundary,
            "links": {
                "domain": [{"from": source_label, "expr": x} for x in domain],
                "requires": [{"from": source_label, "expr": x} for x in req],
                "excludes": [],
                "boundary": [{"from": source_label, "expr": x.strip()} for x in boundary.split(";") if x.strip()],
            },
        },
        "evidence": {
            "samples": 1,
            "examples": [source_label],
            "metrics": {"effect_size": effect, "correlation": 0.0, "delta_mean": delta},
        },
        "confidence": max(0.0, min(1.0, confidence)),
        "contradictions": [],
        "constraint_sources": [source_label],
        "source": {"generator": "generate_concepts_from_dynamic", "timestamp": _now_utc(), "pipeline": "dynamic"},
    }


def from_math(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(_read_jsonl(path)):
        growth = str(row.get("growth_pattern", "irregular"))
        mono = str(row.get("monotonicity", "none"))
        depth = _safe_int(row.get("exploration_depth"), _safe_int(row.get("length"), 0))
        halt_like = bool(row.get("halt_like", False))
        source = f"mini_math:{idx}"
        out.append(
            _mk_unit(
                view="phenomenon",
                name=f"math_dynamics:{growth}:{mono}",
                summary=f"Math run shows growth={growth}, monotonicity={mono}, halt_like={halt_like}.",
                domain=["mini_math", "dynamic_system"],
                boundary=f"depth={depth};halt_like={str(halt_like).lower()}",
                source_label=source,
                confidence=0.58,
                effect=1.0 if halt_like else 0.2,
                delta=float(depth),
                requires=[f"growth:{growth}", f"mono:{mono}"],
            )
        )
    return out


def from_behavior(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(_read_jsonl(path)):
        mini = str(row.get("mini_id", "mini_unknown"))
        latency = _safe_float(row.get("latency"), 0.0)
        variability = _safe_float(row.get("outcome_variability"), 0.0)
        retry = _safe_int(row.get("retry_count"), 0)
        source = f"mini_behavior:{idx}"
        out.append(
            _mk_unit(
                view="phenomenon",
                name=f"behavior_profile:{mini}",
                summary=f"Behavior profile: latency={latency:.4f}, variability={variability:.4f}, retry={retry}.",
                domain=["mini_behavior", "dynamic_system"],
                boundary=f"latency={latency:.4f};variability={variability:.4f};retry={retry}",
                source_label=source,
                confidence=max(0.2, min(0.95, 1.0 - variability)),
                effect=max(0.0, 1.0 - variability),
                delta=latency,
                requires=[f"mini:{mini}"],
            )
        )
    return out


def from_persona(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(_read_jsonl(path)):
        mini = str(row.get("mini_id", "mini_unknown"))
        persona = str(row.get("primary_persona") or "unknown")
        stable = _safe_float(row.get("Stable"), 0.0)
        deep = _safe_float(row.get("Deep"), 0.0)
        source = f"persona_history:{idx}"
        out.append(
            _mk_unit(
                view="structure",
                name=f"persona_anchor:{mini}:{persona}",
                summary=f"Persona anchor for {mini}: {persona}.",
                domain=["mini_behavior", "persona_model"],
                boundary=f"stable={stable:.4f};deep={deep:.4f}",
                source_label=source,
                confidence=max(0.2, min(0.95, (stable + deep) / 2.0)),
                effect=(stable + deep) / 2.0,
                delta=deep - stable,
                requires=[f"persona:{persona}", f"mini:{mini}"],
            )
        )
    return out


def generate_dynamic(math_jsonl: Path, behavior_jsonl: Path, persona_jsonl: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    out.extend(from_math(math_jsonl))
    out.extend(from_behavior(behavior_jsonl))
    out.extend(from_persona(persona_jsonl))
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate concepts from dynamic logs.")
    parser.add_argument("--math-jsonl", default="no_stall/mini_math/mini_math_results.jsonl")
    parser.add_argument("--behavior-jsonl", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--persona-jsonl", default="no_stall/mini_behavior/persona_history.jsonl")
    parser.add_argument("--output", default="no_stall/research/generated_from_dynamic.jsonl")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    rows = generate_dynamic(Path(args.math_jsonl), Path(args.behavior_jsonl), Path(args.persona_jsonl))
    _write_jsonl(Path(args.output), rows)
    summary = {
        "generated_utc": _now_utc(),
        "math_jsonl": args.math_jsonl,
        "behavior_jsonl": args.behavior_jsonl,
        "persona_jsonl": args.persona_jsonl,
        "output": args.output,
        "count": len(rows),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
