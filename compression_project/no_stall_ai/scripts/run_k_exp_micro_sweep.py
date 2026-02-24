"""Run micro k sweep for exp model.

Writes outputs into `artifacts/k_exp_sweep/k_{k}/...` so existing aggregator can be reused.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
OUT_ROOT = ROOT / "artifacts" / "k_exp_sweep"
OUT_ROOT.mkdir(parents=True, exist_ok=True)

ks = [0.75, 0.85, 0.95, 1.05]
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

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run micro exp k sweep")
    parser.add_argument(
        "--k-values",
        nargs="+",
        type=float,
        default=None,
        help="Override k values (e.g. --k-values 0.9 1.0 1.05 1.1)",
    )
    return parser.parse_args()


def main():
    args = _parse_args()
    k_values = args.k_values if args.k_values else ks
    for k in k_values:
        kstr = str(k).replace('.', '_')
        base = OUT_ROOT / f"k_{kstr}"
        # A_baseline (linear at 0.055)
        run_group(base / "A_baseline", {
            "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
            "NO_STALL_DRIFT_COUPLING_K": "0.055",
            "NO_STALL_DRIFT_COUPLING_MODE": "linear",
        })

        # B_exp_{k}
        run_group(base / f"B_exp_{kstr}", {
            "NO_STALL_USE_LOCAL_HEAL_MODEL": "1",
            "NO_STALL_DRIFT_COUPLING_K": str(k),
            "NO_STALL_DRIFT_COUPLING_MODE": "exp",
        })

    print("micro k exp sweep complete. Outputs in:", OUT_ROOT)

if __name__ == '__main__':
    main()
