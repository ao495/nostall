from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List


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
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _event_symbol(
    *,
    destruction_count_cycle: int,
    dominance_change: bool,
    settling_window_active: bool,
    micro_jump_count: int,
) -> str:
    # Priority: J > S > = > x > .
    if micro_jump_count > 0:
        return "J"
    if dominance_change:
        return "S"
    if settling_window_active:
        return "="
    if destruction_count_cycle > 0:
        return "x"
    return "."


def build_sandbox_breaker_jump_timeline_v01(
    *,
    benchmark_dir: str,
    output_txt: str,
    output_csv: str,
) -> Dict[str, Any]:
    root = Path(benchmark_dir) / "sandbox_breaker"
    seed_dirs = sorted([p for p in root.glob("seed_*") if p.is_dir()])
    timeline_rows: List[Dict[str, Any]] = []
    txt_lines: List[str] = []
    max_cycle = 0

    for seed_dir in seed_dirs:
        seed = seed_dir.name
        event_log_path = seed_dir / "sandbox_breaker_event_log_v01.jsonl"
        jump_path = seed_dir / "jump_events_v01.json"
        event_rows = _read_jsonl(event_log_path)
        jump_payload = _read_json(jump_path)
        micro_events = jump_payload.get("micro_events", [])
        if not isinstance(micro_events, list):
            micro_events = []

        event_by_cycle: Dict[int, Dict[str, Any]] = {}
        for row in event_rows:
            cycle = _safe_int(row.get("generation", 0), 0)
            if cycle <= 0:
                continue
            event_by_cycle[cycle] = row
            max_cycle = max(max_cycle, cycle)

        micro_by_cycle: Dict[int, List[Dict[str, Any]]] = {}
        for ev in micro_events:
            if not isinstance(ev, dict):
                continue
            cycle = _safe_int(ev.get("cycle", 0), 0)
            if cycle <= 0:
                continue
            micro_by_cycle.setdefault(cycle, []).append(ev)
            max_cycle = max(max_cycle, cycle)

        timeline = []
        local_max = max(event_by_cycle.keys() | micro_by_cycle.keys(), default=0)
        for cycle in range(1, local_max + 1):
            ev = event_by_cycle.get(cycle, {})
            jumps = micro_by_cycle.get(cycle, [])
            symbol = _event_symbol(
                destruction_count_cycle=_safe_int(ev.get("destruction_count_cycle", 0), 0),
                dominance_change=bool(ev.get("dominance_change", False)),
                settling_window_active=bool(ev.get("settling_window_active", False)),
                micro_jump_count=len(jumps),
            )
            timeline.append(symbol)
            timeline_rows.append(
                {
                    "seed": seed,
                    "cycle": cycle,
                    "symbol": symbol,
                    "destruction_count_cycle": _safe_int(ev.get("destruction_count_cycle", 0), 0),
                    "dominance_change": bool(ev.get("dominance_change", False)),
                    "settling_window_active": bool(ev.get("settling_window_active", False)),
                    "micro_jump_count": len(jumps),
                    "micro_jump_types": ",".join(
                        sorted(
                            {
                                ("C_TO_M" if bool(j.get("after_dominance_change", False)) else "")
                                or ("D_TO_M" if bool(j.get("after_destruction", False)) else "")
                                or "OTHER"
                                for j in jumps
                            }
                        )
                    ),
                }
            )
        txt_lines.append(f"{seed:<8} | {''.join(timeline)}")

    out_txt = Path(output_txt)
    out_csv = Path(output_csv)
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text("\n".join(txt_lines) + ("\n" if txt_lines else ""), encoding="utf-8")
    with out_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "seed",
                "cycle",
                "symbol",
                "destruction_count_cycle",
                "dominance_change",
                "settling_window_active",
                "micro_jump_count",
                "micro_jump_types",
            ],
        )
        writer.writeheader()
        for row in timeline_rows:
            writer.writerow(row)

    return {
        "seed_count": len(seed_dirs),
        "max_cycle": max_cycle,
        "timeline_row_count": len(timeline_rows),
        "output_txt": str(out_txt),
        "output_csv": str(out_csv),
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build sandbox breaker jump timeline map")
    p.add_argument("--benchmark-dir", required=True)
    p.add_argument("--output-txt", default="no_stall/research/sandbox_breaker/jump_timeline_map_v01.txt")
    p.add_argument("--output-csv", default="no_stall/research/sandbox_breaker/jump_timeline_map_v01.csv")
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = build_sandbox_breaker_jump_timeline_v01(
        benchmark_dir=args.benchmark_dir,
        output_txt=args.output_txt,
        output_csv=args.output_csv,
    )
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
