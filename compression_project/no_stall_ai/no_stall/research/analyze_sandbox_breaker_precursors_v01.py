from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _classify_jump_type(row: Dict[str, Any]) -> str:
    after_d = bool(row.get("after_destruction", False))
    after_c = bool(row.get("after_dominance_change", False))
    if after_c and after_d:
        return "C_AND_D_TO_M"
    if after_c:
        return "C_TO_M"
    if after_d:
        return "D_TO_M"
    return "OTHER"


def analyze_sandbox_breaker_precursors_v01(
    *,
    benchmark_dir: str,
    output_json: str,
    output_csv: str,
    late_cycle_threshold: int = 6,
    recent_window: int = 2,
) -> Dict[str, Any]:
    root = Path(benchmark_dir)
    jump_files = sorted(root.rglob("jump_events_v01.json"))

    table_rows: List[Dict[str, Any]] = []
    for jump_file in jump_files:
        seed = jump_file.parent.name
        event_log = jump_file.parent / "sandbox_breaker_event_log_v01.jsonl"
        event_rows = _read_jsonl(event_log)
        by_gen = {int(_safe_int(r.get("generation", 0), 0)): r for r in event_rows}
        max_cycle = max(by_gen.keys(), default=0)
        payload = _read_json(jump_file)
        micro_events = payload.get("micro_events", [])
        if not isinstance(micro_events, list):
            micro_events = []

        for ev in micro_events:
            if not isinstance(ev, dict):
                continue
            cycle = int(_safe_int(ev.get("cycle", 0), 0))
            prev1 = by_gen.get(cycle - 1, {})
            prev2 = by_gen.get(cycle - 2, {})
            recent_change = False
            for k in range(1, max(1, int(recent_window)) + 1):
                recent_change = recent_change or bool(by_gen.get(cycle - k, {}).get("dominance_change", False))

            row = {
                "seed": seed,
                "jump_cycle": cycle,
                "jump_type": _classify_jump_type(ev),
                "jump_gain": round(_safe_float(ev.get("gain", 0.0), 0.0), 6),
                "jump_sandbox": str(ev.get("sandbox", "")),
                "jump_after_destruction": bool(ev.get("after_destruction", False)),
                "jump_after_dominance_change": bool(ev.get("after_dominance_change", False)),
                "cycle_position_ratio": round((cycle / max(1, max_cycle)), 6),
                "late_cycle": bool(cycle >= int(late_cycle_threshold)),
                "prev_entropy_t1": round(_safe_float(prev1.get("exploration_entropy", 0.0), 0.0), 6),
                "prev_entropy_t2": round(_safe_float(prev2.get("exploration_entropy", 0.0), 0.0), 6),
                "prev_destruction_count_t1": int(_safe_int(prev1.get("destruction_count_cycle", 0), 0)),
                "prev_destruction_count_t2": int(_safe_int(prev2.get("destruction_count_cycle", 0), 0)),
                "prev_settling_window_active_t1": bool(prev1.get("settling_window_active", False)),
                "prev_settling_window_active_t2": bool(prev2.get("settling_window_active", False)),
                "prev_dominance_change_recent": bool(recent_change),
                "prev_sandbox_dominance_t1": str(prev1.get("sandbox_dominance", "")),
                "prev_sandbox_dominance_t2": str(prev2.get("sandbox_dominance", "")),
                "event_log_path": str(event_log),
                "jump_file_path": str(jump_file),
            }
            table_rows.append(row)

    by_type: Dict[str, Dict[str, Any]] = {}
    for row in table_rows:
        jt = str(row.get("jump_type", "OTHER"))
        bucket = by_type.setdefault(
            jt,
            {
                "count": 0,
                "jump_cycle": [],
                "jump_gain": [],
                "prev_entropy_t1": [],
                "prev_entropy_t2": [],
                "prev_destruction_count_t1": [],
                "prev_destruction_count_t2": [],
                "late_cycle": 0,
                "prev_dominance_change_recent": 0,
                "prev_settling_window_active_t1": 0,
            },
        )
        bucket["count"] += 1
        bucket["jump_cycle"].append(_safe_float(row.get("jump_cycle", 0), 0.0))
        bucket["jump_gain"].append(_safe_float(row.get("jump_gain", 0.0), 0.0))
        bucket["prev_entropy_t1"].append(_safe_float(row.get("prev_entropy_t1", 0.0), 0.0))
        bucket["prev_entropy_t2"].append(_safe_float(row.get("prev_entropy_t2", 0.0), 0.0))
        bucket["prev_destruction_count_t1"].append(_safe_float(row.get("prev_destruction_count_t1", 0), 0.0))
        bucket["prev_destruction_count_t2"].append(_safe_float(row.get("prev_destruction_count_t2", 0), 0.0))
        bucket["late_cycle"] += 1 if bool(row.get("late_cycle", False)) else 0
        bucket["prev_dominance_change_recent"] += 1 if bool(row.get("prev_dominance_change_recent", False)) else 0
        bucket["prev_settling_window_active_t1"] += 1 if bool(row.get("prev_settling_window_active_t1", False)) else 0

    summary_by_type: Dict[str, Any] = {}
    for jt, b in by_type.items():
        n = max(1, int(b["count"]))
        summary_by_type[jt] = {
            "count": int(b["count"]),
            "mean_jump_cycle": round(_mean(b["jump_cycle"]), 6),
            "mean_jump_gain": round(_mean(b["jump_gain"]), 6),
            "mean_prev_entropy_t1": round(_mean(b["prev_entropy_t1"]), 6),
            "mean_prev_entropy_t2": round(_mean(b["prev_entropy_t2"]), 6),
            "mean_prev_destruction_count_t1": round(_mean(b["prev_destruction_count_t1"]), 6),
            "mean_prev_destruction_count_t2": round(_mean(b["prev_destruction_count_t2"]), 6),
            "late_cycle_ratio": round(int(b["late_cycle"]) / n, 6),
            "prev_dominance_change_recent_ratio": round(int(b["prev_dominance_change_recent"]) / n, 6),
            "prev_settling_window_active_t1_ratio": round(int(b["prev_settling_window_active_t1"]) / n, 6),
        }

    payload = {
        "version": "v0.1",
        "config": {
            "benchmark_dir": str(root),
            "late_cycle_threshold": int(late_cycle_threshold),
            "recent_window": int(recent_window),
        },
        "kpi": {
            "jump_event_count": len(table_rows),
            "jump_file_count": len(jump_files),
        },
        "by_jump_type": summary_by_type,
        "artifacts": {
            "output_json": str(output_json),
            "output_csv": str(output_csv),
        },
    }

    out_json = Path(output_json)
    out_csv = Path(output_csv)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    keys = [
        "seed",
        "jump_cycle",
        "jump_type",
        "jump_gain",
        "jump_sandbox",
        "jump_after_destruction",
        "jump_after_dominance_change",
        "cycle_position_ratio",
        "late_cycle",
        "prev_entropy_t1",
        "prev_entropy_t2",
        "prev_destruction_count_t1",
        "prev_destruction_count_t2",
        "prev_settling_window_active_t1",
        "prev_settling_window_active_t2",
        "prev_dominance_change_recent",
        "prev_sandbox_dominance_t1",
        "prev_sandbox_dominance_t2",
        "event_log_path",
        "jump_file_path",
    ]
    with out_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=keys)
        writer.writeheader()
        for row in table_rows:
            writer.writerow({k: row.get(k, "") for k in keys})
    return payload


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Analyze C->M vs D->M precursors from sandbox breaker logs")
    p.add_argument("--benchmark-dir", required=True)
    p.add_argument("--output-json", default="no_stall/research/sandbox_breaker/precursor_summary_v01.json")
    p.add_argument("--output-csv", default="no_stall/research/sandbox_breaker/precursor_table_v01.csv")
    p.add_argument("--late-cycle-threshold", type=int, default=6)
    p.add_argument("--recent-window", type=int, default=2)
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = analyze_sandbox_breaker_precursors_v01(
        benchmark_dir=args.benchmark_dir,
        output_json=args.output_json,
        output_csv=args.output_csv,
        late_cycle_threshold=args.late_cycle_threshold,
        recent_window=args.recent_window,
    )
    print(
        json.dumps(
            {
                "jump_event_count": payload.get("kpi", {}).get("jump_event_count", 0),
                "jump_file_count": payload.get("kpi", {}).get("jump_file_count", 0),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
