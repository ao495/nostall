#!/usr/bin/env python3
"""
Aggregate law sensitivity grid results and produce CSV + heatmaps.

Reads directories under artifacts/perturbation_law_grid/run_* and extracts
heal_priority and law_influence timeseries from scheduler_cycle_*.json.
Saves results to artifacts/law_grid_summary/law_sensitivity.csv and
heatmap images.
"""
from pathlib import Path
import json
import re
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
GRID_DIR = ROOT / 'artifacts' / 'perturbation_law_grid'
OUT_DIR = ROOT / 'artifacts' / 'law_grid_summary'
OUT_DIR.mkdir(parents=True, exist_ok=True)

runs = sorted([p for p in GRID_DIR.iterdir() if p.is_dir()])
rows = []

for run in runs:
    m = re.search(r's(\d+)_m([0-9p]+)', run.name)
    if not m:
        continue
    scale = int(m.group(1))
    mult_raw = m.group(2)
    mult = float(mult_raw.replace('p', '.'))

    # collect cycles
    cycles = sorted(run.glob('scheduler_cycle_*.json'))
    heal_vals = []
    law_vals = []
    for c in cycles:
        try:
            j = json.loads(c.read_text(encoding='utf-8'))
        except Exception:
            continue
        # heuristics to find heal_priority and law_influence
        hp = None
        li = None
        # decision_trace.heal_info.heal_priority
        dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
        hi = dt.get('heal_info') if isinstance(dt.get('heal_info'), dict) else None
        if hi and isinstance(hi.get('heal_priority'), (int, float)):
            hp = float(hi.get('heal_priority'))
        elif isinstance(dt.get('heal_priority'), (int, float)):
            hp = float(dt.get('heal_priority'))
        else:
            # fallback: payload top-level
            if isinstance(j.get('decision_trace', {}).get('heal_priority'), (int, float)):
                hp = float(j.get('decision_trace', {}).get('heal_priority'))

        # law influence
        if isinstance(dt.get('law_influence'), (int, float)):
            li = float(dt.get('law_influence'))
        elif isinstance(j.get('inputs', {}).get('law_influence'), (int, float)):
            li = float(j.get('inputs', {}).get('law_influence'))

        if hp is not None:
            heal_vals.append(hp)
        if li is not None:
            law_vals.append(li)

    if not heal_vals:
        continue

    mean_hp = sum(heal_vals) / len(heal_vals)
    max_hp = max(heal_vals)
    final_hp = heal_vals[-1]
    mean_li = (sum(law_vals) / len(law_vals)) if law_vals else float('nan')
    max_li = max(law_vals) if law_vals else float('nan')

    rows.append({
        'run': run.name,
        'scale': scale,
        'multiplier': mult,
        'mean_heal_priority': mean_hp,
        'max_heal_priority': max_hp,
        'final_heal_priority': final_hp,
        'mean_law_influence': mean_li,
        'max_law_influence': max_li,
        'n_cycles': len(heal_vals),
    })

# write CSV
import csv
csv_path = OUT_DIR / 'law_sensitivity.csv'
with csv_path.open('w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=[
        'run', 'scale', 'multiplier', 'n_cycles', 'mean_heal_priority', 'max_heal_priority', 'final_heal_priority', 'mean_law_influence', 'max_law_influence'
    ])
    writer.writeheader()
    for r in rows:
        writer.writerow(r)

# attempt to plot heatmaps (requires matplotlib and numpy)
try:
    import numpy as np
    import matplotlib.pyplot as plt

    # pivot for mean_heal_priority
    scales = sorted(set(r['scale'] for r in rows))
    mults = sorted(set(r['multiplier'] for r in rows))
    scales_i = {s: i for i, s in enumerate(scales)}
    mults_i = {m: i for i, m in enumerate(mults)}

    hm_hp = np.full((len(scales), len(mults)), np.nan)
    hm_li = np.full((len(scales), len(mults)), np.nan)

    for r in rows:
        i = scales_i[r['scale']]
        j = mults_i[r['multiplier']]
        hm_hp[i, j] = r['mean_heal_priority']
        hm_li[i, j] = r['mean_law_influence']

    # plot heatmap for heal priority
    fig, ax = plt.subplots(figsize=(6, 4))
    im = ax.imshow(hm_hp, origin='lower', aspect='auto', cmap='viridis')
    ax.set_xticks(range(len(mults)))
    ax.set_xticklabels([str(m) for m in mults])
    ax.set_yticks(range(len(scales)))
    ax.set_yticklabels([str(s) for s in scales])
    ax.set_xlabel('law_multiplier')
    ax.set_ylabel('law_scale')
    ax.set_title('Mean heal_priority')
    fig.colorbar(im, ax=ax, label='mean_heal_priority')
    for (i, j), val in np.ndenumerate(hm_hp):
        if not math.isnan(val):
            ax.text(j, i, f"{val:.2f}", ha='center', va='center', color='white', fontsize=8)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'heatmap_heal_priority.png', dpi=150)
    plt.close(fig)

    # plot heatmap for law influence
    fig, ax = plt.subplots(figsize=(6, 4))
    im = ax.imshow(hm_li, origin='lower', aspect='auto', cmap='plasma')
    ax.set_xticks(range(len(mults)))
    ax.set_xticklabels([str(m) for m in mults])
    ax.set_yticks(range(len(scales)))
    ax.set_yticklabels([str(s) for s in scales])
    ax.set_xlabel('law_multiplier')
    ax.set_ylabel('law_scale')
    ax.set_title('Mean law_influence')
    fig.colorbar(im, ax=ax, label='mean_law_influence')
    for (i, j), val in np.ndenumerate(hm_li):
        if not math.isnan(val):
            ax.text(j, i, f"{val:.2f}", ha='center', va='center', color='white', fontsize=8)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'heatmap_law_influence.png', dpi=150)
    plt.close(fig)

    print('Wrote CSV and heatmaps to', OUT_DIR)
except Exception as e:
    print('Wrote CSV to', csv_path, 'but failed to create heatmaps:', e)
    sys.exit(0)
