#!/usr/bin/env python3
"""Compute critical drift where heal_priority reaches 110% of base (drift=0) per scale."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / 'artifacts' / 'law_drift_summary' / 'law_drift_sensitivity.csv'
OUT = ROOT / 'artifacts' / 'law_drift_summary' / 'critical_drift_estimates_up.csv'

if not IN.exists():
    raise SystemExit(f"Missing input CSV: {IN}")

df = pd.read_csv(IN)
rows = []
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    dr = sub_s['drift_requested'].values
    hp = sub_s['mean_heal_priority'].values
    base = float(hp[0])
    thresh = base * 1.10
    crit = None
    for i in range(1, len(dr)):
        if hp[i] >= thresh and hp[i-1] < thresh:
            x0, x1 = dr[i-1], dr[i]
            y0, y1 = hp[i-1], hp[i]
            if y1 == y0:
                crit = x1
            else:
                crit = x0 + (thresh - y0) * (x1 - x0) / (y1 - y0)
            break
    rows.append({'scale': float(scale), 'base_heal': base, 'threshold_110pct': thresh, 'critical_drift_up_estimate': crit})

pd.DataFrame(rows).to_csv(OUT, index=False)
print('Wrote:', OUT)
