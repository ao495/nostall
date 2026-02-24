#!/usr/bin/env python3
"""Plot drift->heal curves per law scale, compute derivatives and curvature.

Outputs (artifacts/law_drift_summary/):
 - curves.png  (all curves)
 - curves.html (interactive, if plotly available)
 - derivatives.csv (per-scale dy/dx and d2/dx2)
 - curvature.png (second derivative / curvature view)
"""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'artifacts' / 'law_drift_summary'
IN_CSV = OUT_DIR / 'law_drift_sensitivity.csv'
CRIT_UP = OUT_DIR / 'critical_drift_estimates_up.csv'
CRIT = OUT_DIR / 'critical_drift_estimates.csv'

OUT_DIR.mkdir(parents=True, exist_ok=True)
if not IN_CSV.exists():
    raise SystemExit(f"Missing input CSV: {IN_CSV}")

df = pd.read_csv(IN_CSV)
df['drift_requested'] = df['drift_requested'].astype(float)
df['scale'] = df['scale'].astype(float)

# prepare aggregated derivatives storage
rows = []

plt.figure(figsize=(10,6))
for scale, sub in df.groupby('scale'):
    sub_s = sub.sort_values('drift_requested')
    x = sub_s['drift_requested'].values
    y = sub_s['mean_heal_priority'].values
    dy = np.gradient(y, x)
    d2 = np.gradient(dy, x)
    rows.append(pd.DataFrame({'scale': scale, 'drift': x, 'heal': y, 'd1': dy, 'd2': d2}))
    plt.plot(x, y, label=f'scale={int(scale)}', linewidth=2)

plt.xlabel('drift')
plt.ylabel('mean_heal_priority')
plt.title('drift → heal curves (all scales)')
plt.legend()
plt.grid(True, alpha=0.3)
curves_png = OUT_DIR / 'curves.png'
plt.tight_layout()
plt.savefig(curves_png, dpi=150)
plt.close()

# save derivatives combined
deriv_df = pd.concat(rows, ignore_index=True)
deriv_out = OUT_DIR / 'derivatives.csv'
deriv_df.to_csv(deriv_out, index=False)

# plot derivatives (d1 and curvature d2)
fig, axs = plt.subplots(2,1, figsize=(10,8), sharex=True)
for scale, sub in deriv_df.groupby('scale'):
    axs[0].plot(sub['drift'], sub['d1'], label=f'scale={int(scale)}')
    axs[1].plot(sub['drift'], sub['d2'], label=f'scale={int(scale)}')
axs[0].set_ylabel('d(heal)/d(drift)')
axs[1].set_ylabel('d2(heal)/d(drift)2')
axs[1].set_xlabel('drift')
axs[0].legend()
axs[1].legend()
axs[0].grid(True, alpha=0.3)
axs[1].grid(True, alpha=0.3)
curv_png = OUT_DIR / 'curvature.png'
plt.tight_layout()
plt.savefig(curv_png, dpi=150)
plt.close()

# attempt interactive HTML using plotly if available
try:
    import plotly.graph_objects as go
    fig = go.Figure()
    for scale, sub in df.groupby('scale'):
        sub_s = sub.sort_values('drift_requested')
        fig.add_trace(go.Scatter(x=sub_s['drift_requested'], y=sub_s['mean_heal_priority'], mode='lines+markers', name=f'scale={int(scale)}'))
    # add critical points if present
    if CRIT_UP.exists():
        cdf = pd.read_csv(CRIT_UP)
        for _, r in cdf.iterrows():
            fig.add_trace(go.Scatter(x=[r['critical_drift_up_estimate']], y=[r['threshold_110pct']], mode='markers', marker=dict(size=8, symbol='x'), name=f'crit_up_scale={int(r["scale"])}'))
    fig.update_layout(title='Interactive drift→heal (per scale)', xaxis_title='drift', yaxis_title='mean_heal_priority')
    html_out = OUT_DIR / 'curves.html'
    fig.write_html(str(html_out))
    print('Wrote interactive:', html_out)
except Exception:
    print('plotly not available; skipped HTML interactive output')

print('Wrote:', curves_png)
print('Wrote:', deriv_out)
print('Wrote:', curv_png)
