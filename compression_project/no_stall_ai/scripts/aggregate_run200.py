#!/usr/bin/env python3
"""
Aggregate run200 artifacts into summary.json (basic stats).
"""
import json
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "run200"
OUT = ART / "summary.json"

runs = sorted(ART.glob('cycle_*.json'))
if not runs:
    print('no run files in', ART)
    raise SystemExit(1)

vals = {
    'drift': [],
    'final_drift': [],
    'drift_delta': [],
    'forecast_drift': [],
    'forecast_confidence': [],
    'bias_correction': [],
    'heal_priority': [],
    'law_influence': [],
}

for f in runs:
    try:
        j = json.loads(f.read_text(encoding='utf-8'))
        row = j.get('row', {})
        z = row.get('zero_inference_refine_summary', {})
        fs = row.get('forecast_summary', {})
        dt = row.get('decision_trace', {})
        hi = dt.get('heal_info', {}) if isinstance(dt, dict) else {}
        if z:
            if z.get('final_drift') is not None:
                vals['final_drift'].append(float(z.get('final_drift')))
            if z.get('drift_delta') is not None:
                vals['drift_delta'].append(float(z.get('drift_delta')))
        if fs:
            if fs.get('drift') is not None:
                vals['forecast_drift'].append(float(fs.get('drift')))
            if fs.get('confidence') is not None:
                vals['forecast_confidence'].append(float(fs.get('confidence')))
            if fs.get('bias') is not None:
                vals['bias_correction'].append(float(fs.get('bias')))
        if hi:
            if hi.get('heal_priority') is not None:
                vals['heal_priority'].append(float(hi.get('heal_priority')))
            if hi.get('law_influence') is not None:
                vals['law_influence'].append(float(hi.get('law_influence')))
    except Exception:
        continue

def stats(a):
    if not a:
        return {'n': 0}
    return {'n': len(a), 'mean': mean(a), 'std': (stdev(a) if len(a) > 1 else 0.0), 'min': min(a), 'max': max(a)}

out = {k: stats(v) for k, v in vals.items()}
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print('Wrote', OUT)
print(json.dumps(out, ensure_ascii=False, indent=2))
