#!/usr/bin/env python3
import json
import random
from pathlib import Path
import importlib.util
from pathlib import Path as _P
spec = importlib.util.spec_from_file_location('drift_forecast', str(_P(__file__).resolve().parents[1] / 'drift_forecast.py'))
drift_forecast = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drift_forecast)

OUT = []
HISTORY = []

for i in range(50):
    f = drift_forecast.forecast_drift(HISTORY)
    # simulate actual: small random noise around forecast
    noise = random.uniform(-0.05, 0.05)
    actual = max(0.0, min(1.0, f['forecast_drift'] + noise))
    fb = {
        'forecast_drift': f['forecast_drift'],
        'drift_final': actual,
        'forecast_confidence': f.get('forecast_confidence'),
        'recommended_heal_factor': f.get('recommended_heal_factor')
    }
    drift_forecast.ingest_feedback(fb)
    state = drift_forecast.get_model_state()
    OUT.append({'cycle': i, 'forecast': f, 'actual': actual, 'model_state': state})

    prev = HISTORY[-1]['drift_final'] if HISTORY else 0.0
    HISTORY.append({'drift_final': actual,
                    'refine_iterations': random.uniform(0,1),
                    'drift_ratio': random.uniform(0,1),
                    'zero_stability': random.uniform(0,1),
                    'drift_delta': actual - prev})
    if len(HISTORY) > 30:
        HISTORY = HISTORY[-30:]

outp = Path('artifacts/run_loop_sim.json')
outp.parent.mkdir(exist_ok=True)
outp.write_text(json.dumps(OUT, indent=2), encoding='utf-8')
print('Wrote', outp)
