#!/usr/bin/env python3
"""Grid-search p and a for the local nonlinear model.

Model: heal_model = base + slope*drift + scale * a * (drift**p) * exp(-drift)

Outputs:
 - grid_search_results.csv
 - best_model_plot.png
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

# precompute linear fits
slopes = {}
bases = {}
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    x = sub_s['drift_requested'].values
    y = sub_s['mean_heal_priority'].values
    if len(x) < 2:
        m = 0.0
    else:
        m, c = np.polyfit(x, y, 1)
    slopes[scale] = float(m)
    bases[scale] = float(y[0])

# grid
p_list = [1.5, 2.0, 2.5, 3.0]
a_list = [0.4, 0.5, 0.6, 0.7, 0.8]

rows = []

# baseline RMSE (linear only)
preds_lin = []
for _, r in df.iterrows():
    s = r['scale']
    preds_lin.append(bases[s] + slopes[s] * r['drift_requested'])
baseline_rmse = np.sqrt(np.mean((df['mean_heal_priority'].values - np.array(preds_lin))**2))

for p in p_list:
    for a in a_list:
        preds = []
        # compute model preds and collect per-scale low-drift means
        low_means = {}
        for scale, sub in df.groupby('scale'):
            x = sub['drift_requested'].values
            base = bases[scale]
            slope = slopes[scale]
            nonlinear = (x ** p) * np.exp(-x)
            y_model = base + slope * x + a * float(scale) * nonlinear
            preds.extend(list(y_model))
            mask = x <= 1.0
            low_means[scale] = float(np.mean(y_model[mask]))
        preds = np.array(preds)
        rmse = np.sqrt(np.mean((df['mean_heal_priority'].values - preds)**2))
        separation = float(np.std(list(low_means.values())))
        score = separation / (rmse + 1e-9)
        rows.append({'p': p, 'a': a, 'rmse': rmse, 'separation': separation, 'score': score})

res = pd.DataFrame(rows).sort_values('score', ascending=False)
res.to_csv(OUT_DIR / 'grid_search_results.csv', index=False)
print('Wrote:', OUT_DIR / 'grid_search_results.csv')

# plot best
best = res.iloc[0]
p_best = best['p']
a_best = best['a']
plt.figure(figsize=(10,6))
for scale, sub in df.groupby('scale'):
    x = sub.sort_values('drift_requested')['drift_requested'].values
    y_obs = sub.sort_values('drift_requested')['mean_heal_priority'].values
    base = bases[scale]
    slope = slopes[scale]
    nonlinear = (x ** p_best) * np.exp(-x)
    y_model = base + slope * x + a_best * float(scale) * nonlinear
    plt.plot(x, y_obs, label=f'obs scale={int(scale)}')
    plt.plot(x, y_model, '--', label=f'model scale={int(scale)}')

plt.title(f'Best model p={p_best}, a={a_best} (score={best["score"]:.4f})')
plt.xlabel('drift')
plt.ylabel('heal')
plt.legend(ncol=2)
plt.grid(True, alpha=0.3)
out_png = OUT_DIR / f'grid_best_p{p_best}_a{a_best}.png'
plt.tight_layout()
plt.savefig(out_png, dpi=150)
print('Wrote:', out_png)
