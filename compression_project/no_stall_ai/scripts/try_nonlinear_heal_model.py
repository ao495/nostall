#!/usr/bin/env python3
"""Prototype a non-linear heal model and compare to observed curves.

Model: heal_model = base + slope_lin*drift + b*(scale)*(drift**p)
Produces comparison plots and CSV for parameter tuning.
"""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import warnings

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'artifacts' / 'law_drift_summary'
IN_CSV = OUT_DIR / 'law_drift_sensitivity.csv'
OUT_DIR.mkdir(parents=True, exist_ok=True)

if not IN_CSV.exists():
    raise SystemExit(f"Missing input CSV: {IN_CSV}")

df = pd.read_csv(IN_CSV)
df['drift_requested'] = df['drift_requested'].astype(float)
df['scale'] = df['scale'].astype(float)

# fit linear slope per scale using numpy polyfit (avoids sklearn dependency)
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
    # linear fit y = m*x + c
    m, c = np.polyfit(x, y, 1)
    slopes[scale] = float(m)
    bases[scale] = float(y[0])

# prototype parameters
p = 1.5
b_param = 0.2

# generate modeled curves
model_rows = []
plt.figure(figsize=(10,6))
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    x = sub_s['drift_requested'].values
    y_obs = sub_s['mean_heal_priority'].values
    base = bases[scale]
    slope = slopes[scale]
    y_model = base + slope * x + b_param * float(scale) * (x ** p)
    model_rows.append(pd.DataFrame({'scale': scale, 'drift': x, 'heal_model': y_model, 'heal_obs': y_obs}))
    plt.plot(x, y_obs, label=f'obs scale={int(scale)}', linewidth=1.5)
    plt.plot(x, y_model, '--', label=f'model scale={int(scale)}', linewidth=1.5)

plt.xlabel('drift')
plt.ylabel('heal')
plt.title(f'Observed vs Nonlinear Model (p={p}, b={b_param})')
plt.legend(ncol=2)
plt.grid(True, alpha=0.3)
out_png = OUT_DIR / f'nonlinear_model_p{p}_b{b_param}.png'
plt.tight_layout()
plt.savefig(out_png, dpi=150)
plt.close()

pd.concat(model_rows, ignore_index=True).to_csv(OUT_DIR / 'nonlinear_model_comparison.csv', index=False)
print('Wrote:', out_png)
print('Wrote:', OUT_DIR / 'nonlinear_model_comparison.csv')
