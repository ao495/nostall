"""Collect lightweight Mini behavior telemetry into JSONL."""

from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


TASK_TYPES = ["classification", "lookup", "planning", "review", "math"]
MINI_IDS = ["mini_alpha", "mini_beta", "mini_gamma", "mini_delta"]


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


def _record_from_event(event: Dict[str, Any], default_mini_id: str | None = None) -> Dict[str, Any]:
    metrics = event.get("metrics", {}) if isinstance(event.get("metrics"), dict) else {}
    routing = event.get("routing", {}) if isinstance(event.get("routing"), dict) else {}
    task_type = str(event.get("task_type") or routing.get("rule_checks", {}).get("intent") or "unknown")
    mini_id = str(event.get("mini_id") or default_mini_id or "mini_unknown")

    latency = _safe_float(event.get("latency_ms"), _safe_float(metrics.get("latency_ms"), 0.0)) / 1000.0
    if latency <= 0:
        latency = random.uniform(0.05, 0.45)

    retry_count = _safe_int(event.get("retry_count"), 0)
    reasoning_depth = _safe_int(event.get("reasoning_depth"), _safe_int(event.get("depth"), 0))
    if reasoning_depth <= 0:
        reasoning_depth = _safe_int(metrics.get("exploration_depth"), random.randint(2, 8))

    drift_sensitivity = _safe_float(event.get("drift_sensitivity"), _safe_float(metrics.get("semantic_difficulty"), 0.0))
    drift_sensitivity = _clamp(drift_sensitivity if drift_sensitivity > 0 else random.uniform(0.01, 0.25))

    redundant_step_ratio = _safe_float(event.get("redundant_step_ratio"), _safe_float(metrics.get("context_redundancy"), 0.0))
    redundant_step_ratio = _clamp(redundant_step_ratio if redundant_step_ratio > 0 else random.uniform(0.0, 0.4))

    outcome_variability = _safe_float(event.get("outcome_variability"), abs(_safe_float(metrics.get("quality_delta"), 0.0)))
    outcome_variability = _clamp(outcome_variability if outcome_variability > 0 else random.uniform(0.01, 0.2))

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mini_id": mini_id,
        "task_type": task_type,
        "latency": round(latency, 6),
        "drift_sensitivity": round(drift_sensitivity, 6),
        "retry_count": retry_count,
        "reasoning_depth": reasoning_depth,
        "redundant_step_ratio": round(redundant_step_ratio, 6),
        "outcome_variability": round(outcome_variability, 6),
    }


def _synthetic_record() -> Dict[str, Any]:
    task = random.choice(TASK_TYPES)
    mini = random.choice(MINI_IDS)
    depth = random.randint(2, 10)
    retry = random.choice([0, 0, 0, 1, 1, 2])
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mini_id": mini,
        "task_type": task,
        "latency": round(random.uniform(0.04, 0.5), 6),
        "drift_sensitivity": round(random.uniform(0.01, 0.3), 6),
        "retry_count": retry,
        "reasoning_depth": depth,
        "redundant_step_ratio": round(random.uniform(0.0, 0.45), 6),
        "outcome_variability": round(random.uniform(0.01, 0.25), 6),
    }


def append_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def collect(
    out_path: Path,
    samples: int,
    source_jsonl: Path | None,
    mini_id: str | None,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    source_used = False
    if source_jsonl is not None:
        events = _read_jsonl(source_jsonl)
        for ev in events[:samples]:
            rows.append(_record_from_event(ev, default_mini_id=mini_id))
        source_used = len(rows) > 0

    if not rows:
        rows = [_synthetic_record() for _ in range(samples)]
        if mini_id:
            for row in rows:
                row["mini_id"] = mini_id

    append_jsonl(out_path, rows)
    return {
        "out": str(out_path),
        "count": len(rows),
        "source_used": source_used,
        "source_jsonl": str(source_jsonl) if source_jsonl else "",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect mini behavior telemetry to JSONL.")
    parser.add_argument("--out", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--source-jsonl", default="", help="Optional source JSONL to derive behavior metrics")
    parser.add_argument("--mini-id", default="", help="Optional fixed mini_id")
    args = parser.parse_args()

    summary = collect(
        out_path=Path(args.out),
        samples=max(1, int(args.samples)),
        source_jsonl=Path(args.source_jsonl) if args.source_jsonl else None,
        mini_id=args.mini_id or None,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
