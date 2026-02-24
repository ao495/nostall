#!/usr/bin/env python3
"""
Run runner for long experiments (dry-run or full run).
Usage:
  python scripts/run200_runner.py --cycles 5
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "run200"
ART.mkdir(parents=True, exist_ok=True)
DECISION_SCRIPT = ROOT / "scripts" / "inject_decision_with_forecast_fallback.py"

LOOP_MODULE = "no_stall.loop.run_civilization_loop_v01"
SCHED_MODULE = "no_stall.scheduler.build_scheduler_plan"


def clear_loop_state():
    s = ROOT / "no_stall" / "loop" / "loop_state_v01.json"
    h = ROOT / "no_stall" / "loop" / "loop_history_v01.jsonl"
    try:
        if s.exists():
            s.unlink()
        if h.exists():
            h.unlink()
    except Exception:
        pass


def run_cycle(i, python_exe):
    out_run = ART / f"cycle_{i:03}.json"
    out_sched = ART / f"scheduler_cycle_{i:03}.json"
    # inject decision
    subprocess.run([python_exe, str(DECISION_SCRIPT)], check=False)
    # run loop
    subprocess.run([python_exe, "-m", LOOP_MODULE, "--output-json", str(out_run)], check=False)
    # run scheduler plan
    subprocess.run([python_exe, "-m", SCHED_MODULE, "--output-json", str(out_sched)], check=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cycles", type=int, default=200)
    p.add_argument("--clear", action="store_true", help="clear loop state/history before run")
    args = p.parse_args()

    python_exe = sys.executable

    if args.clear:
        clear_loop_state()

    start = datetime.utcnow().isoformat() + "Z"
    meta = {"start": start, "cycles": args.cycles}
    (ART / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    for i in range(1, args.cycles + 1):
        print(f"Running cycle {i}/{args.cycles}")
        run_cycle(i, python_exe)

    end = datetime.utcnow().isoformat() + "Z"
    meta["end"] = end
    (ART / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Run complete. artifacts in", ART)


if __name__ == '__main__':
    main()
