"""
Run a simple A/B test for the localized nonlinear heal model.

Group A: baseline (local model disabled)
Group B: local model enabled with p=1.5, a=0.4, scale=1.0

Saves per-cycle artifacts under `artifacts/ab_local_heal/A` and `artifacts/ab_local_heal/B`.

Usage: python scripts/run_ab_local_heal.py
"""
import os
import subprocess
import shutil
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
DECISION_SCRIPT = ROOT / "scripts" / "inject_decision_with_forecast_fallback.py"
OUT_DIR = ROOT / "artifacts" / "ab_local_heal"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# loop module and scheduler builder
LOOP_MOD = "-m"
LOOP_TARGET = "no_stall.loop.run_civilization_loop_v01"
SCHED_TARGET = "-m"
SCHED_MOD = "no_stall.scheduler.build_scheduler_plan"

cycles = 12

def clear_loop_state():
    state = ROOT / "no_stall" / "loop" / "loop_state_v01.json"
    hist = ROOT / "no_stall" / "loop" / "loop_history_v01.jsonl"
    for p in (state, hist):
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass

def run_group(name: str, env_overrides: dict):
    dest = OUT_DIR / name
    dest.mkdir(parents=True, exist_ok=True)
    # isolate state
    clear_loop_state()

    for i in range(1, cycles + 1):
        print(f"[{name}] cycle {i}/{cycles}")
        # inject decision (best-effort)
        try:
            subprocess.run([PY, str(DECISION_SCRIPT)], check=False, env=os.environ)
        except Exception:
            pass

        # run loop
        env = os.environ.copy()
        env.update({k: str(v) for k, v in env_overrides.items()})
        out_cycle = dest / f"run_cycle_{i}.json"
        subprocess.run([PY, "-m", LOOP_TARGET, "--output-json", str(out_cycle)], check=False, env=env)

        # scheduler plan artifact
        out_sched = dest / f"scheduler_plan_cycle_{i}.json"
        subprocess.run([PY, "-m", "no_stall.scheduler.build_scheduler_plan", "--output-json", str(out_sched)], check=False, env=env)

    print(f"Finished group {name} -> outputs in {dest}")


def main():
    print("Starting A/B local-heal test (cycles=", cycles, ")")

    # Group A: baseline (ensure local model env disabled)
    run_group("A_baseline", {
        "NO_STALL_USE_LOCAL_HEAL_MODEL": "0",
        "NO_STALL_DRIFT_COUPLING_K": "0",
    })

    # Group B: local model enabled
    run_group("B_local_model", {
        "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
        "NO_STALL_LOCAL_HEAL_P": "1.5",
        "NO_STALL_LOCAL_HEAL_A": "0.4",
        "NO_STALL_LOCAL_HEAL_SCALE": "1.0",
        "NO_STALL_DRIFT_COUPLING_K": "0.05",
    })

    print("A/B local-heal test complete.")


if __name__ == "__main__":
    main()
