#!/usr/bin/env python3
import json
from pathlib import Path
import csv
import statistics
try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

OUT_DIR = Path('artifacts/perturbation_v01')
OUT_DIR.mkdir(parents=True, exist_ok=True)

def load_series(max_cycle=20):
    hp = []
    li = []
    fi = []
    cycles = []
    for i in range(1, max_cycle+1):
        f = OUT_DIR / f'scheduler_cycle_{i:03d}.json'
        cycles.append(i)
        if not f.exists():
            hp.append(None); li.append(None); fi.append(None)
            continue
        j = json.loads(f.read_text(encoding='utf-8'))
        hi = (j.get('decision_trace') or {}).get('heal_info') or {}
        hp.append(hi.get('heal_priority'))
        li.append(hi.get('law_influence'))
        fi.append(hi.get('forecast_influence'))
    return cycles, hp, li, fi

def write_csv(cycles, hp, li, fi, out_path):
    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['cycle','heal_priority','law_influence','forecast_influence'])
        for c, h, l, fo in zip(cycles, hp, li, fi):
            w.writerow([c, '' if h is None else h, '' if l is None else l, '' if fo is None else fo])

def plot(cycles, hp, li, fi, out_png):
    if plt is None:
        return False
    fig, ax1 = plt.subplots(figsize=(8,4))
    ax1.plot(cycles, hp, label='heal_priority', color='C0', marker='o')
    ax1.set_xlabel('cycle')
    ax1.set_ylabel('heal_priority', color='C0')
    ax1.tick_params(axis='y', labelcolor='C0')

    ax2 = ax1.twinx()
    ax2.plot(cycles, li, label='law_influence', color='C1', linestyle='--', marker='x')
    ax2.plot(cycles, fi, label='forecast_influence', color='C2', linestyle=':', marker='s')
    ax2.set_ylabel('influences', color='C1')
    ax2.tick_params(axis='y', labelcolor='C1')

    lines, labels = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines+lines2, labels+labels2, loc='upper left')
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)
    return True

def summarize(hp, li, fi):
    def stats(arr):
        vals = [v for v in arr if v is not None]
        if not vals:
            return {}
        return {
            'mean': statistics.mean(vals),
            'stdev': statistics.pstdev(vals) if len(vals)>1 else 0.0,
            'min': min(vals),
            'max': max(vals),
        }
    return {'heal_priority': stats(hp), 'law_influence': stats(li), 'forecast_influence': stats(fi)}

if __name__ == '__main__':
    cycles, hp, li, fi = load_series(20)
    csv_path = OUT_DIR / 'heal_timeseries_lawx1_5.csv'
    png_path = OUT_DIR / 'heal_timeseries_lawx1_5.png'
    write_csv(cycles, hp, li, fi, csv_path)
    plotted = plot(cycles, hp, li, fi, png_path)
    summary = summarize(hp, li, fi)
    out = {
        'csv': str(csv_path),
        'png': str(png_path) if plotted else None,
        'summary': summary,
    }
    print(json.dumps(out, indent=2))
