#!/usr/bin/env python3
"""
Preview first N runs in artifacts/perturbation_grid.
Produces CSV summary and a scatter plot (law vs max_heal).
"""
import json
from pathlib import Path
import csv
import statistics
try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

ROOT = Path(__file__).resolve().parents[1]
GRID = ROOT / 'artifacts' / 'perturbation_grid'
OUT = ROOT / 'artifacts' / 'perturbation_grid_preview'
OUT.mkdir(parents=True, exist_ok=True)

N = 12
runs = sorted([p for p in GRID.iterdir() if p.is_dir()])[:N]
rows = []
for p in runs:
    name = p.name
    # parse tag like run_001_d0p05_b0p005_l1p25 or run_001_run...
    parts = name.split('_')
    tag = '_'.join(parts[2:]) if len(parts)>=3 else name
    # try to extract numbers from tag
    def parse_val(k):
        for part in tag.split('_'):
            if part.startswith(k):
                v = part[len(k):].replace('p','.')
                try:
                    return float(v)
                except Exception:
                    return None
        return None
    d = parse_val('d')
    b = parse_val('b')
    l = parse_val('l')

    sched_files = sorted(p.glob('scheduler_cycle_*.json'))
    hp = []
    li = []
    fi = []
    for f in sched_files:
        try:
            j = json.loads(f.read_text(encoding='utf-8'))
        except Exception:
            continue
        hi = (j.get('decision_trace') or {}).get('heal_info') or {}
        hp.append(hi.get('heal_priority'))
        li.append(hi.get('law_influence'))
        fi.append(hi.get('forecast_influence'))
    # compute metrics
    vals_hp = [v for v in hp if v is not None]
    vals_li = [v for v in li if v is not None]
    vals_fi = [v for v in fi if v is not None]
    final_heal = vals_hp[-1] if vals_hp else None
    max_heal = max(vals_hp) if vals_hp else None
    mean_heal = statistics.mean(vals_hp) if vals_hp else None
    cycle_of_max = (vals_hp.index(max_heal)+1) if vals_hp and max_heal is not None else None
    mean_li = statistics.mean(vals_li) if vals_li else None
    mean_fi = statistics.mean(vals_fi) if vals_fi else None

    rows.append({
        'run_dir': name,
        'tag': tag,
        'drift': d,
        'bias': b,
        'law': l,
        'final_heal': final_heal,
        'max_heal': max_heal,
        'mean_heal': mean_heal,
        'cycle_of_max': cycle_of_max,
        'mean_law': mean_li,
        'mean_forecast': mean_fi,
    })

# write CSV
csv_path = OUT / 'grid_preview_12.csv'
with open(csv_path, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(list(rows[0].keys()) if rows else [])
    for r in rows:
        w.writerow([r.get(k) for k in (rows[0].keys())])

# simple scatter: law vs max_heal
png_path = OUT / 'grid_preview_law_vs_maxheal.png'
if plt is not None and rows:
    xs = [r['law'] for r in rows]
    ys = [r['max_heal'] for r in rows]
    fig, ax = plt.subplots(figsize=(6,4))
    ax.scatter(xs, ys)
    ax.set_xlabel('law')
    ax.set_ylabel('max_heal')
    ax.set_title('preview: law vs max_heal (first 12 runs)')
    fig.tight_layout()
    fig.savefig(png_path)
    plt.close(fig)

print(json.dumps({'csv': str(csv_path), 'png': str(png_path) if plt is not None else None, 'rows': rows}, indent=2))
