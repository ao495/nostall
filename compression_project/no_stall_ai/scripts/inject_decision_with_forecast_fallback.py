import json
from pathlib import Path
from datetime import datetime, timezone
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
DF_PATH = ROOT / "drift_forecast.py"
OUT_PATH = ROOT / "no_stall" / "scheduler" / "evolution_control_decision.json"

spec = importlib.util.spec_from_file_location("drift_forecast", str(DF_PATH))
mod = importlib.util.module_from_spec(spec)
loader = spec.loader
if loader is None:
    raise SystemExit("cannot load drift_forecast module")
loader.exec_module(mod)

# call forecast with empty history as fallback
try:
    forecast = mod.forecast_drift([])
except Exception as e:
    forecast = {
        "forecast_drift": 0.0,
        "forecast_confidence": 0.0,
        "risk_level": "low",
        "recommended_mode": "exploration",
        "recommended_heal_factor": 1.0,
        "bias_correction": 0.0,
        "law_bias": 0.0,
        "model_last_alpha": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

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
