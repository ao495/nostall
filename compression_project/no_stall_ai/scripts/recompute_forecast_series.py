"""
Recompute drift_forecast outputs by converting run_loop_full_history.jsonl into history records
and calling `drift_forecast.forecast_drift` for each cycle.
Writes: artifacts/run_loop_full_recomputed_forecast_series.json
"""
import json
from pathlib import Path
from statistics import mean

IN = Path('artifacts/run_loop_full_history.jsonl')
OUT = Path('artifacts/run_loop_full_recomputed_forecast_series.json')

import importlib.util
from pathlib import Path as _P

# Load drift_forecast module by path to avoid import issues
df_path = _P(__file__).resolve().parents[1] / 'drift_forecast.py'
spec = importlib.util.spec_from_file_location('drift_forecast', str(df_path))
df = importlib.util.module_from_spec(spec)
spec.loader.exec_module(df)
forecast_drift = df.forecast_drift


def safe_get(d, path, default=None):
    cur = d
    for p in path.split('.'):
        if not isinstance(cur, dict):
            return default
        cur = cur.get(p, default)
    return cur


def build_record(entry):
    ss = entry
    zsum = ss.get('zero_inference_refine_summary', {})
    zh = ss.get('zero_inference_refine_history', [])
    drift_final = zsum.get('final_drift') if isinstance(zsum, dict) else None
    if drift_final is None:
        drift_final = ss.get('zero_drift')
    drift_initial = zsum.get('initial_drift') if isinstance(zsum, dict) else None
    refine_iterations = zsum.get('iterations') if isinstance(zsum, dict) else None
    drift_delta = zsum.get('drift_delta') if isinstance(zsum, dict) else None
    # drift_ratio: relative change
    try:
        if drift_initial and drift_initial != 0:
            drift_ratio = (drift_final - drift_initial) / abs(drift_initial)
        else:
            drift_ratio = 0.0
    except Exception:
        drift_ratio = 0.0
    # zero_stability: mean stability from refine_history or fallback
    stab_vals = [h.get('stability') for h in zh if isinstance(h, dict) and 'stability' in h]
    zero_stability = mean(stab_vals) if stab_vals else ss.get('zero_stability')
    return {
        'drift_final': drift_final,
        'drift_initial': drift_initial,
        'refine_iterations': refine_iterations or (len(zh) if isinstance(zh, list) else 0),
        'drift_delta': drift_delta or 0.0,
        'drift_ratio': drift_ratio or 0.0,
        'zero_stability': zero_stability or 0.0
    }


def main():
    lines = [l for l in IN.read_text(encoding='utf-8').splitlines() if l.strip()]
    entries = [json.loads(l) for l in lines]
    history = []
    series = []
    for i,entry in enumerate(entries):
        rec = build_record(entry)
        # append to history so forecast uses up-to-date data
        history.append(rec)
        # call forecast_drift with full history so far
        try:
            f = forecast_drift(history)
        except Exception as e:
            f = {'error': str(e)}
        series.append({'cycle': entry.get('cycle_id') or entry.get('cycle'), 'forecast': f})
    OUT.write_text(json.dumps({'series': series}, indent=2), encoding='utf-8')
    print('Wrote', OUT)

if __name__ == '__main__':
    main()
