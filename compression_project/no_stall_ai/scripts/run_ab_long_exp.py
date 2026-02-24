"""Run long A/B comparison: linear (A) vs exponential (B k=1.05) for 100 cycles.

Outputs to `artifacts/ab_long_exp_k1_05/A_linear` and `.../B_exp_1_05`.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
OUT_ROOT = ROOT / "artifacts" / "ab_long_exp_k1_05"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

cycles = 100

def clear_loop_state():
    state = ROOT / "no_stall" / "loop" / "loop_state_v01.json"
    hist = ROOT / "no_stall" / "loop" / "loop_history_v01.jsonl"
    for p in (state, hist):
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass


def run_group(dest: Path, env_overrides: dict):
    dest.mkdir(parents=True, exist_ok=True)
    clear_loop_state()
    for i in range(1, cycles + 1):
        print(f"[{dest.name}] cycle {i}/{cycles}")
        env = os.environ.copy()
        env.update({k: str(v) for k, v in env_overrides.items()})
        out_cycle = dest / f"run_cycle_{i}.json"
        subprocess.run([PY, "-m", "no_stall.loop.run_civilization_loop_v01", "--output-json", str(out_cycle)], check=False, env=env)
        out_sched = dest / f"scheduler_plan_cycle_{i}.json"
        subprocess.run([
            PY, "-m", "no_stall.scheduler.build_scheduler_plan",
            "--civilization-loop-result-json", str(out_cycle),
            "--output-json", str(out_sched)
        ], check=False, env=env)

def main():
    # Group A: linear baseline
    run_group(OUT_ROOT / "A_linear", {
        "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
        "NO_STALL_DRIFT_COUPLING_K": "0.055",
        "NO_STALL_DRIFT_COUPLING_MODE": "linear",
    })

    # Group B: exponential k=1.05
    run_group(OUT_ROOT / "B_exp_1_05", {
        "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
        "NO_STALL_DRIFT_COUPLING_K": "1.05",
        "NO_STALL_DRIFT_COUPLING_MODE": "exp",
    })

    print("Long A/B complete. Outputs in:", OUT_ROOT)

if __name__ == '__main__':
    main()
