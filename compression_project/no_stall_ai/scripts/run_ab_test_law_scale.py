"""
Run AB tests for law_scale values by scaling the PoC law's proj_scalar,
injecting forecast decisions, running the loop, and collecting artifacts.

Usage: python scripts/run_ab_test_law_scale.py
"""
import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
LAW_PATH = ROOT / "artifacts" / "poc_5x3_law.json"
LAW_BACKUP = ROOT / "artifacts" / "poc_5x3_law.json.bak"
DECISION_SCRIPT = ROOT / "scripts" / "inject_decision_with_forecast_fallback.py"
LOOP_MODULE = "-m"
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")

scales = [0.1, 0.25, 0.5]
cycles_each = 20
OUT_DIR = ROOT / "artifacts" / "ab_tests"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# backup existing law file
orig = None
if LAW_PATH.exists():
    LAW_PATH.rename(LAW_BACKUP)
    backed = True
else:
    backed = False

# create a base law if backup exists or create default
base_proj = 0.0
if backed:
    try:
        j = json.loads(LAW_BACKUP.read_text(encoding='utf-8'))
        base_proj = float(j.get('proj_scalar', 0.0))
    except Exception:
        base_proj = 0.0
else:
    base_proj = 0.25

print(f"Starting AB tests at {datetime.utcnow().isoformat()}Z\nbase_proj={base_proj}")

try:
    for s in scales:
        scaled_dir = OUT_DIR / f"scale_{s}"
        scaled_dir.mkdir(parents=True, exist_ok=True)
        # write scaled law
        new_proj = base_proj * s
        law_payload = {"proj_scalar": new_proj}
        LAW_PATH.write_text(json.dumps(law_payload, ensure_ascii=False, indent=2) + "\n", encoding='utf-8')
        print(f"Wrote scaled law proj_scalar={new_proj} for scale={s}")

        # clear loop history/state to isolate run
        state = ROOT / "no_stall" / "loop" / "loop_state_v01.json"
        hist = ROOT / "no_stall" / "loop" / "loop_history_v01.jsonl"
        if state.exists():
            state.unlink()
        if hist.exists():
            hist.unlink()

        for i in range(1, cycles_each + 1):
            print(f"Scale {s} - cycle {i}")
            # inject forecast decision
            subprocess.run([PY, str(DECISION_SCRIPT)], check=False)
            # run the loop as module
            subprocess.run([PY, "-m", "no_stall.loop.run_civilization_loop_v01", "--output-json", str(scaled_dir / f"run_cycle_{i}.json")], check=False)
            # generate scheduler plan artifact for this cycle
            subprocess.run([PY, "-m", "no_stall.scheduler.build_scheduler_plan", "--output-json", str(scaled_dir / f"scheduler_plan_cycle_{i}.json")], check=False)

        print(f"Finished scale {s} -> outputs in {scaled_dir}")

finally:
    # restore original law
    if backed and LAW_BACKUP.exists():
        LAW_PATH.unlink(missing_ok=True)
        LAW_BACKUP.rename(LAW_PATH)
        print("Restored original law file")
    else:
        # remove temporary law file
        if LAW_PATH.exists():
            LAW_PATH.unlink()
        print("Removed temporary law file")

print("AB tests complete")
