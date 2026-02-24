"""Run fine k-sweep A/B experiments around 0.05 (0.045, 0.05, 0.055).

Outputs saved under `artifacts/k_fine_sweep/k_{k}`.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
OUT_ROOT = ROOT / "artifacts" / "k_fine_sweep"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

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

def run_group(dest: Path, env_overrides: dict):
    dest.mkdir(parents=True, exist_ok=True)
    clear_loop_state()
    for i in range(1, cycles + 1):
        print(f"[{dest.name}] cycle {i}/{cycles}")
        try:
            subprocess.run([PY, str(ROOT / 'scripts' / 'inject_decision_with_forecast_fallback.py')], check=False, env=os.environ)
        except Exception:
            pass
        env = os.environ.copy()
        env.update({k: str(v) for k, v in env_overrides.items()})
        out_cycle = dest / f"run_cycle_{i}.json"
        subprocess.run([PY, "-m", "no_stall.loop.run_civilization_loop_v01", "--output-json", str(out_cycle)], check=False, env=env)
        out_sched = dest / f"scheduler_plan_cycle_{i}.json"
        subprocess.run([PY, "-m", "no_stall.scheduler.build_scheduler_plan", "--output-json", str(out_sched)], check=False, env=env)

def run_k(k_value: float):
    base = OUT_ROOT / f"k_{k_value:.3f}"
    run_group(base / "A_baseline", {"NO_STALL_USE_LOCAL_HEAL_MODEL": "0", "NO_STALL_DRIFT_COUPLING_K": "0"})
    run_group(base / "B_local_model", {
        "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
        "NO_STALL_LOCAL_HEAL_P": "1.5",
        "NO_STALL_LOCAL_HEAL_A": "0.4",
        "NO_STALL_LOCAL_HEAL_SCALE": "1.0",
        "NO_STALL_DRIFT_COUPLING_K": str(k_value),
    })

def main():
    ks = [0.045, 0.05, 0.055]
    print("Starting fine k-sweep:", ks)
    for k in ks:
        print(f"Running k={k}")
        run_k(k)
    print("fine k-sweep complete. Outputs in:", OUT_ROOT)

if __name__ == '__main__':
    main()
