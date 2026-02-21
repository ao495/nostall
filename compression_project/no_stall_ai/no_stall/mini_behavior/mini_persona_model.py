"""Build mini persona profiles from behavior logs."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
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


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _score_profile(avg: Dict[str, float]) -> Dict[str, float]:
    stable = _clamp(1.0 - avg["outcome_variability"])
    deep = _clamp(avg["reasoning_depth"] / 12.0)
    fast = _clamp(1.0 - (avg["latency"] / 0.6))
    robust = _clamp(1.0 - avg["drift_sensitivity"])
    return {
        "Stable": round(stable, 6),
        "Deep": round(deep, 6),
        "Fast": round(fast, 6),
        "Robust": round(robust, 6),
    }


def _primary_persona(scores: Dict[str, float]) -> str:
    return max(scores.items(), key=lambda item: item[1])[0]


def build_profiles(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mini: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        mini_id = str(row.get("mini_id", "mini_unknown"))
        by_mini[mini_id].append(row)

    profiles = []
    persona_dist: Dict[str, int] = defaultdict(int)
    for mini_id, events in sorted(by_mini.items()):
        avg = {
            "latency": _mean([_safe_float(e.get("latency"), 0.0) for e in events]),
            "drift_sensitivity": _mean([_safe_float(e.get("drift_sensitivity"), 0.0) for e in events]),
            "retry_count": _mean([_safe_int(e.get("retry_count"), 0) for e in events]),
            "reasoning_depth": _mean([_safe_int(e.get("reasoning_depth"), 0) for e in events]),
            "redundant_step_ratio": _mean([_safe_float(e.get("redundant_step_ratio"), 0.0) for e in events]),
            "outcome_variability": _mean([_safe_float(e.get("outcome_variability"), 0.0) for e in events]),
        }
        scores = _score_profile(avg)
        primary = _primary_persona(scores)
        persona_dist[primary] += 1
        profiles.append(
            {
                "mini_id": mini_id,
                "samples": len(events),
                "avg_metrics": {k: round(v, 6) for k, v in avg.items()},
                "persona_scores": scores,
                "primary_persona": primary,
            }
        )

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "mini_profiles": profiles,
        "persona_distribution": dict(persona_dist),
        "source_rows": len(rows),
    }


def append_history(path: Path, report: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for profile in report.get("mini_profiles", []):
        rows.append(
            {
                "timestamp": report.get("generated_utc"),
                "mini_id": profile.get("mini_id"),
                "primary_persona": profile.get("primary_persona"),
                **profile.get("persona_scores", {}),
            }
        )
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build mini persona model from behavior logs.")
    parser.add_argument("--input", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--output", default="no_stall/mini_behavior/persona_profiles.json")
    parser.add_argument("--history-jsonl", default="no_stall/mini_behavior/persona_history.jsonl")
    args = parser.parse_args()

    rows = _read_jsonl(Path(args.input))
    if not rows:
        raise SystemExit(f"No behavior rows found: {args.input}")

    report = build_profiles(rows)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_history(Path(args.history_jsonl), report)

    print(f"persona_output={out}")
    print(f"history_jsonl={args.history_jsonl}")
    print(f"mini_profiles={len(report.get('mini_profiles', []))}")


if __name__ == "__main__":
    main()
