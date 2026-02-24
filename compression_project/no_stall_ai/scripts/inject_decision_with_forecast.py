import json
import sys
from pathlib import Path
from datetime import datetime, timezone
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
DF_PATH = ROOT / "drift_forecast.py"
HISTORY_PATH = ROOT / "no_stall" / "loop" / "loop_history_v01.jsonl"
OUT_PATH = ROOT / "no_stall" / "scheduler" / "evolution_control_decision.json"

# dynamic import
spec = importlib.util.spec_from_file_location("drift_forecast", str(DF_PATH))
mod = importlib.util.module_from_spec(spec)
loader = spec.loader
if loader is None:
    raise SystemExit("cannot load drift_forecast module")
loader.exec_module(mod)

# build history records from recent loop history if available
history = []
if HISTORY_PATH.exists():
    try:
        lines = HISTORY_PATH.read_text(encoding="utf-8").splitlines()
        for ln in lines[-20:]:
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
            except Exception:
                continue
            row = {}
            # attempt to map zero_inference_refine_summary
            zs = obj.get("zero_inference_refine_summary") if isinstance(obj.get("zero_inference_refine_summary"), dict) else {}
            zi = obj.get("zero_inference", {}) if isinstance(obj.get("zero_inference"), dict) else {}
            sensors = zi.get("sensors", {}) if isinstance(zi.get("sensors"), dict) else {}
            if zs:
                row["drift_final"] = zs.get("final_drift")
                row["drift_initial"] = zs.get("initial_drift")
                row["refine_iterations"] = zs.get("iterations")
                row["drift_delta"] = zs.get("drift_delta")
            if sensors:
                row["zero_stability"] = sensors.get("stability")
                row["drift_ratio"] = zs.get("drift_ratio") if zs.get("drift_ratio") is not None else None
            if row:
                history.append(row)
    except Exception:
        history = []

# fallback to empty history
if not history:
    history = []

# call forecast
try:
    forecast = mod.forecast_drift(history)
except Exception as e:
    print("forecast call failed:", e)
    forecast = {}

decision = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "signals": {
        "drift_forecast": forecast,
        "applied_schedule_changes": None,
        "applied_heal_actions": None,
    },
}

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
OUT_PATH.write_text(json.dumps(decision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("wrote", OUT_PATH)
print(json.dumps(forecast, ensure_ascii=False, indent=2))
