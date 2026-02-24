#!/usr/bin/env python3
"""Prototype a localized non-linear heal model: nonlinear term decays with exp(-drift).

Model: heal_model = base + slope*drift + scale * a * (drift**p) * exp(-drift)

Outputs:
 - local_nonlinear_p{p}_a{a}.png
 - local_nonlinear_comparison.csv
"""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'artifacts' / 'law_drift_summary'
IN_CSV = OUT_DIR / 'law_drift_sensitivity.csv'
OUT_DIR.mkdir(parents=True, exist_ok=True)

if not IN_CSV.exists():
    raise SystemExit(f"Missing input CSV: {IN_CSV}")

df = pd.read_csv(IN_CSV)
df['drift_requested'] = df['drift_requested'].astype(float)
df['scale'] = df['scale'].astype(float)

# Fit linear slope per scale using polyfit
slopes = {}
bases = {}
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    x = sub_s['drift_requested'].values
    y = sub_s['mean_heal_priority'].values
    if len(x) < 2:
        slopes[scale] = 0.0
        bases[scale] = float(y[0]) if len(y) else 0.0
        continue
    m, c = np.polyfit(x, y, 1)
    slopes[scale] = float(m)
    bases[scale] = float(y[0])

# model params (tunable)
p = 2.0
a_param = 0.6

rows = []
plt.figure(figsize=(10,6))
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    x = sub_s['drift_requested'].values
    y_obs = sub_s['mean_heal_priority'].values
    base = bases[scale]
    slope = slopes[scale]
    nonlinear = (x ** p) * np.exp(-x)
    y_model = base + slope * x + a_param * float(scale) * nonlinear
    rows.append(pd.DataFrame({'scale': scale, 'drift': x, 'heal_model': y_model, 'heal_obs': y_obs}))
    plt.plot(x, y_obs, label=f'obs scale={int(scale)}', linewidth=1.5)
    plt.plot(x, y_model, '--', label=f'model scale={int(scale)}', linewidth=1.2)

plt.xlabel('drift')
plt.ylabel('mean_heal_priority')
plt.title(f'Localized Nonlinear Model (p={p}, a={a_param})')
plt.legend(ncol=2)
plt.grid(True, alpha=0.3)
out_png = OUT_DIR / f'local_nonlinear_p{p}_a{a_param}.png'
plt.tight_layout()
plt.savefig(out_png, dpi=150)
plt.close()

pd.concat(rows, ignore_index=True).to_csv(OUT_DIR / 'local_nonlinear_comparison.csv', index=False)
print('Wrote:', out_png)
print('Wrote:', OUT_DIR / 'local_nonlinear_comparison.csv')
