#!/usr/bin/env python
"""Simple analysis for compression telemetry collected in media/telemetry."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import DefaultDict, Dict, List, Optional, Tuple


def _mean(samples: List[float]) -> Optional[float]:
    return sum(samples) / len(samples) if samples else None


def summarize(
    path: Path,
) -> Tuple[int, Dict[str, Dict[str, float]], Dict[str, Dict[str, float]]]:
    """Return total runs, per mode stats, per task stats."""
    total_runs = 0
    mode_stats: DefaultDict[str, Dict[str, List[float]]] = defaultdict(lambda: {"ratio": [], "ms": []})
    task_stats: DefaultDict[str, Dict[str, List[float]]] = defaultdict(lambda: {"ratio": [], "ms": []})

    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            total_runs += 1
            entry = json.loads(line)

            ratio = entry.get("reduction_ratio")
            elapsed = entry.get("elapsed_ms")
            mode = entry.get("compression_mode", "unknown")
            extra = entry.get("extra") or {}
            task_type = extra.get("task_type") or "unknown"

            if ratio is not None:
                mode_stats[mode]["ratio"].append(float(ratio))
                task_stats[task_type]["ratio"].append(float(ratio))

            if elapsed is not None:
                mode_stats[mode]["ms"].append(float(elapsed))
                task_stats[task_type]["ms"].append(float(elapsed))

    def _build_summary(
        stats: DefaultDict[str, Dict[str, List[float]]],
    ) -> Dict[str, Dict[str, float]]:
        output: Dict[str, Dict[str, float]] = {}
        for key, values in stats.items():
            ratio_avg = _mean(values["ratio"])
            ms_avg = _mean(values["ms"])
            output[key] = {}
            if ratio_avg is not None:
                output[key]["avg_ratio"] = round(ratio_avg, 4)
            if ms_avg is not None:
                output[key]["avg_ms"] = round(ms_avg, 1)
        return output

    return total_runs, _build_summary(mode_stats), _build_summary(task_stats)


def main() -> None:
    parser = argparse.ArgumentParser(description="Describe compression telemetry runs.")
    parser.add_argument(
        "--path",
        type=Path,
        default=Path("media/telemetry/compression_runs.jsonl"),
        help="Telemetry JSONL file to read.",
    )
    args = parser.parse_args()

    if not args.path.exists():
        raise SystemExit(f"Telemetry file not found: {args.path}")

    total_runs, mode_summary, task_summary = summarize(args.path)

    print("=== Compression Summary ===")
    print(f"Total runs: {total_runs}")
    if mode_summary:
        print("\nBy compression_mode:")
        for mode, stats in sorted(mode_summary.items()):
            ratio = stats.get("avg_ratio", 0.0)
            ms = stats.get("avg_ms")
            if ms is not None:
                print(f"  - {mode:20s} avg_ratio={ratio:.4f}, avg_ms={ms:.1f}")
            else:
                print(f"  - {mode:20s} avg_ratio={ratio:.4f}")
    if task_summary:
        print("\nBy task_type:")
        for task, stats in sorted(task_summary.items()):
            ratio = stats.get("avg_ratio", 0.0)
            ms = stats.get("avg_ms")
            if ms is not None:
                print(f"  - {task:20s} avg_ratio={ratio:.4f}, avg_ms={ms:.1f}")
            else:
                print(f"  - {task:20s} avg_ratio={ratio:.4f}")


if __name__ == "__main__":
    main()
