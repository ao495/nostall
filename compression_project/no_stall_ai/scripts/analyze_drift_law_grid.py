#!/usr/bin/env python3
"""Analyze drift x law grid results: annotated heatmap, stats, critical drift estimate."""
import math
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts' / 'law_drift_summary'
CSV = OUT / 'law_drift_sensitivity.csv'
OUT.mkdir(parents=True, exist_ok=True)


def load():
    if not CSV.exists():
        raise SystemExit(f"Missing CSV: {CSV}")
    df = pd.read_csv(CSV)
    return df


def heatmap(df):
    pivot = df.pivot(index='scale', columns='drift_requested', values='mean_heal_priority')
    scales = pivot.index.values
    drifts = pivot.columns.values
    Z = pivot.values
    plt.figure(figsize=(8, 6))
    im = plt.imshow(Z, origin='lower', aspect='auto', cmap='viridis')
    plt.colorbar(im, label='mean_heal_priority')
    plt.xticks(ticks=np.arange(len(drifts)), labels=[str(x) for x in drifts])
    plt.yticks(ticks=np.arange(len(scales)), labels=[str(int(x)) for x in scales])
    plt.xlabel('drift_requested')
    plt.ylabel('law_scale')
    plt.title('Annotated Heatmap: mean_heal_priority')
    # annotate cells
    for i in range(Z.shape[0]):
        for j in range(Z.shape[1]):
            plt.text(j, i, f"{Z[i,j]:.2f}", ha='center', va='center', color='w', fontsize=8)
    out = OUT / 'heatmap_annotated_mean_heal_priority.png'
    plt.tight_layout()
    plt.savefig(out, dpi=150)
    plt.close()
    return out


def stats_and_critical(df):
    # stats per scale across drifts
    g = df.groupby('scale')
    stats = g['mean_heal_priority'].agg(['mean', 'median', 'std']).reset_index()
    stats_path = OUT / 'stats_by_scale.csv'
    stats.to_csv(stats_path, index=False)

    # estimate critical drift where heal_priority drops below 90% of no-drift baseline (interpolated)
    crits = []
    for scale, sub in g:
        base = float(sub.loc[sub['drift_requested'] == 0.0, 'mean_heal_priority'].values[0])
        thresh = base * 0.9
        # sort by drift_requested
        sub_s = sub.sort_values('drift_requested')
        dr = sub_s['drift_requested'].values
        hp = sub_s['mean_heal_priority'].values
        crit = None
        for i in range(1, len(dr)):
            if hp[i] <= thresh and hp[i-1] > thresh:
                # linear interpolate
                x0, x1 = dr[i-1], dr[i]
                y0, y1 = hp[i-1], hp[i]
                if y1 == y0:
                    crit = x1
                else:
                    crit = x0 + (thresh - y0) * (x1 - x0) / (y1 - y0)
                break
        crits.append({'scale': scale, 'base_heal': base, 'threshold_90pct': thresh, 'critical_drift_estimate': crit})
    crit_df = pd.DataFrame(crits)
    crit_path = OUT / 'critical_drift_estimates.csv'
    crit_df.to_csv(crit_path, index=False)
    return stats_path, crit_path


def main():
    df = load()
    hm = heatmap(df)
    stats_path, crit_path = stats_and_critical(df)
    print('Wrote:', hm)
    print('Wrote:', stats_path)
    print('Wrote:', crit_path)


if __name__ == '__main__':
    main()
