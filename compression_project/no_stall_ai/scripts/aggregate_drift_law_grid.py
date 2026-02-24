#!/usr/bin/env python3
"""
Aggregate drift x law grid results into CSV and heatmaps.

Reads artifacts/perturbation_drift_law_grid/run_*/scheduler_cycle_*.json and verification.json
and outputs artifacts/law_drift_summary/{csv,png}.
"""
from pathlib import Path
import json
import re
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
GRID_DIR = ROOT / 'artifacts' / 'perturbation_drift_law_grid'
OUT_DIR = ROOT / 'artifacts' / 'law_drift_summary'
OUT_DIR.mkdir(parents=True, exist_ok=True)

runs = sorted([p for p in GRID_DIR.iterdir() if p.is_dir()])
rows = []

for run in runs:
    m = re.search(r's(\d+)_d([0-9p]+)', run.name)
    if not m:
        continue
    scale = int(m.group(1))
    drift_raw = m.group(2)
    drift = float(drift_raw.replace('p', '.'))

    cycles = sorted(run.glob('scheduler_cycle_*.json'))
    heal_vals = []
    law_vals = []
    reported_initials = []
    reported_finals = []
    modes = []
    for c in cycles:
        try:
            j = json.loads(c.read_text(encoding='utf-8'))
        except Exception:
            continue
        dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
        inputs = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
        # heal_priority
        hp = None
        hi = dt.get('heal_info') if isinstance(dt.get('heal_info'), dict) else None
        if hi and isinstance(hi.get('heal_priority'), (int, float)):
            hp = float(hi.get('heal_priority'))
        elif isinstance(dt.get('heal_priority'), (int, float)):
            hp = float(dt.get('heal_priority'))
        # law influence
        li = None
        if isinstance(dt.get('law_influence'), (int, float)):
            li = float(dt.get('law_influence'))
        elif isinstance(inputs.get('law_influence'), (int, float)):
            li = float(inputs.get('law_influence'))
        # drift initial/final from inputs or decision_trace
        d_init = inputs.get('drift_initial') if isinstance(inputs.get('drift_initial'), (int, float)) else dt.get('drift_initial') if isinstance(dt.get('drift_initial'), (int, float)) else None
        d_final = inputs.get('drift_final') if isinstance(inputs.get('drift_final'), (int, float)) else dt.get('drift_final') if isinstance(dt.get('drift_final'), (int, float)) else None
        mode = str(j.get('reasoning_mode_selected') or j.get('mode') or dt.get('reasoning_mode_selected') or '')

        if hp is not None:
            heal_vals.append(hp)
        if li is not None:
            law_vals.append(li)
        if d_init is not None:
            reported_initials.append(float(d_init))
        if d_final is not None:
            reported_finals.append(float(d_final))
        if mode:
            modes.append(mode)

    # fallback to verification.json if available
    ver = run / 'verification.json'
    ver_d_init = None
    if ver.exists():
        try:
            v = json.loads(ver.read_text(encoding='utf-8'))
            ver_d_init = v.get('reported_inputs_drift_initial') or v.get('reported_dt_drift_initial')
        except Exception:
            ver_d_init = None

    if not heal_vals:
        continue

    mean_hp = sum(heal_vals) / len(heal_vals)
    max_hp = max(heal_vals)
    final_hp = heal_vals[-1]
    mean_li = (sum(law_vals) / len(law_vals)) if law_vals else float('nan')
    max_li = max(law_vals) if law_vals else float('nan')
    mean_d_init = (sum(reported_initials) / len(reported_initials)) if reported_initials else (float(ver_d_init) if ver_d_init is not None else float('nan'))
    final_drift = (sum(reported_finals) / len(reported_finals)) if reported_finals else float('nan')
    drift_recovery_rate = (mean_d_init - final_drift) / max(1, len(heal_vals)) if (not math.isnan(mean_d_init) and not math.isnan(final_drift)) else float('nan')
    mode_most = max(set(modes), key=modes.count) if modes else ''

    rows.append({
        'run': run.name,
        'scale': scale,
        'drift_requested': drift,
        'mean_heal_priority': mean_hp,
        'max_heal_priority': max_hp,
        'final_heal_priority': final_hp,
        'mean_law_influence': mean_li,
        'max_law_influence': max_li,
        'mean_reported_initial_drift': mean_d_init,
        'final_reported_drift': final_drift,
        'drift_recovery_rate': drift_recovery_rate,
        'mode': mode_most,
        'n_cycles': len(heal_vals),
    })

# write CSV
import csv
csv_path = OUT_DIR / 'law_drift_sensitivity.csv'
with csv_path.open('w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=[
        'run','scale','drift_requested','n_cycles','mean_reported_initial_drift','final_reported_drift','drift_recovery_rate','mean_heal_priority','max_heal_priority','final_heal_priority','mean_law_influence','max_law_influence','mode'
    ])
    writer.writeheader()
    for r in rows:
        writer.writerow(r)

# plot heatmaps
try:
    import numpy as np
    import matplotlib.pyplot as plt

    scales = sorted(set(r['scale'] for r in rows))
    drifts = sorted(set(r['drift_requested'] for r in rows))
    si = {s:i for i,s in enumerate(scales)}
    di = {d:i for i,d in enumerate(drifts)}

    hm_hp = np.full((len(scales), len(drifts)), np.nan)
    hm_dinit = np.full((len(scales), len(drifts)), np.nan)

    for r in rows:
        i = si[r['scale']]
        j = di[r['drift_requested']]
        hm_hp[i,j] = r['mean_heal_priority']
        hm_dinit[i,j] = r['mean_reported_initial_drift']

    # heal priority heatmap
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(hm_hp, origin='lower', aspect='auto', cmap='viridis')
    ax.set_xticks(range(len(drifts)))
    ax.set_xticklabels([str(d) for d in drifts])
    ax.set_yticks(range(len(scales)))
    ax.set_yticklabels([str(s) for s in scales])
    ax.set_xlabel('drift_requested')
    ax.set_ylabel('law_scale')
    ax.set_title('Mean heal_priority (drift x law_scale)')
    fig.colorbar(im, ax=ax, label='mean_heal_priority')
    for (i,j), val in np.ndenumerate(hm_hp):
        if not math.isnan(val):
            ax.text(j, i, f"{val:.2f}", ha='center', va='center', color='white', fontsize=8)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'heatmap_drift_heal_priority.png', dpi=150)
    plt.close(fig)

    # initial drift reported heatmap
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(hm_dinit, origin='lower', aspect='auto', cmap='plasma')
    ax.set_xticks(range(len(drifts)))
    ax.set_xticklabels([str(d) for d in drifts])
    ax.set_yticks(range(len(scales)))
    ax.set_yticklabels([str(s) for s in scales])
    ax.set_xlabel('drift_requested')
    ax.set_ylabel('law_scale')
    ax.set_title('Reported initial_drift (drift x law_scale)')
    fig.colorbar(im, ax=ax, label='reported_initial_drift')
    for (i,j), val in np.ndenumerate(hm_dinit):
        if not math.isnan(val):
            ax.text(j, i, f"{val:.3f}", ha='center', va='center', color='white', fontsize=8)
    plt.tight_layout()
    plt.savefig(OUT_DIR / 'heatmap_drift_initial_reported.png', dpi=150)
    plt.close(fig)

    print('Wrote CSV and heatmaps to', OUT_DIR)
except Exception as e:
    print('Wrote CSV to', csv_path, 'but failed to create heatmaps:', e)
    sys.exit(0)
